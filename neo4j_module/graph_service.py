"""
Public functions intended for the LangGraph/LLM integration (Person 5).
These functions only query facts stored from the supplied CSV.
"""
from queries import (
    get_customer_by_id,
    get_customers_by_churn,
    count_by_subscription_and_churn,
    get_customers_by_subscription,
    get_graph_counts,
    get_offers_with_rules,
    get_segments_with_rules,
    get_upgrade_paths,
)

PLANS = {"Basic", "Standard", "Premium"}
CONTRACTS = {"Monthly", "Quarterly", "Annual"}

def customer_profile_tool(customer_id: int):
    """Return the dataset fields and linked categorical values for one CustomerID."""
    return get_customer_by_id(customer_id)

def churn_customers_tool(churn: int, limit: int = 20):
    """Return customers whose dataset Churn value equals 0 or 1."""
    if churn not in (0, 1):
        raise ValueError("churn must be 0 or 1")
    return get_customers_by_churn(churn, limit)

def subscription_churn_summary_tool():
    """Count dataset customers by Subscription Type and Churn value."""
    return count_by_subscription_and_churn()

def subscription_customers_tool(subscription_type: str, limit: int = 20):
    """Return customers with an exact Subscription Type value from the dataset."""
    allowed = {"Basic", "Standard", "Premium"}
    if subscription_type not in allowed:
        raise ValueError(f"subscription_type must be one of: {', '.join(sorted(allowed))}")
    return get_customers_by_subscription(subscription_type, limit)

def graph_statistics_tool():
    """Return counts of graph nodes created from dataset values."""
    return get_graph_counts()


# ---------------- Retention knowledge graph tools ----------------

def _check_rule(profile, rule):
    """Evaluate one EligibilityRule against a customer profile.
    Returns True / False, or None when the profile lacks the field."""
    value = profile.get(rule["field"])
    if value is None:
        return None
    target, op = rule["value"], rule["operator"]
    if op == "==":
        return value == target
    if op == "!=":
        return value != target
    value, target = float(value), float(target)
    return {">": value > target, ">=": value >= target,
            "<": value < target, "<=": value <= target}[op]


def _clean_rules(rules):
    return [r for r in rules if r.get("rule_id")]


def evaluate_offers(profile: dict):
    """Which offers in the graph is this customer eligible for, and why.

    `profile` uses the customer_profile_tool field names
    (payment_delay, tenure, subscription_type, contract_length, ...)."""
    plan = profile.get("subscription_type")
    offers = get_offers_with_rules(plan if plan in PLANS else None)
    eligible, not_eligible = [], []
    for offer in offers:
        met, failed, unknown = [], [], []
        for rule in _clean_rules(offer["rules"]):
            result = _check_rule(profile, rule)
            (met if result else unknown if result is None else failed).append(rule["description"])
        entry = {"offer": offer["offer"], "benefit": offer["benefit"],
                 "description": offer["description"], "segment": offer["segment"],
                 "plans": offer["plans"], "conditions_met": met}
        if failed or unknown:
            entry["conditions_not_met"] = failed
            entry["unknown_conditions"] = unknown
            not_eligible.append(entry)
        else:
            eligible.append(entry)

    segments = []
    for seg in get_segments_with_rules():
        rules = _clean_rules(seg["rules"])
        if rules and all(_check_rule(profile, r) for r in rules):
            segments.append(seg["segment"])

    return {"customer_segments": segments, "eligible_offers": eligible,
            "not_eligible_offers": not_eligible}


def offers_for_customer_tool(customer_id: int):
    """Look up a customer in the graph and evaluate offer eligibility."""
    profile = get_customer_by_id(customer_id)
    if not profile:
        return None
    return {"customer": profile, **evaluate_offers(profile)}


def plan_offers_tool(subscription_type: str):
    if subscription_type not in PLANS:
        raise ValueError(f"subscription_type must be one of: {', '.join(sorted(PLANS))}")
    return get_offers_with_rules(subscription_type)


def segments_tool():
    return get_segments_with_rules()


def upgrade_paths_tool(subscription_type: str, contract_length: str):
    if subscription_type not in PLANS or contract_length not in CONTRACTS:
        raise ValueError("Use a plan in Basic/Standard/Premium and a contract in Monthly/Quarterly/Annual")
    return get_upgrade_paths(subscription_type, contract_length)
