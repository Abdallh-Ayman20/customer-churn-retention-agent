"""Import the customers of the CSV into Neo4j.

For every CSV row we create (or update) one Customer node and link it to
shared category nodes:
    (Customer)-[:HAS_GENDER]->(Gender)
    (Customer)-[:HAS_SUBSCRIPTION_TYPE]->(SubscriptionType)
    (Customer)-[:HAS_CONTRACT_LENGTH]->(ContractLength)
    (Customer)-[:HAS_CHURN_STATUS]->(ChurnStatus)

Usage:  python import_data.py ../data/customer_churn_dataset-training-master.csv --limit 50000
"""
import argparse
import pandas as pd
from database import run_query, verify_connection, close_connection
from schema import create_schema

# columns we read from the CSV
CSV_COLUMNS = [
    "CustomerID", "Age", "Gender", "Tenure", "Usage Frequency",
    "Support Calls", "Payment Delay", "Subscription Type",
    "Contract Length", "Total Spend", "Last Interaction", "Churn"
]

INTEGER_COLUMNS = {
    "CustomerID", "Age", "Tenure", "Usage Frequency",
    "Support Calls", "Payment Delay", "Last Interaction", "Churn"
}

# One query imports a whole batch: UNWIND turns the list $rows into one row
# at a time. MERGE = "create it only if it does not exist yet", so running
# the import twice does not create duplicates.
IMPORT_QUERY = """
UNWIND $rows AS row
MERGE (c:Customer {customer_id: row.customer_id})
SET c.age = row.age,
    c.tenure = row.tenure,
    c.usage_frequency = row.usage_frequency,
    c.support_calls = row.support_calls,
    c.payment_delay = row.payment_delay,
    c.total_spend = row.total_spend,
    c.last_interaction = row.last_interaction

MERGE (g:Gender {value: row.gender})
MERGE (s:SubscriptionType {value: row.subscription_type})
MERGE (cl:ContractLength {value: row.contract_length})
MERGE (cs:ChurnStatus {value: row.churn})

MERGE (c)-[:HAS_GENDER]->(g)
MERGE (c)-[:HAS_SUBSCRIPTION_TYPE]->(s)
MERGE (c)-[:HAS_CONTRACT_LENGTH]->(cl)
MERGE (c)-[:HAS_CHURN_STATUS]->(cs)
"""

def to_python_value(value, column):
    """pandas gives numpy numbers / NaN; Neo4j needs plain int, float or None."""
    if pd.isna(value):
        return None
    if column in INTEGER_COLUMNS:
        return int(value)
    return float(value)

def import_csv(csv_path, batch_size=5000, limit=None):
    """Read the CSV in chunks of `batch_size` rows (so memory stays small) and
    send each chunk to Neo4j in one query. `limit` = only the first N rows."""
    verify_connection()
    create_schema()

    total_imported = 0
    reader = pd.read_csv(csv_path, usecols=CSV_COLUMNS, chunksize=batch_size, nrows=limit)

    for chunk in reader:
        # The supplied CSV contains one completely empty row; it has no CustomerID
        # and therefore cannot represent a Customer node.
        chunk = chunk.dropna(subset=["CustomerID"])

        rows = []
        for record in chunk.to_dict(orient="records"):
            row = {
                "customer_id": to_python_value(record["CustomerID"], "CustomerID"),
                "age": to_python_value(record["Age"], "Age"),
                "gender": str(record["Gender"]),
                "tenure": to_python_value(record["Tenure"], "Tenure"),
                "usage_frequency": to_python_value(record["Usage Frequency"], "Usage Frequency"),
                "support_calls": to_python_value(record["Support Calls"], "Support Calls"),
                "payment_delay": to_python_value(record["Payment Delay"], "Payment Delay"),
                "subscription_type": str(record["Subscription Type"]),
                "contract_length": str(record["Contract Length"]),
                "total_spend": to_python_value(record["Total Spend"], "Total Spend"),
                "last_interaction": to_python_value(record["Last Interaction"], "Last Interaction"),
                "churn": str(int(record["Churn"])),
            }
            rows.append(row)

        if rows:
            run_query(IMPORT_QUERY, {"rows": rows})
            total_imported += len(rows)
            print(f"Imported {total_imported:,} customers")

    print(f"Finished. Customers processed: {total_imported:,}")
    return total_imported

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Import the supplied customer churn CSV into Neo4j.")
    parser.add_argument("csv_path", help="Path to customer_churn_dataset-training-master.csv")
    parser.add_argument("--batch-size", type=int, default=5000)
    parser.add_argument("--limit", type=int, default=None,
                        help="Import only the first N rows (Neo4j Aura Free has a node limit)")
    args = parser.parse_args()
    import_csv(args.csv_path, args.batch_size, args.limit)
    close_connection()
