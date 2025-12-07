"""Example pipeline demonstrating the agentic data engineer capabilities."""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.agent_core import DataEngineerAgent


def main():
    """Run example pipeline on sample customer data."""
    print("=" * 80)
    print("Agentic Data Engineer - Example Pipeline")
    print("=" * 80)
    print()

    # Initialize agent
    agent = DataEngineerAgent()

    # Configure data source
    source_config = {
        "path": "examples/data/customers.csv",
        "delimiter": ",",
        "encoding": "utf-8",
    }

    print("📊 Running agent on sample customer data...")
    print(f"   Source: {source_config['path']}")
    print()

    # Run the agent
    result = agent.run(
        source_name="customers",
        connector_type="csv",
        source_config=source_config,
    )

    # Display results
    print("=" * 80)
    print("RESULTS")
    print("=" * 80)
    print()

    print(f"✅ Run ID: {result['run_id']}")
    print(f"⏱️  Duration: {result['duration_seconds']:.2f} seconds")
    print(f"🎯 Success: {result['success']}")
    print()

    if result["success"]:
        # Quality report
        if result["quality_report"]:
            qr = result["quality_report"]
            summary = qr["summary"]

            print("📋 QUALITY REPORT")
            print(f"   Row count: {qr['row_count']:,}")
            print(f"   Critical issues: {summary['critical_count']}")
            print(f"   Warnings: {summary['warning_count']}")
            print(f"   Info issues: {summary['info_count']}")
            print(f"   Schema drift: {summary['has_schema_drift']}")
            print()

            # Show issues
            if qr["issues"]:
                print("   Issues found:")
                for issue in qr["issues"][:5]:  # Show first 5
                    print(f"   - [{issue['severity'].upper()}] {issue['check_name']}: {issue['description']}")
                if len(qr["issues"]) > 5:
                    print(f"   ... and {len(qr['issues']) - 5} more")
                print()

        # Decisions
        if result["decisions"]:
            print("🤖 DECISIONS MADE")
            for i, decision in enumerate(result["decisions"], 1):
                print(f"   {i}. Action: {decision['action']}")
                print(f"      Confidence: {decision['confidence']:.2f}")
                print(f"      Reasoning: {decision['reasoning']}")
                print()

        # Actions
        if result["action_results"]:
            print("⚡ ACTIONS EXECUTED")
            for i, action in enumerate(result["action_results"], 1):
                status = "✓" if action["success"] else "✗"
                print(f"   {i}. {status} {action['action_type']}: {action['message']}")
            print()

        print("=" * 80)
        print("✅ Pipeline completed successfully!")
        print(f"📝 Check logs/audit.json for full audit trail")
        print("=" * 80)

    else:
        print(f"❌ Pipeline failed: {result['error']}")


if __name__ == "__main__":
    main()
