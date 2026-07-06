What I'd change
1. Use LangChain's built-in Ollama embeddings

Replace your custom class:

class OllamaEmbeddings:
    ...

with

from langchain_ollama import OllamaEmbeddings

embeddings = OllamaEmbeddings(
    model="nomic-embed-text",
    base_url=OLLAMA_URL,
)

This is maintained by LangChain and supports batching and future updates.

2. Index using Document objects

Every chunk should carry metadata.

Instead of just storing text, store:

Document(
    page_content=chunk,
    metadata={
        "source": filename,
        "type": "pdf",
        "path": filepath,
    }
)

Then your chatbot can answer like:

According to Employee Handbook.pdf...

instead of just returning anonymous chunks.

3. Split documents correctly

Instead of

doc.split("\n")

use

RecursiveCharacterTextSplitter(
    chunk_size=1000,
    chunk_overlap=200,
)

This produces much better retrieval quality.

4. Incremental indexing

Instead of

if db._collection.count() == 0:

store the filename in metadata.

When scanning the folder:

docs/
    handbook.pdf
    policy.docx
    salary.xlsx

check whether

handbook.pdf

already exists in Chroma.

If yes

skip

If not

index only that file

No rebuilding required.

5. Detect modified files

Even better:

Store

filename
last_modified

If

handbook.pdf

changes,

delete its old vectors

and recreate them.

6. Add a /reindex endpoint
POST /reindex

which

scans docs/
detects new files
detects changed files
deletes outdated vectors
indexes only what changed

Response:

{
  "indexed": 2,
  "updated": 1,
  "skipped": 15
}
7. Add a /sources endpoint
GET /sources

returns

[
  {
    "name":"Employee Handbook.pdf",
    "chunks":45
  },
  {
    "name":"Policies.docx",
    "chunks":17
  }
]

Useful for your frontend.

8. Add a /delete-document endpoint
DELETE /document/{filename}

Deletes all vectors belonging to

filename

without touching the others.

9. Return citations

Instead of

{
    "answer":"...",
    "context":[...]
}

return

{
    "answer":"Employees receive 30 days annual leave.",

    "sources":[
        {
            "file":"HR_Policy.pdf",
            "score":0.92
        }
    ]
}

The frontend can display

📄 HR_Policy.pdf

below the answer.

10. Better retrieval

Instead of

retriever = db.as_retriever(
    search_kwargs={"k":3}
)

use

retriever = db.as_retriever(
    search_type="mmr",
    search_kwargs={
        "k":6,
        "fetch_k":20
    }
)

MMR reduces duplicate chunks.

11. Better prompt

Instead of

Use ONLY the context below.

I'd use

You are an enterprise assistant.

Answer ONLY from the provided context.

If the answer cannot be found, reply exactly:

"I don't know based on the available documents."

Always cite the source filename(s) you used.

Context:
{context}

Question:
{question}

This reduces hallucinations significantly.

12. Better context

Instead of

context = "\n".join(...)

include filenames:

Source: Employee Handbook.pdf

<chunk>

--------------------

Source: Leave Policy.docx

<chunk>

The LLM can then cite the correct document naturally.

13. Cache embeddings

Currently every new file is embedded immediately.

For large document sets (hundreds or thousands of PDFs), adding a local embedding cache (e.g., using SQLite or a hash of the chunk text) avoids recomputing embeddings for unchanged content and speeds up reindexing.

14. Better project structure

Instead of a single backend_v2.py, split the project into modules:

backend/
│
├── main.py               # FastAPI app
├── config.py             # Configuration
├── embeddings.py         # Ollama embeddings
├── loaders.py            # PDF, DOCX, TXT, Excel
├── indexing.py           # Chunking and indexing
├── vectorstore.py        # Chroma initialization
├── rag.py                # Retriever and prompt
├── api.py                # FastAPI routes
│
├── docs/
├── chroma_db/
│
└── requirements.txt

Each file has a single responsibility, making the code easier to test and extend.

15. Logging and startup behavior

Replace print() calls with the logging module, and perform indexing during FastAPI's startup event. This gives clearer logs and ensures the application is ready to answer questions only after indexing is complete.

Overall recommendation

These changes transform the application from a simple prototype into a much more robust RAG service. It will support:

Automatic indexing of new and updated documents
Incremental updates without rebuilding the whole database
Source citations with every answer
Better chunking and retrieval quality
Cleaner, modular code that's easier to maintain

Given the number of changes, the complete implementation would span several hundred lines. The most practical approach is to split it into the modules above rather than keep everything in one file. That structure will be much easier to work with as your project grows.