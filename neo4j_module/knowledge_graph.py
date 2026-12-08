"""Retention knowledge graph: segments, service plans, offers, eligibility rules.

The customer graph (import_data.py) holds the CSV facts. This script adds the
business knowledge the project asks for, and links it to the existing
SubscriptionType / ContractLength nodes:

    (Offer)-[:AVAILABLE_ON]->(SubscriptionType)        which plans can get the offer
    (Offer)-[:TARGETS]->(Segment)                      which customer segment it is for
    (Offer)-[:REQUIRES]->(EligibilityRule)             conditions a customer must meet
    (Segment)-[:DEFINED_BY]->(EligibilityRule)         how a customer falls in a segment
    (SubscriptionType)-[:UPGRADES_TO]->(SubscriptionType)
    (ContractLength)-[:UPGRADES_TO]->(ContractLength)

The offers are a sample catalogue written for this project; they follow the
retention documents stored in ChromaDB.

Usage:  python knowledge_graph.py
"""
from database import run_query

# rule id -> (customer field, operator, value, description)
RULES = {
    "R_PAY_LATE":    ("payment_delay", ">", 7, "Payment delay is more than 7 days"),
    "R_PAY_OK":      ("payment_delay", "<=", 15, "Payment delay is at most 15 days"),
    "R_CALLS_HIGH":  ("support_calls", ">=", 5, "At least 5 support calls"),
    "R_USAGE_LOW":   ("usage_frequency", "<=", 8, "Usage frequency is 8 or less per month"),
    "R_TENURE_NEW":  ("tenure", "<=", 12, "Tenure is 12 months or less"),
    "R_TENURE_LONG": ("tenure", ">=", 24, "Tenure is 24 months or more"),
    "R_INACTIVE":    ("last_interaction", ">=", 20, "No interaction for 20+ days"),
    "R_MONTHLY":     ("contract_length", "==", "Monthly", "Contract length is Monthly"),
    "R_NOT_ANNUAL":  ("contract_length", "!=", "Annual", "Contract length is not Annual"),
    "R_SPEND_HIGH":  ("total_spend", ">=", 800, "Total spend is 800 or more"),
}

# segment -> (description, rule ids)
SEGMENTS = {
    "Late Payers":          ("Customers who pay late", ["R_PAY_LATE"]),
    "Service Frustrated":   ("Customers with many support calls", ["R_CALLS_HIGH"]),
    "Low Engagement":       ("Customers who rarely use the service", ["R_USAGE_LOW"]),
    "New Customers":        ("Customers in their first year", ["R_TENURE_NEW"]),
    "Inactive":             ("Customers with no recent interaction", ["R_INACTIVE"]),
    "Flexible Contract":    ("Customers on monthly contracts", ["R_MONTHLY"]),
    "High Value":           ("Customers with high total spend", ["R_SPEND_HIGH"]),
    "Loyal":                ("Long-tenure customers", ["R_TENURE_LONG"]),
}

# offer -> (description, benefit, segment, plans, rule ids)
OFFERS = {
    "Payment Plan Flexibility": (
        "Split the overdue amount into instalments and move the billing date",
        "No late fee for 2 cycles", "Late Payers", ["Basic", "Standard", "Premium"], ["R_PAY_LATE"]),
    "Service Recovery Credit": (
        "Apology plus a service credit after repeated support problems",
        "1 month service credit + 90 days priority support", "Service Frustrated",
        ["Basic", "Standard", "Premium"], ["R_CALLS_HIGH"]),
    "Feature Walkthrough Session": (
        "Free session with a specialist showing the main features of the plan",
        "Free 30-minute onboarding call", "Low Engagement",
        ["Basic", "Standard", "Premium"], ["R_USAGE_LOW"]),
    "New Customer Milestone Reward": (
        "Thank-you reward at the 3 and 6 month milestones",
        "10% discount on next bill", "New Customers",
        ["Basic", "Standard", "Premium"], ["R_TENURE_NEW", "R_PAY_OK"]),
    "Win-back Bonus Month": (
        "Time-limited bonus month for customers who went silent",
        "1 bonus month if they return within 14 days", "Inactive",
        ["Basic", "Standard", "Premium"], ["R_INACTIVE"]),
    "Quarterly Prepay Discount": (
        "Move from monthly to quarterly billing with a discount",
        "1 free month per prepaid quarter", "Flexible Contract",
        ["Basic", "Standard", "Premium"], ["R_MONTHLY", "R_PAY_OK"]),
    "Annual Upgrade Bundle": (
        "Move to an annual contract with an included feature upgrade",
        "15% off annual price + feature upgrade", "Flexible Contract",
        ["Standard", "Premium"], ["R_NOT_ANNUAL", "R_PAY_OK"]),
    "Discounted Premium Upgrade": (
        "Upgrade to Premium at a reduced price after a positive experience",
        "3 months of Premium at Standard price", "Loyal",
        ["Standard"], ["R_TENURE_LONG", "R_PAY_OK"]),
    "VIP Account Manager": (
        "Dedicated account manager and exclusive benefits",
        "Personal manager + quarterly account review", "High Value",
        ["Premium"], ["R_SPEND_HIGH"]),
}

