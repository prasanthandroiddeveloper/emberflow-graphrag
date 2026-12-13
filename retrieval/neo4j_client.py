"""Run Cypher on Neo4j in READ mode only. The copilot can never change the graph."""
from neo4j import READ_ACCESS, GraphDatabase

from retrieval.config import neo4j_database, neo4j_settings

MAX_ROWS = 200
_driver = None


def get_driver():
    global _driver
    if _driver is None:
        uri, user, password = neo4j_settings()
        _driver = GraphDatabase.driver(uri, auth=(user, password))
    return _driver


def run_read(cypher, params=None):
    """Run one query in a read-only transaction and return a list of dicts."""
    with get_driver().session(database=neo4j_database(), default_access_mode=READ_ACCESS) as session:
        return session.execute_read(lambda tx: tx.run(cypher, params or {}).data()[:MAX_ROWS])


def is_connected():
    try:
        get_driver().verify_connectivity()
        return True
    except Exception:
        return False
