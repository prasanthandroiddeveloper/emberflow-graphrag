"""Run the same ETL on your laptop, without Airflow (handy for testing).

    python run_etl.py            # all steps, including the load into Neo4j
    python run_etl.py --no-load  # only extract, clean, validate (no Neo4j needed)
"""
import sys
from pathlib import Path

from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent / "dags"))
load_dotenv()

from etl.clean import clean  # noqa: E402
from etl.extract import extract  # noqa: E402
from etl.validate import validate  # noqa: E402

extract()
clean()
validate()

if "--no-load" not in sys.argv:
    from etl.load import graph_summary, load_nodes, load_relationships

    load_nodes()
    load_relationships()
    graph_summary()
