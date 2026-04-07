import os
from sentence_transformers import SentenceTransformer
import chromadb
from dotenv import load_dotenv

load_dotenv()

CHROMA_DB_PATH = os.getenv("CHROMA_DB_PATH", "./vectorstore")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")

# Reuse the same embedding model instance
print("Loading retriever embedding model...")
embedding_model = SentenceTransformer(EMBEDDING_MODEL)


def get_collection():
    """Connect to the ChromaDB collection."""
    db_path = os.path.join(os.path.dirname(__file__), CHROMA_DB_PATH)
    client = chromadb.PersistentClient(path=db_path)
    return client.get_or_create_collection(
        name="motorhead_knowledge",
        metadata={"hnsw:space": "cosine"}
    )


def retrieve_context(query: str, n_results: int = 4) -> str:
    """
    Given a user query, find the most relevant chunks
    from the knowledge base and return them as context.

    query: the user's question
    n_results: how many chunks to retrieve
    """
    try:
        collection = get_collection()

        # Check if collection has any documents
        if collection.count() == 0:
            return ""

        # Embed the query using the same model used for documents
        query_embedding = embedding_model.encode([query]).tolist()

        # Search for nearest neighbours in vector space
        results = collection.query(
            query_embeddings=query_embedding,
            n_results=min(n_results, collection.count()),
            include=["documents", "metadatas", "distances"]
        )

        if not results["documents"] or not results["documents"][0]:
            return ""

        # Build context string from retrieved chunks
        context_parts = []
        for i, (doc, metadata, distance) in enumerate(zip(
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0]
        )):
            # Only include chunks with good similarity score
            # Distance < 0.7 means reasonably relevant (cosine distance)
            if distance < 0.5:
                topic = metadata.get("topic", "General")
                context_parts.append(f"[{topic}]\n{doc}")

        if not context_parts:
            return ""

        return "\n\n---\n\n".join(context_parts)

    except Exception as e:
        print(f"Retrieval error: {e}")
        return ""


def format_context_for_prompt(context: str) -> str:
    """
    Wrap retrieved context in a clear prompt block
    so the model knows how to use it.
    """
    if not context:
        return ""

    return f"""The following is relevant information from the MOTORHEAD knowledge base.
Use this to inform your answer, but respond naturally and conversationally:

{context}

---
"""