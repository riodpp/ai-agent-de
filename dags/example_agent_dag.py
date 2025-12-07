"""Example Airflow DAG for running the agentic data engineer."""

from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.agent_core import DataEngineerAgent


def run_agent_pipeline(**context):
    """Run the agent on configured data source."""
    # Get configuration from DAG params or use defaults
    source_name = context["params"].get("source_name", "customers")
    connector_type = context["params"].get("connector_type", "csv")
    source_config = context["params"].get("source_config", {
        "path": "examples/data/customers.csv"
    })

    # Initialize and run agent
    agent = DataEngineerAgent()

    result = agent.run(
        source_name=source_name,
        connector_type=connector_type,
        source_config=source_config,
    )

    # Log results
    print(f"Run ID: {result['run_id']}")
    print(f"Success: {result['success']}")
    print(f"Duration: {result['duration_seconds']:.2f}s")

    if result["success"]:
        print(f"Decisions made: {len(result['decisions'])}")
        print(f"Actions executed: {len(result['action_results'])}")

        # Push run_id to XCom for downstream tasks
        context["task_instance"].xcom_push(key="run_id", value=result["run_id"])
    else:
        raise Exception(f"Agent pipeline failed: {result['error']}")

    return result


def check_critical_issues(**context):
    """Check if there were critical issues and alert if needed."""
    ti = context["task_instance"]
    run_id = ti.xcom_pull(task_ids="run_agent", key="run_id")

    agent = DataEngineerAgent()
    run_details = agent.get_run_details(run_id)

    if run_details:
        critical_count = run_details["summary"]["critical_issues"]
        if critical_count > 0:
            print(f"⚠️  WARNING: {critical_count} critical issues found!")
            # Here you could send additional alerts, create tickets, etc.
        else:
            print("✅ No critical issues found")


# Default arguments
default_args = {
    "owner": "data-team",
    "depends_on_past": False,
    "email_on_failure": True,
    "email_on_retry": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
}

# Define the DAG
with DAG(
    dag_id="agentic_data_engineer_pipeline",
    default_args=default_args,
    description="Run agentic data engineer on data sources",
    schedule_interval="0 */6 * * *",  # Run every 6 hours
    start_date=datetime(2024, 1, 1),
    catchup=False,
    tags=["data-quality", "agent"],
    params={
        "source_name": "customers",
        "connector_type": "csv",
        "source_config": {"path": "examples/data/customers.csv"},
    },
) as dag:

    # Task 1: Run the agent
    run_agent_task = PythonOperator(
        task_id="run_agent",
        python_callable=run_agent_pipeline,
        provide_context=True,
    )

    # Task 2: Check for critical issues
    check_issues_task = PythonOperator(
        task_id="check_critical_issues",
        python_callable=check_critical_issues,
        provide_context=True,
    )

    # Define task dependencies
    run_agent_task >> check_issues_task
