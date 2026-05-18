from datetime import datetime, timedelta
from pathlib import Path

from airflow import DAG
from airflow.operators.python import PythonOperator

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def ingest():
    import sys
    sys.path.insert(0, str(PROJECT_ROOT / "src"))
    from ingestion.adzuna_client import fetch_all, save_raw
    postings = fetch_all()
    save_raw(postings)


def transform():
    import sys
    sys.path.insert(0, str(PROJECT_ROOT / "src"))
    from transform.jobs import run
    run()


default_args = {
    "owner": "airflow",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "email_on_failure": False,
}

with DAG(
    dag_id="job_market_pipeline",
    default_args=default_args,
    description="Fetch job postings from Adzuna and load into DuckDB",
    schedule_interval="@weekly",
    start_date=datetime(2024, 1, 1),
    catchup=False,
    tags=["job-market", "adzuna"],
) as dag:
    ingest_task = PythonOperator(
        task_id="ingest",
        python_callable=ingest,
    )

    transform_task = PythonOperator(
        task_id="transform",
        python_callable=transform,
    )

    ingest_task >> transform_task
