"""Cypher queries used by graph_service.py (the functions the agent tool calls).

Cypher reminder:
    MATCH (a:Label {prop: $value})   find nodes
    -[:REL]->                        follow a relationship
    OPTIONAL MATCH                   like MATCH but keeps the row if nothing is found
    RETURN x AS name                 the columns of the result
"""
from database import run_query


def get_customer_by_id(customer_id):
    """All stored facts of one customer, or None if the id is not in the graph."""
    query = """
    MATCH (c:Customer {customer_id: $customer_id})
    OPTIONAL MATCH (c)-[:HAS_GENDER]->(g:Gender)
    OPTIONAL MATCH (c)-[:HAS_SUBSCRIPTION_TYPE]->(s:SubscriptionType)
    OPTIONAL MATCH (c)-[:HAS_CONTRACT_LENGTH]->(cl:ContractLength)
    OPTIONAL MATCH (c)-[:HAS_CHURN_STATUS]->(cs:ChurnStatus)
    RETURN c.customer_id AS customer_id,
           c.age AS age,
           g.value AS gender,
           c.tenure AS tenure,
           c.usage_frequency AS usage_frequency,
           c.support_calls AS support_calls,
           c.payment_delay AS payment_delay,
           s.value AS subscription_type,
           cl.value AS contract_length,
           c.total_spend AS total_spend,
           c.last_interaction AS last_interaction,
           cs.value AS churn
    """
    results = run_query(query, {"customer_id": int(customer_id)})
    return results[0] if results else None

def get_customers_by_churn(churn, limit=20):
    """Example customers whose dataset Churn value is 0 or 1."""
    query = """
    MATCH (c:Customer)-[:HAS_CHURN_STATUS]->(cs:ChurnStatus {value: $churn})
    RETURN c.customer_id AS customer_id,
           c.age AS age,
           c.tenure AS tenure,
           c.support_calls AS support_calls,
           c.payment_delay AS payment_delay,
           c.total_spend AS total_spend,
           cs.value AS churn
    ORDER BY c.customer_id
    LIMIT $limit
    """
    return run_query(query, {"churn": str(int(churn)), "limit": int(limit)})

def count_by_subscription_and_churn():
    """How many customers per plan stayed (0) / churned (1)."""
    query = """
    MATCH (c:Customer)-[:HAS_SUBSCRIPTION_TYPE]->(s:SubscriptionType)
    MATCH (c)-[:HAS_CHURN_STATUS]->(cs:ChurnStatus)
    RETURN s.value AS subscription_type,
           cs.value AS churn,
           count(c) AS customer_count
    ORDER BY subscription_type, churn
    """
    return run_query(query)

def get_customers_by_subscription(subscription_type, limit=20):
    """Example customers on one plan."""
    query = """
    MATCH (c:Customer)-[:HAS_SUBSCRIPTION_TYPE]->(s:SubscriptionType {value: $subscription_type})
    OPTIONAL MATCH (c)-[:HAS_CHURN_STATUS]->(cs:ChurnStatus)
    RETURN c.customer_id AS customer_id,
           c.age AS age,
           s.value AS subscription_type,
           cs.value AS churn
    ORDER BY c.customer_id
    LIMIT $limit
    """
    return run_query(query, {
        "subscription_type": subscription_type,
        "limit": int(limit)
    })

def get_graph_counts():
    """Number of nodes of each customer-graph label."""
    query = """
    MATCH (c:Customer)
    WITH count(c) AS customers
    MATCH (g:Gender)
    WITH customers, count(g) AS genders
    MATCH (s:SubscriptionType)
    WITH customers, genders, count(s) AS subscription_types
    MATCH (cl:ContractLength)
    WITH customers, genders, subscription_types, count(cl) AS contract_lengths
    MATCH (cs:ChurnStatus)
    RETURN customers, genders, subscription_types,
           contract_lengths, count(cs) AS churn_statuses
    """
    results = run_query(query)
    return results[0] if results else {}


# ---------------- Retention knowledge graph (knowledge_graph.py) ----------------

def get_offers_with_rules(subscription_type=None):
    """Offers (optionally only those available on one plan) with their rules,
    target segment and plans."""
    query = """
    MATCH (o:Offer)
    WHERE $plan IS NULL OR (o)-[:AVAILABLE_ON]->(:SubscriptionType {value: $plan})
    OPTIONAL MATCH (o)-[:TARGETS]->(s:Segment)
    OPTIONAL MATCH (o)-[:AVAILABLE_ON]->(p:SubscriptionType)
    OPTIONAL MATCH (o)-[:REQUIRES]->(r:EligibilityRule)
    RETURN o.name AS offer, o.description AS description, o.benefit AS benefit,
           s.name AS segment,
           collect(DISTINCT p.value) AS plans,
           collect(DISTINCT {rule_id: r.rule_id, field: r.field, operator: r.operator,
                             value: r.value, description: r.description}) AS rules
    ORDER BY offer
    """
    return run_query(query, {"plan": subscription_type})


def get_segments_with_rules():
    query = """
    MATCH (s:Segment)
    OPTIONAL MATCH (s)-[:DEFINED_BY]->(r:EligibilityRule)
    OPTIONAL MATCH (o:Offer)-[:TARGETS]->(s)
    RETURN s.name AS segment, s.description AS description,
           collect(DISTINCT {rule_id: r.rule_id, field: r.field, operator: r.operator,
                             value: r.value, description: r.description}) AS rules,
           collect(DISTINCT o.name) AS offers
    ORDER BY segment
    """
    return run_query(query)


def get_upgrade_paths(subscription_type, contract_length):
    """Plans / contracts reachable by 1 or 2 UPGRADES_TO steps
    (e.g. Basic -> Standard -> Premium)."""
    query = """
    OPTIONAL MATCH (:SubscriptionType {value: $plan})-[:UPGRADES_TO*1..2]->(p:SubscriptionType)
    WITH collect(DISTINCT p.value) AS plan_upgrades
    OPTIONAL MATCH (:ContractLength {value: $contract})-[:UPGRADES_TO*1..2]->(c:ContractLength)
    RETURN plan_upgrades, collect(DISTINCT c.value) AS contract_upgrades
    """
    rows = run_query(query, {"plan": subscription_type, "contract": contract_length})
    return rows[0] if rows else {"plan_upgrades": [], "contract_upgrades": []}
