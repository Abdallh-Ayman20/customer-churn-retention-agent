"""Connection to Neo4j. Every other Neo4j file uses run_query() from here.

Settings come from environment variables (.env locally, Streamlit secrets
on the cloud): NEO4J_URI, NEO4J_USERNAME, NEO4J_PASSWORD, NEO4J_DATABASE.
"""
import os
from neo4j import GraphDatabase
from dotenv import load_dotenv

load_dotenv()  # read .env (if it exists) into environment variables

NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USERNAME = os.getenv("NEO4J_USERNAME", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")
NEO4J_DATABASE = os.getenv("NEO4J_DATABASE", "neo4j")

if not NEO4J_PASSWORD:
    raise RuntimeError("Set NEO4J_PASSWORD in your .env file before running the project.")

# One driver for the whole program (it keeps a pool of connections).
# connection_timeout: if Neo4j is unreachable we fail after 10 s instead of
# hanging, so the agent can report the error and keep using the other tools.
_driver = GraphDatabase.driver(
    NEO4J_URI,
    auth=(NEO4J_USERNAME, NEO4J_PASSWORD),
    connection_timeout=10,
)


def verify_connection():
    """Raise an error if Neo4j cannot be reached or the password is wrong."""
    _driver.verify_connectivity()
    return True


def close_connection():
    _driver.close()


def run_query(query, parameters=None):
    """Run one Cypher query and return the rows as a list of dicts.
    Values are passed as $parameters (never pasted into the text) - this is
    safer and lets Neo4j reuse the query plan."""
    with _driver.session(database=NEO4J_DATABASE) as session:
        result = session.run(query, parameters or {})
        return [record.data() for record in result]
