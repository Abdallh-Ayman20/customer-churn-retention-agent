"""Run with: python -m pytest tests -q   (uses the offline hash embedder, no downloads)"""
import os, sys, tempfile
os.environ.setdefault("EMBEDDING_BACKEND", "hash")
os.environ["CHROMA_PATH"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pytest
from chunking import chunk_documents, load_documents, split_text
from ingest import ingest
from vector_service import (retention_for_customer_tool, retention_search_tool,
                            retention_topic_search_tool, vector_statistics_tool)


@pytest.fixture(scope="module", autouse=True)
def built():
    return ingest()


def test_chunks_have_metadata():
    chunks = chunk_documents(load_documents())
    assert chunks and all(c["metadata"]["source"] and c["metadata"]["topic"] for c in chunks)
    assert len({c["id"] for c in chunks}) == len(chunks)


def test_split_respects_size():
    text = "\n\n".join(["word " * 60] * 6)
    assert all(len(c) <= 700 for c in split_text(text, 600, 100))


def test_stats():
    assert vector_statistics_tool()["chunks"] > 20


@pytest.mark.skipif(os.environ["EMBEDDING_BACKEND"] == "hash",
                    reason="retrieval quality needs real embeddings (EMBEDDING_BACKEND=sentence-transformers)")
@pytest.mark.parametrize("query,expected", [
    ("customer is late paying invoices", "payment_delay"),
    ("customer called support many times unresolved complaint", "support_calls"),
    ("customer has been inactive and not responding", "inactivity"),
])
def test_search_finds_right_topic(query, expected):
    assert retention_search_tool(query, 3)[0]["topic"] == expected


def test_topic_filter():
    assert all(r["topic"] == "contract" for r in retention_topic_search_tool("discount", "contract", 3))


def test_bad_inputs():
    with pytest.raises(ValueError):
        retention_search_tool("  ")
    with pytest.raises(ValueError):
        retention_topic_search_tool("x", "nope")


def test_customer_profile():
    out = retention_for_customer_tool({"payment_delay": 20, "support_calls": 8, "subscription_type": "Basic",
                                       "contract_length": "Monthly", "usage_frequency": 3, "tenure": 5},
                                     top_k=4)
    assert {"payment_delay", "support_calls", "low_usage", "short_tenure", "monthly_contract"} <= set(out["signals"])
    assert 1 <= len(out["results"]) <= 4


def test_customer_profile_healthy_customer_falls_back():
    out = retention_for_customer_tool({"payment_delay": 0, "support_calls": 1, "usage_frequency": 25,
                                       "tenure": 40, "last_interaction": 3, "contract_length": "Annual"})
    assert out["signals"] == ["general"]
