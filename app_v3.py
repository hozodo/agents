import os
import requests
import streamlit as st
from pypdf import PdfReader
import docx
import pandas as pd
import tiktoken
import chromadb

from langchain_ollama import ChatOllama
from langchain_core.prompts import ChatPromptTemplate

# ------------------------
# CONFIG
# ------------------------
OLLAMA_URL = "http://127.0.0.1:11434"
PERSIST_DIR = "chroma_db"
DOCS_FOLDER = "docs"

st.set_page_config(page_title="Upgraded RAG", layout="wide")
st.title("🚀 Upgraded RAG (Stable + Streaming)")

# ------------------------
# EMBEDDINGS (SAFE)
# ------------------------
class OllamaEmbeddings:
    def embed_documents(self, texts):
        return [self._embed(t) for t in texts]

    def embed_query(self, text):
        return self._embed(text)

    def _embed(self, text):
        r = requests.post(
            f"{OLLAMA_URL}/api/embeddings",
            json={"model": "nomic-embed-text", "prompt": text},
        )
        r.raise_for_status()
        return r.json()["embedding"]

# ------------------------
# BETTER CHUNKING
# ------------------------
enc = tiktoken.get_encoding("cl100k_base")

def chunk_text(text, max_tokens=300):
    tokens = enc.encode(text)
    chunks = []

    for i in range(0, len(tokens), max_tokens):
        chunk = enc.decode(tokens[i:i+max_tokens])
        chunks.append(chunk)

    return chunks

# ------------------------
# FILE LOADING
# ------------------------
def extract_pdf(file):
    reader = PdfReader(file)
    return "\n".join([p.extract_text() or "" for p in reader.pages])

def extract_docx(file_path):
    doc = docx.Document(file_path)
    return "\n".join(p.text for p in doc.paragraphs)

def extract_txt(file_path):
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()

def extract_excel(file_path):
    df = pd.read_excel(file_path)
    return "\n".join(df.astype(str).fillna("").apply(lambda r: " | ".join(r), axis=1))

def load_docs():
    texts = []

    for f in os.listdir(DOCS_FOLDER):
        path = os.path.join(DOCS_FOLDER, f)

        try:
            if f.endswith(".pdf"):
                with open(path, "rb") as file:
                    texts.append(extract_pdf(file))
            elif f.endswith(".docx"):
                texts.append(extract_docx(path))
            elif f.endswith(".txt"):
                texts.append(extract_txt(path))
            elif f.endswith((".xlsx", ".xls")):
                texts.append(extract_excel(path))
        except:
            pass

    return texts

# ------------------------
# VECTOR DB (CHROMA)
# ------------------------
@st.cache_resource
def build_db():
    embeddings = OllamaEmbeddings()

    client = chromadb.PersistentClient(path=PERSIST_DIR)
    collection = client.get_or_create_collection("rag")

    # build only if empty
    if collection.count() == 0:
        texts = load_docs()

        all_chunks = []
        for t in texts:
            all_chunks.extend(chunk_text(t))

        for i, chunk in enumerate(all_chunks):
            emb = embeddings.embed_query(chunk)

            collection.add(
                ids=[str(i)],
                embeddings=[emb],
                documents=[chunk],
            )

        st.success(f"Indexed {len(all_chunks)} chunks")

    return collection, embeddings

collection, embeddings = build_db()

# ------------------------
# RETRIEVAL
# ------------------------
def retrieve(query, k=4):
    q_emb = embeddings.embed_query(query)

    results = collection.query(
        query_embeddings=[q_emb],
        n_results=k
    )

    return results["documents"][0]

# ------------------------
# LLM (STREAMING)
# ------------------------
llm = ChatOllama(
    model="phi4-mini",
    base_url=OLLAMA_URL,
    temperature=0.2,
)

prompt = ChatPromptTemplate.from_template("""
You are a precise assistant.

Use ONLY the context below.

Context:
{context}

Question:
{question}
""")

chain = prompt | llm

# ------------------------
# CHAT MEMORY
# ------------------------
if "messages" not in st.session_state:
    st.session_state.messages = []

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])

# ------------------------
# CHAT INPUT
# ------------------------
q = st.chat_input("Ask anything...")

if q:
    st.session_state.messages.append({"role": "user", "content": q})

    docs = retrieve(q)
    context = "\n\n".join(docs)

    with st.chat_message("assistant"):
        placeholder = st.empty()
        full = ""

        for chunk in chain.stream({
            "context": context,
            "question": q
        }):
            if chunk.content:
                full += chunk.content
                placeholder.markdown(full)

    st.session_state.messages.append({"role": "assistant", "content": full})