# Customer Churn Retention Agent -- Neo4j Graph (Person 3)

## 1. Overview

This module stores customer information from the supplied customer churn
CSV dataset in Neo4j and exposes Python functions for querying the
graph.

**Data integrity rule:** The graph is built only from the supplied CSV
file. No synthetic customers, invented offers, or additional records are
created.

## 2. Graph schema

### Nodes

  -----------------------------------------------------------------------
  Node label              Meaning                 Source
  ----------------------- ----------------------- -----------------------
  `Customer`              One customer record     CSV rows with a valid
                                                  `CustomerID`

  `Gender`                Gender category         `Gender` column

  `SubscriptionType`      Subscription category   `Subscription Type`
                                                  column

  `ContractLength`        Contract category       `Contract Length`
                                                  column

  `ChurnStatus`           Churn value (`0` or     `Churn` column
                          `1`)                    
  -----------------------------------------------------------------------

### Relationships

Each customer is connected to the four categorical values recorded for
that customer:

``` text
(Customer)-[:HAS_GENDER]->(Gender)
(Customer)-[:HAS_SUBSCRIPTION_TYPE]->(SubscriptionType)
(Customer)-[:HAS_CONTRACT_LENGTH]->(ContractLength)
(Customer)-[:HAS_CHURN_STATUS]->(ChurnStatus)
```

### Customer properties

The `Customer` node stores the dataset fields:

-   `customer_id`
-   `age`
-   `tenure`
-   `usage_frequency`
-   `support_calls`
-   `payment_delay`
-   `total_spend`
-   `last_interaction`

Categorical values are represented by connected nodes.

## 3. Dataset used

CSV file expected:

`customer_churn_dataset-training-master.csv`

Columns used:

`CustomerID`, `Age`, `Gender`, `Tenure`, `Usage Frequency`,
`Support Calls`, `Payment Delay`, `Subscription Type`,
`Contract Length`, `Total Spend`, `Last Interaction`, `Churn`.

Rows without a valid `CustomerID` are skipped. The import process reads
the CSV in batches.

## 4. Requirements

-   Python 3.10 or newer
-   Neo4j Desktop or another reachable Neo4j DBMS
-   A running Neo4j database
-   Python packages listed in `requirements.txt`

Install dependencies:

``` bash
pip install -r requirements.txt
```

## 5. Configuration

Create a `.env` file in the project directory, based on `.env.example`:

``` env
NEO4J_URI=bolt://localhost:7687
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=YOUR_NEO4J_PASSWORD
NEO4J_DATABASE=neo4j
```

Replace `YOUR_NEO4J_PASSWORD` with your own local Neo4j password.

**Security:** Never commit or send `.env`. Share `.env.example` only.
Each teammate should configure their own credentials and database
connection.

## 6. Import the CSV into Neo4j

Make sure the Neo4j database is running, activate your virtual
environment, and run:

``` bash
python import_data.py "C:\path\to\customer_churn_dataset-training-master.csv"
```

Use the actual path to the supplied CSV on your machine.

The importer creates the schema constraints and imports the dataset in
batches. It uses `MERGE` for graph entities and skips rows with no
`CustomerID`.

The completed import on the original machine processed **440,832
customer records**.

## 7. Available query functions

The following functions are available in `queries.py`:

-   `get_customer_by_id(customer_id)`
-   `get_customers_by_churn(churn, limit=20)`
-   `count_by_subscription_and_churn()`
-   `get_customers_by_subscription(subscription_type, limit=20)`
-   `get_graph_counts()`

## 8. Integration interface for Person 5 / LangGraph

Import the public functions from `graph_service.py`:

``` python
from graph_service import (
    customer_profile_tool,
    churn_customers_tool,
    subscription_churn_summary_tool,
    subscription_customers_tool,
    graph_statistics_tool,
)
```

  ---------------------------------------------------------------------------------------
  Function                            Parameters                  Purpose
  ----------------------------------- --------------------------- -----------------------
  `customer_profile_tool`             `customer_id: int`          Get one customer's
                                                                  dataset fields and
                                                                  linked categories

  `churn_customers_tool`              `churn: int`,               Get customers with
                                      `limit: int = 20`           churn value `0` or `1`

  `subscription_churn_summary_tool`   None                        Count customers grouped
                                                                  by subscription type
                                                                  and churn

  `subscription_customers_tool`       `subscription_type: str`,   Get customers with
                                      `limit: int = 20`           `Basic`, `Standard`, or
                                                                  `Premium` subscription

  `graph_statistics_tool`             None                        Get graph node counts
  ---------------------------------------------------------------------------------------

Example:

``` python
profile = customer_profile_tool(2)
summary = subscription_churn_summary_tool()
churned = churn_customers_tool(1, 5)
```

These are plain Python functions. They are **not** decorated as
LangChain tools yet; the integration owner can wrap/register them for
the project's LangGraph workflow.

The Neo4j database must be running and the `.env` file must be
configured wherever these functions execute.

## 9. Verification

Test the database connection:

``` bash
python -c "from database import verify_connection, close_connection; verify_connection(); print('Neo4j Connected Successfully!'); close_connection()"
```

Test the graph service:

``` bash
python -c "from graph_service import customer_profile_tool, churn_customers_tool, subscription_churn_summary_tool, subscription_customers_tool, graph_statistics_tool; print('PROFILE:', customer_profile_tool(2)); print('CHURN:', len(churn_customers_tool(1, 3))); print('SUMMARY:', len(subscription_churn_summary_tool())); print('SUBSCRIPTION:', len(subscription_customers_tool('Basic', 3))); print('STATS:', graph_statistics_tool())"
```

### Verified import results

The completed local database contains:

  Node label                   Count
  -------------------- -------------
  `Customer`                 440,832
  `Gender`                         2
  `SubscriptionType`               3
  `ContractLength`                 3
  `ChurnStatus`                    2
  **Total nodes**        **440,842**

There are **1,763,328 relationships** (four per customer).

The graph service functions were tested successfully against this
database.

## 10. Project files

  File                 Responsibility
  -------------------- -------------------------------------------------
  `database.py`        Neo4j connection and query execution helper
  `schema.py`          Graph constraints
  `import_data.py`     CSV-to-Neo4j batch import
  `queries.py`         Cypher-backed query functions
  `graph_service.py`   Public functions for integration with the agent
  `requirements.txt`   Python dependencies
  `.env.example`       Example connection configuration
  `README.md`          Setup, schema, import, and integration guide

## 11. Handoff notes

Send the project source files and this README to the team. Do **not**
send:

-   `.env` (contains your database credentials)
-   `venv/` (each teammate should create their own virtual environment)

For another teammate to run the graph functions, they need access to a
running Neo4j database containing the imported graph, plus their own
`.env` configuration. Sending the Python files alone does not give them
access to your local Neo4j database.
