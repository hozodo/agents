import os
import subprocess
import streamlit as st

from pypdf import PdfReader
import docx

from langchain_ollama import ChatOllama, OllamaEmbeddings
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
# from langchain_community.vectorstores import Chroma

from langchain_chroma import Chroma
import pandas as pd


# ---------------------------------------------------------
# Config
# ---------------------------------------------------------
PERSIST_DIR = "chroma_db"
DOCS_FOLDER = "docs"
OLLAMA_HOST = "http://127.0.0.1:11434"

st.set_page_config(
    page_title="Revenue Integrity Knowledge Agent",
    page_icon="🤖",
    layout="wide"
)

st.title("Revenue Integrity Knowledge Agent")


# ---------------------------------------------------------
# Extract text
# ---------------------------------------------------------
def extract_pdf(file):
    reader = PdfReader(file)
    text = ""
    for page in reader.pages:
        text += page.extract_text() or ""
    return text


def extract_docx(file_path):
    doc = docx.Document(file_path)
    return "\n".join([p.text for p in doc.paragraphs])

def extract_txt(file_path):
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


def extract_excel(file_path):
    df = pd.read_excel(file_path)

    # Convert entire sheet into text
    return "\n".join(
        df.astype(str).fillna("").apply(lambda row: " | ".join(row), axis=1)
    )

# ---------------------------------------------------------
# Load documents from folder
# ---------------------------------------------------------
def load_documents_from_folder(folder_path):
    all_text = []

    if not os.path.exists(folder_path):
        os.makedirs(folder_path)
        return []

    for filename in os.listdir(folder_path):
        file_path = os.path.join(folder_path, filename)

        try:
            if filename.lower().endswith(".pdf"):
                with open(file_path, "rb") as f:
                    all_text.append(extract_pdf(f))

            elif filename.lower().endswith(".docx"):
                all_text.append(extract_docx(file_path))

            elif filename.lower().endswith(".txt"):
                all_text.append(extract_txt(file_path))

            elif filename.lower().endswith((".xlsx", ".xls")):
                all_text.append(extract_excel(file_path))

        except Exception as e:
            st.warning(f"Failed to read {filename}: {e}")

    return all_text


# ---------------------------------------------------------
# Get Ollama models
# ---------------------------------------------------------
def get_models():
    try:
        result = subprocess.run(
            ["ollama", "list"],
            capture_output=True,
            text=True,
            check=True
        )
        lines = result.stdout.splitlines()[1:]
        return [l.split()[0] for l in lines if l.strip()]
    except:
        return ["phi4-mini"]


# ---------------------------------------------------------
# Persistent Vector DB
# ---------------------------------------------------------
@st.cache_resource(show_spinner=True)
def build_vector_db():
    print("Creating embeddings...")
    embeddings = OllamaEmbeddings(model="nomic-embed-text", base_url=OLLAMA_HOST,)
    print("Embeddings created.")
    
    print("Opening Chroma...")
    db = Chroma(
        persist_directory=PERSIST_DIR,
        embedding_function=embeddings
    )
    print("Chroma opened.")

    # Build DB only if empty
    if db._collection.count() == 0:

        texts = load_documents_from_folder(DOCS_FOLDER)

        chunks = []
        for text in texts:
            chunks.extend([c.strip() for c in text.split("\n") if c.strip()])

        if chunks:
            print("Adding texts...")
            db.add_texts(chunks)
            print("Texts added.")
            db.persist()
            st.success(f"Indexed {len(chunks)} chunks from folder")

    return db


# ---------------------------------------------------------
# Sidebar
# ---------------------------------------------------------
st.sidebar.title("⚙️ Settings")

models = get_models()
selected_model = st.sidebar.selectbox("Chat Model", models)

temperature = st.sidebar.slider("Temperature", 0.0, 1.0, 0.0, 0.1)
k_docs = st.sidebar.slider("Top K Retrieval", 1, 5, 2)
show_context = st.sidebar.checkbox("Show Context", True)

st.sidebar.markdown("---")

# Reset DB
if st.sidebar.button("🗑️ Reset Knowledge Base"):
    import shutil
    shutil.rmtree(PERSIST_DIR, ignore_errors=True)
    st.cache_resource.clear()
    st.sidebar.success("Knowledge base cleared. Restart app.")

st.sidebar.markdown("---")
st.sidebar.info(f"Reading files from: `{DOCS_FOLDER}/`")


# ---------------------------------------------------------
# Load DB
# ---------------------------------------------------------
vector_db = build_vector_db()
retriever = vector_db.as_retriever(search_kwargs={"k": k_docs})


# ---------------------------------------------------------
# LLM
# ---------------------------------------------------------
llm = ChatOllama(
    model=selected_model,
     base_url=OLLAMA_HOST,
    temperature=temperature
)


prompt = ChatPromptTemplate.from_template(
"""
You are a helpful assistant.

Use ONLY the context below.

If answer is not found, say: "I don't know."

Context:
{context}

Question:
{question}

Answer:
"""
)

chain = prompt | llm | StrOutputParser()


# ---------------------------------------------------------
# Chat memory
# ---------------------------------------------------------
if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])


# ---------------------------------------------------------
# Chat input
# ---------------------------------------------------------
question = st.chat_input("Ask something about your documents...")

if question:

    st.session_state.messages.append({"role": "user", "content": question})

    with st.chat_message("user"):
        st.markdown(question)

    with st.spinner("Searching..."):

        docs = retriever.invoke(question)

        context = "\n\n".join(d.page_content for d in docs)

        answer = chain.invoke({
            "context": context,
            "question": question
        })

    with st.chat_message("assistant"):
        st.markdown(answer)

        if show_context:
            with st.expander("Retrieved Context"):
                for i, d in enumerate(docs, 1):
                    st.markdown(f"### Chunk {i}")
                    st.write(d.page_content)
                    st.divider()

    st.session_state.messages.append(
        {"role": "assistant", "content": answer}
    )