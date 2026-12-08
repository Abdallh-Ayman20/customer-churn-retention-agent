"""Test each agent tool on its own (no LLM involved).

Run inside Docker:   docker compose exec app python -m pytest -q
Run locally:         python -m pytest -q        (needs ChromaDB ingested, model, Neo4j)

Every tool must return a JSON string with a "status" field and must NEVER
raise an exception, also for wrong input. That is what these tests check.
Neo4j tests are skipped automatically when Neo4j is not reachable.
"""
import json

import pytest

from integration.dependencies import (
    predict_churn,
    query_customer_graph,
    search_retention_policies,
)

FULL_CUSTOMER = dict(
    age=30, gender="Female", tenure=5, usage_frequency=3, support_calls=8,
    payment_delay=25, subscription_type="Basic", contract_length="Monthly",
    total_spend=300, last_interaction=25,
)


def call(tool, **args):
    """Invoke a LangChain tool the same way the agent does and parse the JSON."""
    return json.loads(tool.invoke(args))


def neo4j_available():
    try:
        from database import verify_connection
        return verify_connection()
    except Exception:
        return False


needs_neo4j = pytest.mark.skipif(not neo4j_available(), reason="Neo4j is not reachable")


# ---------------------------------------------------------------- Tool 1: ML
def test_predict_full_profile():
    out = call(predict_churn, **FULL_CUSTOMER)
    assert out["status"] == "ok"
    assert 0.0 <= out["churn_probability"] <= 1.0
    assert out["prediction"] in (0, 1)
    assert out["risk_level"] in ("low", "medium", "high")


def test_predict_missing_fields_are_listed():
    out = call(predict_churn, age=40)
    assert out["status"] == "missing_input"
    assert "gender" in out["missing_fields"] and "age" not in out["missing_fields"]


def test_predict_invalid_values():
    out = call(predict_churn, **{**FULL_CUSTOMER, "age": 500, "gender": "Robot"})
    assert out["status"] == "invalid_input"
    assert len(out["errors"]) == 2


def test_predict_accepts_lowercase_categories():
    out = call(predict_churn, **{**FULL_CUSTOMER, "gender": "female", "contract_length": "monthly"})
    assert out["status"] == "ok"


# ---------------------------------------------------------- Tool 2: ChromaDB
def test_policy_search_returns_sources():
    out = call(search_retention_policies, query="customer pays 20 days late")
    assert out["status"] == "ok"
    hits = out["data"]["results"]
    assert hits and all("source" in h and "text" in h for h in hits)
    assert hits[0]["topic"] == "payment_delay"


def test_policy_search_topic_filter():
    out = call(search_retention_policies, query="discount", topic="contract", top_k=2)
    assert out["status"] == "ok"
    assert all(h["topic"] == "contract" for h in out["data"]["results"])


def test_policy_search_empty_query():
    out = call(search_retention_policies, query="   ")
    assert out["status"] == "error"


def test_policy_search_unknown_topic_is_an_error_not_a_crash():
    # bypass the schema (the LLM cannot send this) to test the inner validation
    out = json.loads(search_retention_policies.func(query="x", topic="nope"))
    assert out["status"] == "error"


# ------------------------------------------------------------- Tool 3: Neo4j
@needs_neo4j
def test_graph_customer_profile():
    out = call(query_customer_graph, query_type="customer_profile", customer_id=2)
    assert out["status"] == "ok"
    assert out["data"]["customer_id"] == 2


@needs_neo4j
def test_graph_unknown_customer_is_not_found():
    out = call(query_customer_graph, query_type="offers_for_customer", customer_id=999999999)
    assert out["status"] == "not_found"


@needs_neo4j
def test_graph_customer_id_required():
    out = call(query_customer_graph, query_type="customer_profile")
    assert out["status"] == "error" and "customer_id" in out["error"]


@needs_neo4j
def test_graph_offers_for_customer():
    out = call(query_customer_graph, query_type="offers_for_customer", customer_id=2)
    assert out["status"] == "ok"
    data = out["data"]
    assert {"customer", "customer_segments", "eligible_offers", "not_eligible_offers"} <= set(data)


@needs_neo4j
def test_graph_offers_for_new_profile():
    out = call(query_customer_graph, query_type="offers_for_profile",
               subscription_type="Basic", contract_length="Monthly",
               payment_delay=25, support_calls=8)
    assert out["status"] == "ok"
    eligible = {o["offer"] for o in out["data"]["eligible_offers"]}
    assert "Payment Plan Flexibility" in eligible      # payment_delay 25 > 7
    assert "Quarterly Prepay Discount" not in eligible  # needs payment_delay <= 15


@needs_neo4j
def test_graph_bad_plan_is_an_error():
    out = call(query_customer_graph, query_type="plan_offers", subscription_type="Gold")
    assert out["status"] == "error"


@needs_neo4j
def test_graph_segments():
    out = call(query_customer_graph, query_type="segments")
    assert out["status"] == "ok" and len(out["data"]) == 8
