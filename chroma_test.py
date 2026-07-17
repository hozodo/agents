import chromadb

client = chromadb.PersistentClient(
    path=r"C:\temp\chroma_test"
)

collection = client.get_or_create_collection(
    name="test_collection"
)

collection.add(
    ids=["1"],
    documents=["hello world"],
    embeddings=[[0.1] * 768]
)

print("Chroma direct add completed")