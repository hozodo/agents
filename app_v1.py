import streamlit as st
from langchain_ollama import ChatOllama
from langchain_ollama import OllamaEmbeddings
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
# from langchain_community.vectorstores import Chroma
from langchain_chroma import Chroma

# ---------------------------------------------------
# Page Config
# ---------------------------------------------------

st.set_page_config(
    page_title="Phi-4-mini RAG Demo",
    page_icon="🤖",
    layout="wide"
)

st.title("🤖 Phi-4-mini RAG using Ollama")

st.write(
    "This demo uses:\n"
    "- Phi-4-mini\n"
    "- Ollama\n"
    "- ChromaDB\n"
    "- LangChain (latest)\n"
)

# ---------------------------------------------------
# Build Vector Database
# ---------------------------------------------------

@st.cache_resource
def load_vector_store():

    documents = [

        "Phi-4-mini is a 3.8 billion parameter language model developed by Microsoft.",

        "It supports a 128K token context window.",

        "Run Phi-4-mini locally using the command: ollama run phi4-mini.",

        "RAG stands for Retrieval-Augmented Generation. It combines vector search with an LLM."

    ]

    embeddings = OllamaEmbeddings(
        model="nomic-embed-text"
    )

    vector_db = Chroma.from_texts(
        texts=documents,
        embedding=embeddings
    )

    return vector_db


vector_db = load_vector_store()

retriever = vector_db.as_retriever(
    search_kwargs={"k":2}
)

# ---------------------------------------------------
# Load LLM
# ---------------------------------------------------

llm = ChatOllama(
    model="phi4-mini",
    temperature=0
)

# ---------------------------------------------------
# Prompt
# ---------------------------------------------------

prompt = ChatPromptTemplate.from_template(
"""
You are an AI assistant.

Answer ONLY using the provided context.

If the answer cannot be found, say:

"I don't know."

Context:
{context}

Question:
{question}

Answer:
"""
)

chain = prompt | llm | StrOutputParser()

# ---------------------------------------------------
# Chat History
# ---------------------------------------------------

if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:

    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# ---------------------------------------------------
# User Input
# ---------------------------------------------------

question = st.chat_input("Ask anything...")

if question:

    st.session_state.messages.append(
        {
            "role":"user",
            "content":question
        }
    )

    with st.chat_message("user"):
        st.markdown(question)

    with st.spinner("Searching..."):

        docs = retriever.invoke(question)

        context = "\n\n".join(
            doc.page_content
            for doc in docs
        )

        answer = chain.invoke(
            {
                "context":context,
                "question":question
            }
        )

    with st.chat_message("assistant"):

        st.markdown(answer)

        with st.expander("Retrieved Context"):

            for i, doc in enumerate(docs,1):

                st.markdown(f"**Document {i}**")

                st.write(doc.page_content)

                st.divider()

    st.session_state.messages.append(
        {
            "role":"assistant",
            "content":answer
        }
    )