PLAN_INFO = {
    "Basic":    {"tier": 1, "description": "Entry plan with core features"},
    "Standard": {"tier": 2, "description": "Mid plan with extra features"},
    "Premium":  {"tier": 3, "description": "Top plan with all features and faster support"},
}

CONSTRAINTS = [
    "CREATE CONSTRAINT offer_name IF NOT EXISTS FOR (n:Offer) REQUIRE n.name IS UNIQUE",
    "CREATE CONSTRAINT segment_name IF NOT EXISTS FOR (n:Segment) REQUIRE n.name IS UNIQUE",
    "CREATE CONSTRAINT rule_id IF NOT EXISTS FOR (n:EligibilityRule) REQUIRE n.rule_id IS UNIQUE",
    "CREATE CONSTRAINT subscription_type_value_unique IF NOT EXISTS FOR (n:SubscriptionType) REQUIRE n.value IS UNIQUE",
    "CREATE CONSTRAINT contract_length_value_unique IF NOT EXISTS FOR (n:ContractLength) REQUIRE n.value IS UNIQUE",
]


def seed_knowledge_graph():
    for statement in CONSTRAINTS:
        run_query(statement)

    for rule_id, (field, op, value, desc) in RULES.items():
        run_query(
            "MERGE (r:EligibilityRule {rule_id: $id}) "
            "SET r.field = $field, r.operator = $op, r.value = $value, r.description = $desc",
            {"id": rule_id, "field": field, "op": op, "value": value, "desc": desc},
        )

    for plan, info in PLAN_INFO.items():
        run_query("MERGE (p:SubscriptionType {value: $v}) SET p += $info", {"v": plan, "info": info})
    run_query("""
        MATCH (b:SubscriptionType {value:'Basic'}), (s:SubscriptionType {value:'Standard'}),
              (p:SubscriptionType {value:'Premium'})
        MERGE (b)-[:UPGRADES_TO]->(s) MERGE (s)-[:UPGRADES_TO]->(p)
    """)
    for c in ("Monthly", "Quarterly", "Annual"):
        run_query("MERGE (:ContractLength {value: $v})", {"v": c})
    run_query("""
        MATCH (m:ContractLength {value:'Monthly'}), (q:ContractLength {value:'Quarterly'}),
              (a:ContractLength {value:'Annual'})
        MERGE (m)-[:UPGRADES_TO]->(q) MERGE (q)-[:UPGRADES_TO]->(a)
    """)

    for name, (desc, rule_ids) in SEGMENTS.items():
        run_query("""
            MERGE (s:Segment {name: $name}) SET s.description = $desc
            WITH s UNWIND $rules AS rid
            MATCH (r:EligibilityRule {rule_id: rid}) MERGE (s)-[:DEFINED_BY]->(r)
        """, {"name": name, "desc": desc, "rules": rule_ids})

    for name, (desc, benefit, segment, plans, rule_ids) in OFFERS.items():
        run_query("""
            MERGE (o:Offer {name: $name}) SET o.description = $desc, o.benefit = $benefit
            WITH o MATCH (s:Segment {name: $segment}) MERGE (o)-[:TARGETS]->(s)
            WITH o UNWIND $plans AS plan
            MATCH (p:SubscriptionType {value: plan}) MERGE (o)-[:AVAILABLE_ON]->(p)
            WITH DISTINCT o UNWIND $rules AS rid
            MATCH (r:EligibilityRule {rule_id: rid}) MERGE (o)-[:REQUIRES]->(r)
        """, {"name": name, "desc": desc, "benefit": benefit, "segment": segment,
              "plans": plans, "rules": rule_ids})

    return {"rules": len(RULES), "segments": len(SEGMENTS), "offers": len(OFFERS)}


if __name__ == "__main__":
    print(seed_knowledge_graph())
