from fastapi import FastAPI
from pydantic import BaseModel
from rank_bm25 import BM25Okapi

import os
import fitz  # PyMuPDF
import pandas as pd
from docx import Document
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
import json
import time

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # for development only
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# -----------------------------
# STORAGE
# -----------------------------
documents = []
bm25_corpus = []
bm25 = None

DATA_DIR = "./data"


# -----------------------------
# TEXT CLEANING
# -----------------------------
def clean_text(text: str) -> str:
    return " ".join(text.split())


# -----------------------------
# CHUNKING
# -----------------------------
def chunk_text(text: str, chunk_size: int = 300):
    words = text.split()
    return [
        " ".join(words[i:i + chunk_size])
        for i in range(0, len(words), chunk_size)
    ]


# -----------------------------
# PDF LOADER
# -----------------------------
def load_pdf(file_path):
    doc = fitz.open(file_path)
    text = ""
    for page in doc:
        text += page.get_text()
    return text


# -----------------------------
# DOCX LOADER
# -----------------------------
def load_docx(file_path):
    doc = Document(file_path)
    return "\n".join([p.text for p in doc.paragraphs])


# -----------------------------
# EXCEL LOADER
# -----------------------------
def load_excel(file_path):
    df = pd.read_excel(file_path)
    return df.astype(str).to_string(index=False)


# -----------------------------
# TXT LOADER
# -----------------------------
def load_txt(file_path):
    with open(file_path, "r", encoding="utf-8") as f:
        return f.read()


# -----------------------------
# FILE ROUTER
# -----------------------------
def load_file(file_path):
    ext = file_path.lower()

    try:
        if ext.endswith(".pdf"):
            return load_pdf(file_path)
        elif ext.endswith(".docx"):
            return load_docx(file_path)
        elif ext.endswith(".xlsx") or ext.endswith(".xls"):
            return load_excel(file_path)
        elif ext.endswith(".txt"):
            return load_txt(file_path)
        else:
            return None
    except Exception as e:
        print(f"❌ Error reading {file_path}: {e}")
        return None


# -----------------------------
# LOAD DOCUMENTS
# -----------------------------
def load_documents():
    global documents, bm25_corpus

    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)

    all_chunks = []

    for file in os.listdir(DATA_DIR):
        file_path = os.path.join(DATA_DIR, file)

        text = load_file(file_path)
        if not text:
            continue

        text = clean_text(text)
        chunks = chunk_text(text)
        all_chunks.extend(chunks)

    documents = all_chunks
    bm25_corpus = [doc.split() for doc in documents]


# -----------------------------
# BM25
# -----------------------------
def rebuild_bm25():
    global bm25

    if not bm25_corpus:
        print("⚠️ No documents found. BM25 not initialized.")
        bm25 = None
        return

    bm25 = BM25Okapi(bm25_corpus)
    print(f"✅ BM25 initialized with {len(bm25_corpus)} chunks")


# -----------------------------
# STARTUP
# -----------------------------
@app.on_event("startup")
def startup():
    load_documents()
    rebuild_bm25()


# -----------------------------
# API MODEL
# -----------------------------
class ChatRequest(BaseModel):
    question: str


# -----------------------------
# RETRIEVAL
# -----------------------------
def retrieve(query: str, top_k=3):
    if not bm25:
        return []

    scores = bm25.get_scores(query.split())

    ranked = sorted(
        enumerate(scores),
        key=lambda x: x[1],
        reverse=True
    )[:top_k]

    return [documents[i] for i, _ in ranked]


# -----------------------------
# SIMPLE RESPONSE (replace with LLM later)
# -----------------------------
def generate_answer(query, context):
    context_text = "\n\n".join(context)

    return f"""
Context:
{context_text if context_text else "No relevant data found."}

Answer:
{query}
""".strip()


# -----------------------------
# CHAT ENDPOINT
# -----------------------------
@app.post("/chat")
def chat(req: ChatRequest):
    query = req.question

    context = retrieve(query)
    answer = generate_answer(query, context)

    return {
        "answer": answer,
        "sources": context
    }

@app.post("/chat-stream")
def chat_stream(req: ChatRequest):

    query = req.question
    context = retrieve(query)

    answer = generate_answer(query, context)

    def generate():
        # simulate token streaming (replace later with LLM streaming)
        words = answer.split()

        for word in words:
            yield json.dumps({"token": word + " "}) + "\n"
            time.sleep(0.05)

        # final payload (sources)
        yield json.dumps({
            "done": True,
            "sources": context
        })

    return StreamingResponse(generate(), media_type="application/json")