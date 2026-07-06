from langchain_ollama import ChatOllama

llm = ChatOllama(
    model="phi4-mini",
    base_url="http://127.0.0.1:11434",
)

print(llm.invoke("Hello"))