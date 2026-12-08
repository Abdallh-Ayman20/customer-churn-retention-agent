"""Semantic search over the retention knowledge base."""
from vector_store import get_collection


def semantic_search(query, top_k=3, topic=None):
    """Return the top_k most relevant chunks for `query`.

    Each result: {text, source, title, section, topic, risk_signal, score}
    `score` is cosine similarity (higher = more relevant, max 1.0).
    """
    if not query or not query.strip():
        raise ValueError("query must not be empty")
    collection = get_collection()
    if collection.count() == 0:
        raise RuntimeError("The ChromaDB collection is empty. Run `python ingest.py` first.")

    result = collection.query(
        query_texts=[query],
        n_results=max(1, int(top_k)),
        where={"topic": topic} if topic else None,
    )
    hits = []
    for text, meta, dist in zip(result["documents"][0], result["metadatas"][0], result["distances"][0]):
        hits.append({
            "text": text,
            "source": meta["source"],
            "title": meta["title"],
            "section": meta["section"],
            "topic": meta["topic"],
            "risk_signal": meta["risk_signal"],
            "score": round(1 - dist, 4),
        })
    return hits
