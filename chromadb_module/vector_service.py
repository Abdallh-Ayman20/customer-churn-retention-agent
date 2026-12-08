"""
Public functions intended for the LangGraph/LLM integration (Person 5).
They only read from the retention documents stored in ChromaDB.
"""
from search import semantic_search
from vector_store import get_collection

VALID_TOPICS = {
    "payment_delay", "support_calls", "low_usage", "contract", "tenure",
    "inactivity", "subscription", "high_value", "communication",
}


def retention_search_tool(query: str, top_k: int = 3):
    """Semantic search over retention documents. Returns a list of relevant chunks."""
    return semantic_search(query, top_k)


def retention_topic_search_tool(query: str, topic: str, top_k: int = 3):
    """Same as retention_search_tool but limited to one topic (see VALID_TOPICS)."""
    if topic not in VALID_TOPICS:
        raise ValueError(f"topic must be one of: {', '.join(sorted(VALID_TOPICS))}")
    return semantic_search(query, top_k, topic=topic)


def retention_for_customer_tool(profile: dict, top_k: int = 6):
    """Return retention advice matched to a customer's risk signals.

    `profile` is the dict returned by Neo4j's customer_profile_tool. One search is
    run per detected risk signal (limited to that signal's topic), then results are
    merged by score so each problem is covered. The thresholds are simple rules of
    thumb that only decide WHICH advice to retrieve; they are not model outputs.

    Returns {"signals": [...], "results": [...]}.
    """
    rules = []  # (signal name, topic, query)
    if (profile.get("payment_delay") or 0) > 7:
        rules.append(("payment_delay", "payment_delay", "customer pays late, overdue payment recovery"))
    if (profile.get("support_calls") or 0) >= 5:
        rules.append(("support_calls", "support_calls", "many support calls, unresolved complaints, service recovery"))
    if (profile.get("usage_frequency") if profile.get("usage_frequency") is not None else 99) <= 8:
        rules.append(("low_usage", "low_usage", "low usage of the service, re-engage the customer"))
    if (profile.get("tenure") if profile.get("tenure") is not None else 99) <= 12:
        rules.append(("short_tenure", "tenure", "new customer with short tenure, early onboarding"))
    if (profile.get("last_interaction") or 0) >= 20:
        rules.append(("inactive", "inactivity", "customer inactive for many days, win-back outreach"))
    if profile.get("contract_length") == "Monthly":
        rules.append(("monthly_contract", "contract", "move monthly customer to a longer contract"))
    if profile.get("subscription_type"):
        rules.append((f"{profile['subscription_type']}_plan", "subscription",
                      f"{profile['subscription_type']} subscription retention strategy"))
    if (profile.get("total_spend") or 0) >= 800:
        rules.append(("high_spend", "high_value", "high spending valuable customer retention"))
    if not rules:
        rules.append(("general", "communication", "general customer retention communication"))

    seen, merged = set(), []
    for _, topic, query in rules:
        for hit in semantic_search(query, 2, topic=topic):
            key = (hit["source"], hit["section"])
            if key not in seen:
                seen.add(key)
                merged.append(hit)
    merged.sort(key=lambda h: h["score"], reverse=True)
    return {"signals": [r[0] for r in rules], "results": merged[:max(1, int(top_k))]}


def vector_statistics_tool():
    """Return how many chunks are stored in ChromaDB."""
    return {"chunks": get_collection().count()}
