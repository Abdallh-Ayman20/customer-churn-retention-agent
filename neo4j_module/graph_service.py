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
    return get_customer_by_id(customer_id)

def churn_customers_tool(churn: int, limit: int = 20):
    if churn not in (0, 1):
        raise ValueError("churn must be 0 or 1")
    return get_customers_by_churn(churn, limit)

def subscription_churn_summary_tool():
    return count_by_subscription_and_churn()

def subscription_customers_tool(subscription_type: str, limit: int = 20):
    allowed = {"Basic", "Standard", "Premium"}
    if subscription_type not in allowed:
        raise ValueError(f"subscription_type must be one of: {', '.join(sorted(allowed))}")
    return get_customers_by_subscription(subscription_type, limit)

def graph_statistics_tool():
    return get_graph_counts()

def _check_rule(profile, rule):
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
    plan = profile.get("subscription_type")
    offers = get_offers_with_rules(plan if plan in PLANS else None)
    eligible, not_eligible = [], []

    for offer in offers:
        met, failed, unknown = [], [], []

        for rule in _clean_rules(offer["rules"]):
            result = _check_rule(profile, rule)
            (met if result else unknown if result is None else failed).append(rule["description"])

        entry = {
            "offer": offer["offer"],
            "benefit": offer["benefit"],
            "description": offer["description"],
            "segment": offer["segment"],
            "plans": offer["plans"],
            "conditions_met": met
        }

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

    return {
        "customer_segments": segments,
        "eligible_offers": eligible,
        "not_eligible_offers": not_eligible
    }


def offers_for_customer_tool(customer_id: int):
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
