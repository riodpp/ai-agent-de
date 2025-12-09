"""Example pipeline using a public API (JSONPlaceholder)."""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.agent_core import DataEngineerAgent


def main():
    """Run example pipeline on public API data."""
    print("=" * 80)
    print("Agentic Data Engineer - Public API Example")
    print("=" * 80)
    print()

    # Initialize agent
    agent = DataEngineerAgent()

    # Example 1: JSONPlaceholder Users API
    print("📊 Example 1: Fetching users from JSONPlaceholder API...")
    print("   API: https://jsonplaceholder.typicode.com/users")
    print()

    source_config = {
        "url": "https://jsonplaceholder.typicode.com/users",
        "headers": {"Accept": "application/json"},
    }

    result = agent.run(
        source_name="jsonplaceholder_users",
        connector_type="api",
        source_config=source_config,
    )

    # Display results
    print("=" * 80)
    print("RESULTS - Users API")
    print("=" * 80)
    print()

    print(f"✅ Run ID: {result['run_id']}")
    print(f"⏱️  Duration: {result['duration_seconds']:.2f} seconds")
    print(f"🎯 Success: {result['success']}")
    print()

    if result["success"]:
        if result["quality_report"]:
            qr = result["quality_report"]
            summary = qr["summary"]

            print("📋 QUALITY REPORT")
            print(f"   Row count: {qr['row_count']:,}")
            print(f"   Critical issues: {summary['critical_count']}")
            print(f"   Warnings: {summary['warning_count']}")
            print(f"   Info issues: {summary['info_count']}")
            print()

            if qr["issues"]:
                print("   Issues found:")
                for issue in qr["issues"][:5]:
                    print(f"   - [{issue['severity'].upper()}] {issue['check_name']}: {issue['description']}")
                if len(qr["issues"]) > 5:
                    print(f"   ... and {len(qr['issues']) - 5} more")
                print()

        if result["decisions"]:
            print("🤖 DECISIONS MADE")
            for i, decision in enumerate(result["decisions"], 1):
                print(f"   {i}. Action: {decision['action']}")
                print(f"      Confidence: {decision['confidence']:.2f}")
                print(f"      Reasoning: {decision['reasoning']}")
                print()

        if result["action_results"]:
            print("⚡ ACTIONS EXECUTED")
            for i, action in enumerate(result["action_results"], 1):
                status = "✓" if action["success"] else "✗"
                print(f"   {i}. {status} {action['action_type']}: {action['message']}")
            print()

    else:
        print(f"❌ Pipeline failed: {result['error']}")

    print()
    print("=" * 80)

    # Example 2: Posts API with pagination
    print()
    print("📊 Example 2: Fetching posts with pagination...")
    print("   API: https://jsonplaceholder.typicode.com/posts")
    print()

    source_config_posts = {
        "url": "https://jsonplaceholder.typicode.com/posts",
        "headers": {"Accept": "application/json"},
        "pagination": {
            "page_param": "_page",
            "page_size_param": "_limit",
            "page_size": 20,
            "max_pages": 3,  # Fetch 3 pages (60 posts total)
        },
    }

    result_posts = agent.run(
        source_name="jsonplaceholder_posts",
        connector_type="api",
        source_config=source_config_posts,
    )

    print("=" * 80)
    print("RESULTS - Posts API (Paginated)")
    print("=" * 80)
    print()

    print(f"✅ Run ID: {result_posts['run_id']}")
    print(f"⏱️  Duration: {result_posts['duration_seconds']:.2f} seconds")
    print(f"🎯 Success: {result_posts['success']}")
    print()

    if result_posts["success"] and result_posts["quality_report"]:
        qr = result_posts["quality_report"]
        print(f"📋 Row count: {qr['row_count']:,} posts fetched")
        print()

    print("=" * 80)
    print("✅ API pipeline examples completed!")
    print(f"📝 Check logs/audit.json for full audit trail")
    print("=" * 80)


if __name__ == "__main__":
    main()
