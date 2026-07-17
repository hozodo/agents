import os
import requests
import pandas as pd
import docx

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pypdf import PdfReader
from fastapi.responses import StreamingResponse
import json

from langchain_chroma import Chroma
from langchain_ollama import ChatOllama
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
import shutil

# ---------------------------------
# CONFIG
# ---------------------------------

OLLAMA_URL = "http://127.0.0.1:11434"

DOCS_FOLDER = "docs"
PERSIST_DIR = r"C:\temp\chroma_db"



if os.path.exists(PERSIST_DIR):
    shutil.rmtree(PERSIST_DIR)

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------
# EMBEDDINGS
# ---------------------------------


# class OllamaEmbeddings:
#     def embed_documents(self, texts):
#         return [self._embed(t) for t in texts]

#     def embed_query(self, text):
#         return self._embed(text)

#     def _embed(self, text):
#         r = requests.post(
#             f"{OLLAMA_URL}/api/embeddings",
#             json={
#                 "model": "nomic-embed-text",
#                 "prompt": text
#             },timeout=30
#         )
#         print("Received response")
#         r.raise_for_status()
#         print("Parsed JSON")
#         return r.json()["embedding"]

from langchain_core.embeddings import Embeddings
import requests


class OllamaEmbeddings(Embeddings):

    def embed_documents(self, texts):
        print(f"Embedding {len(texts)} documents")
        return [self._embed(t) for t in texts]

    def embed_query(self, text):
        return self._embed(text)

    def _embed(self, text):
        r = requests.post(
            f"{OLLAMA_URL}/api/embeddings",
            json={
                "model": "nomic-embed-text",
                "prompt": text
            },
            timeout=60
        )

        r.raise_for_status()
        return r.json()["embedding"]

# ---------------------------------
# LOADERS
# ---------------------------------


def extract_pdf(file):
    reader = PdfReader(file)
    return "\n".join(
        page.extract_text() or ""
        for page in reader.pages
    )


def extract_docx(path):
    doc = docx.Document(path)
    return "\n".join(p.text for p in doc.paragraphs)


def extract_txt(path):
    with open(path, encoding="utf8", errors="ignore") as f:
        return f.read()


def extract_excel(path):
    df = pd.read_excel(path)

    return "\n".join(
        df.astype(str)
          .fillna("")
          .apply(lambda r: " | ".join(r), axis=1)
    )


def load_documents(folder):
    texts = []
    if not os.path.exists(folder):
        os.makedirs(folder)
        return texts

    for file in os.listdir(folder):
        path = os.path.join(folder, file)
        try:
            if file.endswith(".pdf"):
                with open(path, "rb") as f:
                    texts.append(extract_pdf(f))
            elif file.endswith(".docx"):
                texts.append(extract_docx(path))
            elif file.endswith(".txt"):
                texts.append(extract_txt(path))
            elif file.endswith((".xlsx", ".xls")):
                texts.append(extract_excel(path))
        except Exception as e:
            print(e)
    return texts

# ---------------------------------
# VECTOR DB
# ---------------------------------

# embeddings = OllamaEmbeddings()

# db = Chroma(
#     persist_directory=PERSIST_DIR,
#     embedding_function=embeddings
# )

embeddings = OllamaEmbeddings()

# db = Chroma(
#     persist_directory=PERSIST_DIR,
#     embedding_function=embeddings
# )

db = Chroma(
    collection_name="documents",
    persist_directory=PERSIST_DIR,
    embedding_function=embeddings
)

