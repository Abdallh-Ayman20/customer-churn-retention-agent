"""Read retention documents -> chunk -> embed -> store in ChromaDB.

Usage:
    python ingest.py                  # uses ./retention_docs
    python ingest.py --docs-dir PATH  # custom folder of .md/.txt files
Re-running rebuilds the collection from scratch, so it is safe to repeat.
"""
import argparse

from chunking import chunk_documents, load_documents
from config import DOCS_DIR
from vector_store import reset_collection


def ingest(docs_dir=DOCS_DIR):
    documents = load_documents(docs_dir)
    chunks = chunk_documents(documents)
    collection = reset_collection()
    collection.add(
        ids=[c["id"] for c in chunks],
        documents=[c["text"] for c in chunks],
        metadatas=[c["metadata"] for c in chunks],
    )
    print(f"Documents loaded : {len(documents)}")
    print(f"Chunks stored    : {collection.count()}")
    return {"documents": len(documents), "chunks": collection.count()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest retention documents into ChromaDB.")
    parser.add_argument("--docs-dir", default=str(DOCS_DIR))
    ingest(parser.parse_args().docs_dir)
