"""Step 4 - LOAD: put the valid rows into Neo4j.

Always in this order:  constraints  ->  nodes  ->  relationships.
Every statement uses MERGE, so running the load twice never makes copies.
Rows are sent in batches with UNWIND (one call per batch, not per row).
"""
import pandas as pd
from neo4j import GraphDatabase

from etl.config import VALID_DIR, neo4j_database, neo4j_settings

BATCH = 500

CONSTRAINTS = [
    "CREATE CONSTRAINT plant_id IF NOT EXISTS FOR (n:Plant) REQUIRE n.plant_id IS UNIQUE",
    "CREATE CONSTRAINT product_id IF NOT EXISTS FOR (n:Product) REQUIRE n.product_id IS UNIQUE",
    "CREATE CONSTRAINT part_no IF NOT EXISTS FOR (n:Part) REQUIRE n.part_no IS UNIQUE",
    "CREATE CONSTRAINT supplier_id IF NOT EXISTS FOR (n:Supplier) REQUIRE n.supplier_id IS UNIQUE",
]

# (file, Cypher). The nodes are taken from the same 3 files.
NODES = [
    ("builds.csv", """
        UNWIND $rows AS row
        MERGE (pl:Plant {plant_id: row.plant_id})
        SET pl.name = row.plant_name, pl.city = row.city
        MERGE (pr:Product {product_id: row.product_id})
        SET pr.name = row.product_name"""),
    ("product_bom.csv", """
        UNWIND $rows AS row
        MERGE (pa:Part {part_no: row.part_no})
        SET pa.name = row.part_name"""),
    ("supplies.csv", """
        UNWIND $rows AS row
        MERGE (s:Supplier {supplier_id: row.supplier_id})
        SET s.name = row.supplier_name"""),
]

# (file, Cypher). Each row of the file becomes one relationship.
# MATCH both ends first: a link can only join things that already exist.
RELATIONSHIPS = [
    ("builds.csv", """
        UNWIND $rows AS row
        MATCH (pl:Plant {plant_id: row.plant_id})
        MATCH (pr:Product {product_id: row.product_id})
        MERGE (pl)-[:BUILDS]->(pr)"""),
    ("product_bom.csv", """
        UNWIND $rows AS row
        MATCH (pr:Product {product_id: row.product_id})
        MATCH (pa:Part {part_no: row.part_no})
        MERGE (pr)-[r:CONTAINS]->(pa)
        SET r.qty = toInteger(row.qty)"""),
    ("supplies.csv", """
        UNWIND $rows AS row
        MATCH (s:Supplier {supplier_id: row.supplier_id})
        MATCH (pa:Part {part_no: row.part_no})
        MERGE (s)-[r:SUPPLIES]->(pa)
        SET r.lead_days = toInteger(row.lead_days)"""),
]


def _rows(name):
    df = pd.read_csv(VALID_DIR / name, dtype=str, keep_default_na=False)
    return df.to_dict("records")


def _run(steps):
    uri, user, password = neo4j_settings()
    counts = {}
    with GraphDatabase.driver(uri, auth=(user, password)) as driver:
        driver.verify_connectivity()
        with driver.session(database=neo4j_database()) as session:
            for stmt in CONSTRAINTS:
                session.run(stmt).consume()
            for name, cypher in steps:
                rows = _rows(name)
                for i in range(0, len(rows), BATCH):
                    session.execute_write(lambda tx, b: tx.run(cypher, rows=b).consume(), rows[i:i + BATCH])
                counts[name] = len(rows)
    return counts


def load_nodes():
    counts = _run(NODES)
    print("LOAD NODES rows sent:", counts)
    return counts


def load_relationships():
    counts = _run(RELATIONSHIPS)
    print("LOAD RELATIONSHIPS rows sent:", counts)
    return counts


def graph_summary():
    """Count what is in the graph now - proves a second run makes no copies."""
    uri, user, password = neo4j_settings()
    with GraphDatabase.driver(uri, auth=(user, password)) as driver:
        with driver.session(database=neo4j_database()) as session:
            nodes = session.run("MATCH (n) RETURN count(n) AS c").single()["c"]
            rels = session.run("MATCH ()-[r]->() RETURN count(r) AS c").single()["c"]
    print(f"GRAPH NOW: {nodes} nodes, {rels} relationships")
    return {"nodes": nodes, "relationships": rels}
