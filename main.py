"""Main CLI entry point for the agentic data engineer."""

import argparse
import json
import sys
from pathlib import Path

from src.agent_core import DataEngineerAgent
from src.codegen.sql_generator import SQLGenerator
from src.codegen.pyspark_generator import PySparkGenerator


def run_pipeline(args):
    """Run the agent on a data source."""
    # Load source configuration
    if args.config:
        with open(args.config, "r") as f:
            import yaml
            config_data = yaml.safe_load(f)
    else:
        # Use command-line arguments
        config_data = {
            "source_name": args.source_name,
            "connector_type": args.connector_type,
            "source_config": json.loads(args.source_config) if args.source_config else {},
        }

    agent = DataEngineerAgent()

    print(f"🚀 Running agent on source: {config_data['source_name']}")

    result = agent.run(
        source_name=config_data["source_name"],
        connector_type=config_data["connector_type"],
        source_config=config_data["source_config"],
    )

    print(f"\n✅ Run completed in {result['duration_seconds']:.2f}s")
    print(f"Run ID: {result['run_id']}")

    if result["success"]:
        print(f"\n📊 Quality Report:")
        if result["quality_report"]:
            summary = result["quality_report"]["summary"]
            print(f"  - Critical issues: {summary['critical_count']}")
            print(f"  - Warnings: {summary['warning_count']}")
            print(f"  - Info: {summary['info_count']}")
            print(f"  - Schema drift: {summary['has_schema_drift']}")

        print(f"\n🤖 Decisions made: {len(result['decisions'])}")
        for decision in result["decisions"]:
            print(f"  - {decision['action']}: {decision['reasoning'][:80]}...")

        print(f"\n⚡ Actions executed: {len(result['action_results'])}")
        for action in result["action_results"]:
            status = "✓" if action["success"] else "✗"
            print(f"  {status} {action['action_type']}: {action['message']}")
    else:
        print(f"\n❌ Error: {result['error']}")
        sys.exit(1)


def list_runs(args):
    """List recent pipeline runs."""
    agent = DataEngineerAgent()
    runs = agent.get_recent_runs(args.limit)

    print(f"📋 Recent pipeline runs (showing {len(runs)}):\n")

    for run in runs:
        status = "✅" if run["summary"]["successful_actions"] > 0 else "⚠️"
        print(f"{status} {run['run_id'][:8]}... - {run['source_name']}")
        print(f"   Time: {run['timestamp']}")
        print(f"   Duration: {run['duration_seconds']:.2f}s")
        print(f"   Issues: {run['summary']['total_issues']} ({run['summary']['critical_issues']} critical)")
        print(f"   Decisions: {run['summary']['decisions_made']}")
        print()


def show_run(args):
    """Show details of a specific run."""
    agent = DataEngineerAgent()
    run = agent.get_run_details(args.run_id)

    if not run:
        print(f"❌ Run not found: {args.run_id}")
        sys.exit(1)

    print(f"📊 Run Details: {run['run_id']}\n")
    print(f"Source: {run['source_name']}")
    print(f"Time: {run['timestamp']}")
    print(f"Duration: {run['duration_seconds']:.2f}s")
    print(f"\nQuality Report:")
    print(f"  - Row count: {run['quality_report']['row_count']:,}")
    print(f"  - Issues: {run['summary']['total_issues']}")
    print(f"  - Critical: {run['summary']['critical_issues']}")

    print(f"\nDecisions ({len(run['decisions'])}):")
    for i, decision in enumerate(run["decisions"], 1):
        print(f"  {i}. {decision['action']} (confidence: {decision['confidence']:.2f})")
        print(f"     Reasoning: {decision['reasoning']}")

    print(f"\nActions ({len(run['action_results'])}):")
    for i, action in enumerate(run["action_results"], 1):
        status = "✓" if action["success"] else "✗"
        print(f"  {i}. {status} {action['action_type']}: {action['message']}")


def generate_sql(args):
    """Generate SQL code."""
    generator = SQLGenerator()

    print(f"🔧 Generating SQL for: {args.requirement}\n")

    sql = generator.generate(
        requirement=args.requirement,
        table_name=args.table,
        schema=json.loads(args.schema) if args.schema else None,
    )

    print("Generated SQL:")
    print("=" * 80)
    print(sql)
    print("=" * 80)

    # Validate
    is_valid, error = generator.validate_sql(sql)
    if is_valid:
        print("\n✅ SQL is valid")
    else:
        print(f"\n❌ SQL validation failed: {error}")


def generate_pyspark(args):
    """Generate PySpark code."""
    generator = PySparkGenerator()

    print(f"🔧 Generating PySpark for: {args.requirement}\n")

    code = generator.generate(
        requirement=args.requirement,
        schema=json.loads(args.schema) if args.schema else None,
    )

    print("Generated PySpark code:")
    print("=" * 80)
    print(code)
    print("=" * 80)

    # Validate
    is_valid, error = generator.validate_code(code)
    if is_valid:
        print("\n✅ Code is valid")
    else:
        print(f"\n❌ Code validation failed: {error}")


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Agentic Data Engineer - AI agent for data pipeline monitoring"
    )
    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # Run pipeline command
    run_parser = subparsers.add_parser("run", help="Run agent on a data source")
    run_parser.add_argument("--config", type=str, help="Path to YAML config file")
    run_parser.add_argument("--source-name", type=str, help="Name of data source")
    run_parser.add_argument("--connector-type", type=str, choices=["csv", "api", "database"], help="Connector type")
    run_parser.add_argument("--source-config", type=str, help="JSON source configuration")
    run_parser.set_defaults(func=run_pipeline)

    # List runs command
    list_parser = subparsers.add_parser("list", help="List recent pipeline runs")
    list_parser.add_argument("--limit", type=int, default=10, help="Number of runs to show")
    list_parser.set_defaults(func=list_runs)

    # Show run command
    show_parser = subparsers.add_parser("show", help="Show details of a specific run")
    show_parser.add_argument("run_id", type=str, help="Run ID to show")
    show_parser.set_defaults(func=show_run)

    # Generate SQL command
    sql_parser = subparsers.add_parser("gen-sql", help="Generate SQL code")
    sql_parser.add_argument("requirement", type=str, help="Natural language requirement")
    sql_parser.add_argument("--table", type=str, required=True, help="Table name")
    sql_parser.add_argument("--schema", type=str, help="JSON schema dict")
    sql_parser.set_defaults(func=generate_sql)

    # Generate PySpark command
    pyspark_parser = subparsers.add_parser("gen-pyspark", help="Generate PySpark code")
    pyspark_parser.add_argument("requirement", type=str, help="Natural language requirement")
    pyspark_parser.add_argument("--schema", type=str, help="JSON schema dict")
    pyspark_parser.set_defaults(func=generate_pyspark)

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    args.func(args)


if __name__ == "__main__":
    main()
