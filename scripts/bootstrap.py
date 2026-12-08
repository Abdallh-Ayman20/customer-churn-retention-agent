"""Prepare everything the agent needs. Safe to run many times (idempotent).

1. ChromaDB : ingest retention_docs if the collection is empty.
2. ML       : train ml/churn_pipeline.joblib if it is missing and the CSV exists.
3. Neo4j    : seed the retention knowledge graph (segments, plans, offers, rules)
              and import customers from the CSV if the graph has none.

Usage:  python scripts/bootstrap.py
Env:    DATA_CSV (default data/customer_churn_dataset-training-master.csv)
        NEO4J_IMPORT_LIMIT (default 50000, 0 = all rows)
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for folder in ("ml", "chromadb_module", "neo4j_module"):
    sys.path.append(str(ROOT / folder))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

DATA_CSV = Path(os.getenv("DATA_CSV", ROOT / "data" / "customer_churn_dataset-training-master.csv"))
IMPORT_LIMIT = int(os.getenv("NEO4J_IMPORT_LIMIT", "50000")) or None


def setup_chroma():
    from vector_store import get_collection
    count = get_collection().count()
    if count:
        return f"ChromaDB ready ({count} chunks)"
    from ingest import ingest
    result = ingest()
    return f"ChromaDB ingested {result['chunks']} chunks"


def setup_model():
    from predict import MODEL_PATH
    if MODEL_PATH.exists():
        return "ML model ready"
    if not DATA_CSV.exists():
        return f"ML model MISSING and CSV not found at {DATA_CSV}"
    from train import train
    metrics = train(DATA_CSV)
    return f"ML model trained (test accuracy {metrics['test_accuracy']})"


def setup_neo4j():
    from database import run_query, verify_connection
    from knowledge_graph import seed_knowledge_graph
    verify_connection()
    seeded = seed_knowledge_graph()
    customers = run_query("MATCH (c:Customer) RETURN count(c) AS n")[0]["n"]
    if customers == 0 and DATA_CSV.exists():
        from import_data import import_csv
        customers = import_csv(DATA_CSV, limit=IMPORT_LIMIT)
    return f"Neo4j ready ({customers:,} customers, {seeded['offers']} offers, {seeded['segments']} segments)"


def run_all(attempts=3):
    """Run the three setup steps. A failing step does not stop the others,
    so the app still starts (e.g. without Neo4j) and shows the error.
    Each step is tried up to `attempts` times: the first ChromaDB run downloads
    the embedding model (~80 MB) and a slow network can time out once."""
    status = {}
    for name, step in (("chroma", setup_chroma), ("ml", setup_model), ("neo4j", setup_neo4j)):
        for attempt in range(1, attempts + 1):
            try:
                status[name] = step()
                break
            except Exception as error:
                status[name] = f"FAILED: {error}"
                print(f"[bootstrap] {name}: attempt {attempt} failed: {error}", flush=True)
        print(f"[bootstrap] {name}: {status[name]}", flush=True)
    return status


if __name__ == "__main__":
    run_all()
