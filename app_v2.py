import os
import requests
import streamlit as st
from pypdf import PdfReader
import docx
import pandas as pd

from langchain_ollama import ChatOllama
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
# from langchain_community.vectorstores import Chroma
from langchain_chroma import Chroma

# ----------------------------
# CONFIG
# ----------------------------
OLLAMA_URL = "http://127.0.0.1:11434"
PERSIST_DIR = "chroma_db"
DOCS_FOLDER = "docs"

st.set_page_config(page_title="Stable RAG", layout="wide")
st.title("🚀 Stable RAG (Ollama + Chroma)")

# ----------------------------
# EMBEDDINGS (SAFE - NO LANGCHAIN OLLAMA BUGS)
# ----------------------------
class OllamaEmbeddings:
    def embed_documents(self, texts):
        return [self._embed(t) for t in texts]

    def embed_query(self, text):
        return self._embed(text)

    def _embed(self, text):
        r = requests.post(
            f"{OLLAMA_URL}/api/embeddings",
            json={
                "model": "nomic-embed-text",
                "prompt": text
            }
        )
        r.raise_for_status()
        return r.json()["embedding"]

# ----------------------------
# TEXT EXTRACTION
# ----------------------------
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

# ----------------------------
# LOAD FILES
# ----------------------------
def load_documents(folder):
    texts = []

    if not os.path.exists(folder):
        os.makedirs(folder)
        return []

    for f in os.listdir(folder):
        path = os.path.join(folder, f)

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
        except Exception as e:
            st.warning(f"Failed: {f} -> {e}")

    return texts

# ----------------------------
# VECTOR DB
# ----------------------------
@st.cache_resource
def build_db():
    embeddings = OllamaEmbeddings()

    db = Chroma(
        persist_directory=PERSIST_DIR,
        embedding_function=embeddings
    )

    if db._collection.count() == 0:
        texts = load_documents(DOCS_FOLDER)

        chunks = []
        for t in texts:
            chunks.extend([c.strip() for c in t.split("\n") if c.strip()])

        if chunks:
            db.add_texts(chunks)
            db.persist()
            st.success(f"Indexed {len(chunks)} chunks")

    return db

# ----------------------------
# RETRIEVER
# ----------------------------
db = build_db()
retriever = db.as_retriever(search_kwargs={"k": 3})

# ----------------------------
# LLM (STABLE)
# ----------------------------
llm = ChatOllama(
    model="phi4-mini",
    base_url=OLLAMA_URL,
    temperature=0.0
)

prompt = ChatPromptTemplate.from_template("""
You are a helpful assistant.

Use ONLY the context below.

Context:
{context}

Question:
{question}

Answer:
""")

chain = prompt | llm | StrOutputParser()

# ----------------------------
# CHAT STATE
# ----------------------------
if "messages" not in st.session_state:
    st.session_state.messages = []

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])

# ----------------------------
# CHAT INPUT
# ----------------------------
q = st.chat_input("Ask something...")

if q:
    st.session_state.messages.append({"role": "user", "content": q})

    docs = retriever.invoke(q)
    context = "\n\n".join(d.page_content for d in docs)

    answer = chain.invoke({
        "context": context,
        "question": q
    })

    st.session_state.messages.append({"role": "assistant", "content": answer})

    with st.chat_message("assistant"):
        st.markdown(answer)

        with st.expander("Context"):
            for i, d in enumerate(docs):
                st.write(d.page_content)