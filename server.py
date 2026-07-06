import os
from langchain_core.prompts import ChatPromptTemplate
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import Chroma
from langchain_community.embeddings import OllamaEmbeddings
from langchain_community.llms import Ollama
from langchain.chains.combine_documents import create_stuff_documents_chain
from langchain.chains.retrieval import create_retrieval_chain

# 1. Define your knowledge base (Your custom data)
documents = [
    "Phi-4-mini is a 3.8 billion parameter language model developed by Microsoft.",
    "It features a 128K token context window, making it highly capable for long-document tasks.",
    "To use Phi-4-mini with Ollama, run the command 'ollama run phi4-mini'.",
    "RAG (Retrieval-Augmented Generation) is an AI framework used to improve LLM responses with external data."
]

# 2. Setup Embeddings & Vector Database (ChromaDB)
# This creates in-memory vector storage. For persistent storage, pass a 'persist_directory'
embeddings = OllamaEmbeddings(model="phi4-mini")
vector_store = Chroma.from_texts(documents, embeddings)

# 3. Setup the Retriever
retriever = vector_store.as_retriever(search_kwargs={"k": 2})

# 4. Initialize the Phi-4-mini model
llm = Ollama(model="phi4-mini")

# 5. Define RAG Prompt
system_prompt = (
    "You are a helpful assistant. Use the following pieces of retrieved context to answer "
    "the question. If you don't know the answer, say that you don't know.\n\n"
    "{context}"
)
prompt = ChatPromptTemplate.from_messages([
    ("system", system_prompt),
    ("human", "{input}"),
])

# 6. Create the RAG Chain
question_answer_chain = create_stuff_documents_chain(llm, prompt)
rag_chain = create_retrieval_chain(retriever, question_answer_chain)

# 7. Ask a question that requires your custom documents
response = rag_chain.invoke({"input": "How many parameters does Phi-4-mini have?"})

print("🤖 Answer:")
print(response["answer"])
