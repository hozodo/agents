from fastapi import FastAPI
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
import os
import json
import time
import numpy as np
import fitz
import pandas as pd
from docx import Document
import faiss
from sentence_transformers import SentenceTransformer
import ssl

os.environ["HF_HUB_DISABLE_SSL_VERIFICATION"] = "1"
ssl._create_default_https_context = ssl._create_unverified_context

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# -----------------------------
# CONFIG
# -----------------------------
DATA_DIR = "./data"

model = SentenceTransformer("./models/all-MiniLM-L6-v2")

documents = []        # {"text", "source"}
embeddings = None     # numpy array
index = None


# -----------------------------
# LOADERS
# -----------------------------
def clean_text(text: str) -> str:
    return " ".join(text.split())


def chunk_text(text: str, size=200):
    words = text.split()
    return [" ".join(words[i:i+size]) for i in range(0, len(words), size)]


def load_pdf(path):
    doc = fitz.open(path)
    return "\n".join(page.get_text() for page in doc)


def load_docx(path):
    doc = Document(path)
    return "\n".join(p.text for p in doc.paragraphs)


def load_excel(path):
    df = pd.read_excel(path)
    return df.astype(str).to_string(index=False)


def load_txt(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def load_file(path):
    if path.endswith(".pdf"):
        return load_pdf(path)
    if path.endswith(".docx"):
        return load_docx(path)
    if path.endswith(".xlsx") or path.endswith(".xls"):
        return load_excel(path)
    if path.endswith(".txt"):
        return load_txt(path)
    return None


# -----------------------------
# BUILD DATASET
# -----------------------------
def build_documents():
    global documents

    documents = []

    for file in os.listdir(DATA_DIR):
        path = os.path.join(DATA_DIR, file)

        text = load_file(path)
        if not text:
            continue

        text = clean_text(text)
        chunks = chunk_text(text)

        for c in chunks:
            documents.append({
                "text": c,
                "source": file
            })


# -----------------------------
# BUILD EMBEDDINGS + FAISS
# -----------------------------
def build_index():
    global embeddings, index

    texts = [d["text"] for d in documents]

    if not texts:
        print("⚠️ No documents found.")
        return

    print("🔄 Creating embeddings...")

    embeddings = model.encode(texts, show_progress_bar=True)
    embeddings = np.array(embeddings).astype("float32")

    dim = embeddings.shape[1]

    index = faiss.IndexFlatL2(dim)
    index.add(embeddings)

    print(f"✅ FAISS index built with {len(texts)} chunks")


@app.on_event("startup")
def startup():
    build_documents()
    build_index()


# -----------------------------
# REQUEST
# -----------------------------
class ChatRequest(BaseModel):
    question: str


# -----------------------------
# RETRIEVAL (SEMANTIC SEARCH)
# -----------------------------
def retrieve(query, top_k=3):
    if index is None:
        return []

    q_emb = model.encode([query])
    q_emb = np.array(q_emb).astype("float32")

    distances, indices = index.search(q_emb, top_k)

    results = []
    for i in indices[0]:
        if i < len(documents):
            results.append(documents[i])

    return results


# -----------------------------
# ANSWER GENERATION (simple RAG prompt)
# -----------------------------
def generate_answer(query, context):
    if not context:
        return "I couldn't find relevant information in the documents."

    context_text = "\n\n".join([c["text"] for c in context])

    return f"""
You are an enterprise RAG assistant.

Answer ONLY using the context below.
If not found, say you don't know.

Context:
{context_text}

Question:
{query}

Answer:
""".strip()


# -----------------------------
# CHAT API
# -----------------------------
@app.post("/chat")
def chat(req: ChatRequest):
    context = retrieve(req.question)

    return {
        "answer": generate_answer(req.question, context),
        "sources": context
    }


# -----------------------------
# STREAM API
# -----------------------------
@app.post("/chat-stream")
def chat_stream(req: ChatRequest):

    context = retrieve(req.question)
    answer = generate_answer(req.question, context)

    def stream():
        words = answer.split()
        buffer = ""

        for w in words:
            buffer += w + " "
            yield json.dumps({"token": w + " "}) + "\n"
            time.sleep(0.02)

        yield json.dumps({
            "done": True,
            "sources": context
        }) + "\n"

    return StreamingResponse(stream(), media_type="application/json")