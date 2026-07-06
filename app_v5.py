import os
import hashlib
import asyncio
import subprocess
import streamlit as st

from pypdf import PdfReader
import docx

from sentence_transformers import CrossEncoder

from langchain_ollama import ChatOllama, OllamaEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_core.prompts import ChatPromptTemplate


# =========================================================
# CONFIG
# =========================================================
BASE_DIR = "rag_db"

st.set_page_config("Advanced RAG", page_icon="🚀", layout="wide")
st.title("🚀 Advanced Production RAG System")


# =========================================================
# MULTI-TENANT USER SYSTEM (simple local)
# =========================================================
if "user" not in st.session_state:
    st.session_state.user = st.sidebar.text_input("Enter username")


if not st.session_state.user:
    st.stop()

USER_DIR = os.path.join(BASE_DIR, st.session_state.user)
os.makedirs(USER_DIR, exist_ok=True)

DB_PATH = os.path.join(USER_DIR, "chroma")


# =========================================================
# UTILITIES
# =========================================================
def make_id(text):
    return hashlib.sha256(text.encode()).hexdigest()


def extract_pdf(file):
    reader = PdfReader(file)
    pages = []
    for i, page in enumerate(reader.pages):
        txt = page.extract_text() or ""
        pages.append((txt, i + 1))
    return pages


def extract_docx(file):
    doc = docx.Document(file)
    return [(p.text, 0) for p in doc.paragraphs if p.text.strip()]


# =========================================================
# OLLAMA
# =========================================================
def get_models():
    try:
        out = subprocess.run(["ollama", "list"], capture_output=True, text=True).stdout
        return [l.split()[0] for l in out.splitlines()[1:] if l.strip()]
    except:
        return ["phi4-mini"]


embeddings = OllamaEmbeddings(model="nomic-embed-text")


# =========================================================
# VECTOR DB (PER USER)
# =========================================================
@st.cache_resource
def load_db():
    return Chroma(
        persist_directory=DB_PATH,
        embedding_function=embeddings
    )


db = load_db()


# =========================================================
# CROSS-ENCODER RERANKER
# =========================================================
reranker = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")


# =========================================================
# SIDEBAR
# =========================================================
st.sidebar.title("⚙️ Settings")

model = st.sidebar.selectbox("LLM", get_models())
top_k = st.sidebar.slider("Top K", 3, 10, 5)

uploaded_files = st.sidebar.file_uploader(
    "Upload PDF/DOCX",
    type=["pdf", "docx"],
    accept_multiple_files=True
)


# =========================================================
# ASYNC BATCH INGESTION
# =========================================================
async def process_chunks_async(chunks, batch_size=16):

    progress = st.progress(0)
    total = len(chunks)

    for i in range(0, total, batch_size):

        batch = chunks[i:i+batch_size]

        texts = [b["text"] for b in batch]
        ids = [make_id(b["text"] + str(b["page"])) for b in batch]
        metas = [{"page": b["page"]} for b in batch]

        db.add_texts(
            texts=texts,
            ids=ids,
            metadatas=metas
        )

        progress.progress(min((i + batch_size) / total, 1.0))

        await asyncio.sleep(0.01)

    db.persist()


# =========================================================
# INGESTION PIPELINE
# =========================================================
if uploaded_files:

    all_chunks = []

    for file in uploaded_files:

        if file.name.endswith(".pdf"):
            pages = extract_pdf(file)
            for text, page in pages:
                if len(text.strip()) > 20:
                    all_chunks.append({
                        "text": text.strip(),
                        "page": page,
                        "file": file.name
                    })

        else:
            docs = extract_docx(file)
            for text, page in docs:
                all_chunks.append({
                    "text": text.strip(),
                    "page": 0,
                    "file": file.name
                })

    st.sidebar.info(f"{len(all_chunks)} chunks ready")

    asyncio.run(process_chunks_async(all_chunks))


# =========================================================
# RETRIEVAL + RERANKING
# =========================================================
def retrieve_and_rerank(query):

    docs = db.similarity_search(query, k=top_k * 3)

    if not docs:
        return []

    pairs = [(query, d.page_content) for d in docs]
    scores = reranker.predict(pairs)

    ranked = sorted(zip(docs, scores), key=lambda x: x[1], reverse=True)

    return [d for d, _ in ranked[:top_k]]


# =========================================================
# LLM (STREAMING)
# =========================================================
llm = ChatOllama(model=model, temperature=0.2)


prompt = ChatPromptTemplate.from_template("""
You are a helpful assistant.

Use ONLY the context below.

If not found say "I don't know".

Context:
{context}

Question:
{question}
""")


chain = prompt | llm


# =========================================================
# CHAT UI
# =========================================================
if "messages" not in st.session_state:
    st.session_state.messages = []

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])


question = st.chat_input("Ask something...")


if question:

    st.session_state.messages.append({"role": "user", "content": question})

    with st.chat_message("user"):
        st.markdown(question)

    docs = retrieve_and_rerank(question)

    context = "\n\n".join(d.page_content for d in docs)

    with st.chat_message("assistant"):

        placeholder = st.empty()
        full = ""

        # ⚡ STREAMING RESPONSE
        for chunk in chain.stream({
            "context": context,
            "question": question
        }):

            full += chunk.content
            placeholder.markdown(full)

    st.session_state.messages.append({"role": "assistant", "content": full})


    # =====================================================
    # 📄 PDF-LEVEL CITATIONS VIEW
    # =====================================================
    with st.expander("📄 Sources"):
        for i, d in enumerate(docs, 1):
            meta = d.metadata
            st.markdown(f"""
            **Source {i}**
            - Page: {meta.get('page', 'N/A')}
            """)
            st.write(d.page_content)