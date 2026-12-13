"""Shared settings for the Norvale ETL: folders, file list and Neo4j connection."""
import os
from pathlib import Path

# In Docker, DATA_DIR=/opt/airflow/data. On your laptop it defaults to <project>/data.
DATA_DIR = Path(os.getenv("DATA_DIR", Path(__file__).resolve().parents[2] / "data"))
RAW_DIR = DATA_DIR / "raw"          # what the source systems drop (ERP, MES, quality)
STAGING_DIR = DATA_DIR / "staging"  # extract copies raw files here
CLEAN_DIR = DATA_DIR / "clean"      # cleaned files
VALID_DIR = DATA_DIR / "valid"      # rows that passed the ontology rules
REJECT_DIR = DATA_DIR / "rejects"   # rows that failed, with a reason
REPORT_DIR = DATA_DIR / "reports"   # one JSON report per run

# 3 files, one relationship each:
#   builds.csv       (Plant)-[:BUILDS]->(Product)
#   product_bom.csv  (Product)-[:CONTAINS]->(Part)
#   supplies.csv     (Supplier)-[:SUPPLIES]->(Part)
FILES = ["builds.csv", "product_bom.csv", "supplies.csv"]


def neo4j_settings():
    # Aura's downloaded credentials file uses NEO4J_USERNAME; NEO4J_USER also works.
    return (
        os.environ["NEO4J_URI"],
        os.environ.get("NEO4J_USERNAME") or os.environ.get("NEO4J_USER", "neo4j"),
        os.environ["NEO4J_PASSWORD"],
    )


def neo4j_database():
    """Database name from NEO4J_DATABASE, or None for the server's default."""
    return os.environ.get("NEO4J_DATABASE") or None
