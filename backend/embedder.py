import os
import chromadb
from sentence_transformers import SentenceTransformer
from dotenv import load_dotenv

load_dotenv()

CHROMA_DB_PATH = os.getenv("CHROMA_DB_PATH", "./vectorstore")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
KNOWLEDGE_BASE_PATH = os.path.join(os.path.dirname(__file__), "../knowledge")

# Load the embedding model once at module level
print("Loading embedding model...")
embedding_model = SentenceTransformer(EMBEDDING_MODEL)
print(f"Embedding model loaded: {EMBEDDING_MODEL}")


def get_chroma_client():
    """Get a persistent ChromaDB client."""
    db_path = os.path.join(os.path.dirname(__file__), CHROMA_DB_PATH)
    return chromadb.PersistentClient(path=db_path)


def get_or_create_collection(client, collection_name="motorhead_knowledge"):
    """Get or create the main knowledge collection."""
    return client.get_or_create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine"}
    )


def chunk_text(text, chunk_size=400, overlap=80):
    """
    Split text into overlapping chunks.

    chunk_size: target number of words per chunk
    overlap: number of words to overlap between chunks
             (ensures context is not lost at boundaries)
    """
    # Split into paragraphs first to preserve natural breaks
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]

    chunks = []
    current_chunk_words = []
    current_word_count = 0

    for paragraph in paragraphs:
        words = paragraph.split()
        paragraph_word_count = len(words)

        # If adding this paragraph exceeds chunk size, save current chunk
        if current_word_count + paragraph_word_count > chunk_size and current_chunk_words:
            chunk_text_str = " ".join(current_chunk_words)
            if chunk_text_str.strip():
                chunks.append(chunk_text_str.strip())

            # Start new chunk with overlap from end of previous chunk
            overlap_words = current_chunk_words[-overlap:] if len(current_chunk_words) > overlap else current_chunk_words
            current_chunk_words = overlap_words + words
            current_word_count = len(current_chunk_words)
        else:
            current_chunk_words.extend(words)
            current_word_count += paragraph_word_count

    # Add the final chunk
    if current_chunk_words:
        chunk_text_str = " ".join(current_chunk_words)
        if chunk_text_str.strip():
            chunks.append(chunk_text_str.strip())

    return chunks


def extract_metadata(text, filename):
    """
    Extract metadata from the document header.
    Documents use a structured header format we can parse.
    """
    metadata = {
        "source": filename,
        "topic": "",
        "phase": "",
        "subtopic": ""
    }

    lines = text.split("\n")
    for line in lines[:10]:  # Only check first 10 lines for headers
        if line.startswith("TOPIC:"):
            metadata["topic"] = line.replace("TOPIC:", "").strip()
        elif line.startswith("PHASE:"):
            metadata["phase"] = line.replace("PHASE:", "").strip()
        elif line.startswith("SUBTOPIC:"):
            metadata["subtopic"] = line.replace("SUBTOPIC:", "").strip()

    return metadata


def load_knowledge_files(phase_folder=None):
    """
    Load all .txt files from the knowledge directory.
    Recursively walks all subfolders at any depth.
    """
    documents = []

    if phase_folder:
        search_path = os.path.join(KNOWLEDGE_BASE_PATH, phase_folder)
        walk_path = search_path
    else:
        walk_path = KNOWLEDGE_BASE_PATH

    # Walk recursively through ALL subfolders
    for root, dirs, files in os.walk(walk_path):
        # Skip hidden folders
        dirs[:] = [d for d in dirs if not d.startswith('.')]

        folder_name = os.path.relpath(root, KNOWLEDGE_BASE_PATH)
        txt_files = [f for f in files if f.endswith('.txt')]

        if txt_files:
            print(f"\n  Folder: {folder_name} ({len(txt_files)} files)")

        for filename in sorted(txt_files):
            filepath = os.path.join(root, filename)
            with open(filepath, "r", encoding="utf-8") as f:
                content = f.read()
            documents.append({
                "filename": filename,
                "filepath": filepath,
                "content": content
            })
            print(f"    Loaded: {filename}")

    return documents


def embed_knowledge_base(phase_folder=None, reset=False):
    """
    Main function — loads documents, chunks them,
    embeds them, and stores in ChromaDB.

    phase_folder: only embed a specific phase folder
    reset: if True, clears the collection before embedding
    """
    print("\n=== MOTORHEAD Embedding Pipeline ===")

    client = get_chroma_client()
    collection = get_or_create_collection(client)

    if reset:
        print("Resetting collection...")
        client.delete_collection("motorhead_knowledge")
        collection = get_or_create_collection(client)

    # Load all knowledge files
    print(f"\nLoading knowledge files from: {KNOWLEDGE_BASE_PATH}")
    documents = load_knowledge_files(phase_folder)
    print(f"Total documents loaded: {len(documents)}")

    if not documents:
        print("No documents found. Check your knowledge folder.")
        return

    total_chunks = 0

    for doc in documents:
        print(f"\nProcessing: {doc['filename']}")

        # Extract metadata from document header
        metadata = extract_metadata(doc["content"], doc["filename"])
        print(f"  Topic: {metadata['topic']}")

        # Chunk the document
        chunks = chunk_text(doc["content"])
        print(f"  Chunks created: {len(chunks)}")

        if not chunks:
            continue

        # Generate embeddings for all chunks
        print(f"  Generating embeddings...")
        embeddings = embedding_model.encode(chunks).tolist()

        # Create unique IDs for each chunk
        ids = [
            f"{doc['filename'].replace('.txt', '')}__chunk_{i}"
            for i in range(len(chunks))
        ]

        # Build metadata list for each chunk
        metadatas = [
            {
                "source": metadata["source"],
                "topic": metadata["topic"],
                "phase": metadata["phase"],
                "subtopic": metadata["subtopic"],
                "chunk_index": i
            }
            for i in range(len(chunks))
        ]

        # Store in ChromaDB — upsert handles duplicates gracefully
        collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=chunks,
            metadatas=metadatas
        )

        total_chunks += len(chunks)
        print(f"  Stored {len(chunks)} chunks in ChromaDB")

    print(f"\n=== Embedding complete ===")
    print(f"Total chunks stored: {total_chunks}")
    print(f"Collection: motorhead_knowledge")
    print(f"Database path: {CHROMA_DB_PATH}")


def get_collection_stats():
    """Print stats about what's currently in the vector store."""
    client = get_chroma_client()
    collection = get_or_create_collection(client)
    count = collection.count()
    print(f"\nChromaDB collection stats:")
    print(f"  Total chunks stored: {count}")
    return count


if __name__ == "__main__":
    # Run this file directly to embed the knowledge base
    embed_knowledge_base(reset=True)
    get_collection_stats()