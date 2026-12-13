"""Airflow DAG: Norvale Pumps nightly ETL into Neo4j Aura.

extract -> clean -> validate -> load_nodes -> load_relationships -> graph_summary
Runs every night at 02:00. Each task reads and writes files under data/,
so you can open the files and see exactly what each step did.
"""
from datetime import datetime, timedelta

try:  # Airflow 3
    from airflow.sdk import dag, task
except ImportError:  # Airflow 2
    from airflow.decorators import dag, task


@dag(
    dag_id="norvale_etl",
    schedule="0 2 * * *",
    start_date=datetime(2026, 12, 1),
    catchup=False,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=2)},
    tags=["norvale", "neo4j", "etl"],
)
def norvale_etl():
    @task
    def extract():
        from etl.extract import extract as run
        return run()

    @task
    def clean():
        from etl.clean import clean as run
        return run()

    @task
    def validate():
        from etl.validate import validate as run
        return run()

    @task
    def load_nodes():
        from etl.load import load_nodes as run
        return run()

    @task
    def load_relationships():
        from etl.load import load_relationships as run
        return run()

    @task
    def graph_summary():
        from etl.load import graph_summary as run
        return run()

    extract() >> clean() >> validate() >> load_nodes() >> load_relationships() >> graph_summary()


norvale_etl()
