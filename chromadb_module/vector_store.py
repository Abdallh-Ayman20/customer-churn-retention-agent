"""ChromaDB connection helper (persistent local store)."""
import chromadb

from config import CHROMA_PATH, COLLECTION_NAME
from embeddings import get_embedding_function

_client = None


def get_client():
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(path=CHROMA_PATH)
    return _client


def get_collection():
    return get_client().get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=get_embedding_function(),
        metadata={"hnsw:space": "cosine"},
    )


def reset_collection():
    try:
        get_client().delete_collection(COLLECTION_NAME)
    except Exception:
        pass
    return get_collection()
