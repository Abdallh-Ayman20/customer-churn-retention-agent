"""Uniqueness constraints for the customer graph.

A constraint makes sure there is only ONE node with a given value
(e.g. one Customer per customer_id, one "Female" Gender node). It also
creates an index, so MERGE / MATCH by that value are fast.
"IF NOT EXISTS" makes it safe to run many times.
"""
from database import run_query

# Every node value below comes from an existing CSV column.
CONSTRAINTS = [
    "CREATE CONSTRAINT customer_id_unique IF NOT EXISTS FOR (n:Customer) REQUIRE n.customer_id IS UNIQUE",
    "CREATE CONSTRAINT gender_value_unique IF NOT EXISTS FOR (n:Gender) REQUIRE n.value IS UNIQUE",
    "CREATE CONSTRAINT subscription_type_value_unique IF NOT EXISTS FOR (n:SubscriptionType) REQUIRE n.value IS UNIQUE",
    "CREATE CONSTRAINT contract_length_value_unique IF NOT EXISTS FOR (n:ContractLength) REQUIRE n.value IS UNIQUE",
    "CREATE CONSTRAINT churn_status_value_unique IF NOT EXISTS FOR (n:ChurnStatus) REQUIRE n.value IS UNIQUE",
]


def create_schema():
    for statement in CONSTRAINTS:
        run_query(statement)
    return "Neo4j constraints created."