if db._collection.count() == 0:
    documents = []
    if not os.path.exists(DOCS_FOLDER):
        os.makedirs(DOCS_FOLDER)

    for file in os.listdir(DOCS_FOLDER):
        path = os.path.join(DOCS_FOLDER, file)
        try:
            text = ""
            if file.endswith(".pdf"):
                with open(path, "rb") as f:
                    text = extract_pdf(f)
            elif file.endswith(".docx"):
                text = extract_docx(path)
            elif file.endswith(".txt"):
                text = extract_txt(path)
            elif file.endswith((".xlsx", ".xls")):
                text = extract_excel(path)
            if text.strip():
                documents.append(
                    Document(
                        page_content=text,
                        metadata={
                            "source": file
                        }
                    )
                )

        except Exception as e:
            print(f"Failed to load {file}: {e}")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200,
        separators=[
            "\n\n",
            "\n",
            ". ",
            " ",
            ""
        ]
    )

    split_docs = splitter.split_documents(documents)

    # print(f"Loaded {len(documents)} documents")
    # print(f"Created {len(split_docs)} chunks")

    # try:
    #     max_batch = db._client.get_max_batch_size()
    # except Exception:
    #     max_batch = 5000

    # for i in range(0, len(split_docs), max_batch):
    #     batch = split_docs[i:i + max_batch]
    #     db.add_documents(batch)
    print(f"Loaded {len(documents)} documents")
    print(f"Created {len(split_docs)} chunks")

    try:
        max_batch = db._client.get_max_batch_size()
    except Exception as e:
        print(f"Couldn't get max batch size: {e}")
        max_batch = 5000

    print(f"Using batch size: {max_batch}")

    for i in range(0, len(split_docs), max_batch):
        print(f"Starting batch {i} to {i + len(split_docs[i:i + max_batch])}")

        batch = split_docs[i:i + max_batch]

        print("Calling add_documents...")
        try:
            texts = [doc.page_content for doc in batch]
            metadatas = [doc.metadata for doc in batch]
            ids = [f"doc_{i}" for i in range(len(batch))]

            print("Generating embeddings...")
            vectors = embeddings.embed_documents(texts)
            print("Embeddings generated")

            print("Calling collection.add()...")
            # db._collection.add(
            #     ids=ids,
            #     documents=texts,
            #     metadatas=metadatas,
            #     embeddings=vectors,
            # )

            print("IDs:")
            print(ids)

            print("Documents:")
            for t in texts:
                print(type(t), len(t), t[:100])

            print("Metadata:")
            for m in metadatas:
                print(m)

            print("Embedding size:")
            print(len(vectors))
            print(len(vectors[0]))

            print("Calling collection.add()...")

            db._collection.add(
                ids=ids,
                documents=texts,
                embeddings=vectors,
            )

            print("collection.add finished")


            print("collection.add() returned")
            # db.add_documents(batch)
            # print("add_documents returned")
        except Exception as e:
            print("Exception:", repr(e))
            raise
        # db.add_documents(batch)
        print("Batch inserted successfully")

print("Finished all batches")

retriever = db.as_retriever(search_kwargs={"k": 3})
print("Retriever done.")

# ---------------------------------
# LLM
# ---------------------------------

llm_list = ['phi4-mini','gemma3','mistral','llama3.2','qwen2.5']

llm = ChatOllama(
    model=llm_list[1],
    base_url=OLLAMA_URL,
    temperature=0
)
print("LLM initialised.")

prompt = ChatPromptTemplate.from_template(
    """
You are a helpful assistant.

Use ONLY the context below.

Context:
{context}

Question:
{question}

Answer:
"""
)

chain = prompt | llm | StrOutputParser()

# ---------------------------------
# REQUEST MODEL
# ---------------------------------


class ChatRequest(BaseModel):
    question: str


@app.post("/chat")
def chat(req: ChatRequest):
    docs = retriever.invoke(req.question)
    context = "\n\n".join(
        d.page_content for d in docs
    )

    answer = chain.invoke({
        "context": context,
        "question": req.question
    })

    return {
        "answer": answer,
        "context": [
            {
                "source": d.metadata.get("source"),
                "content": d.page_content
            }
            for d in docs
        ]
    }

@app.post("/chat-stream")
def chat_stream(req: ChatRequest):
    docs = retriever.invoke(req.question)
    context = "\n\n".join(
        d.page_content for d in docs
    )

    def generate():
        stream = llm.stream(
            prompt.format(
                context=context,
                question=req.question
            )
        )

        for chunk in stream:
            yield json.dumps({
                "token": chunk.content
            }) + "\n"

        yield json.dumps({
            "done": True,
            "context": [
                {
                    "source": d.metadata.get("source"),
                    "content": d.page_content
                }
                for d in docs
            ]
        }) + "\n"

    return StreamingResponse(
        generate(),
        media_type="application/json"
    )
