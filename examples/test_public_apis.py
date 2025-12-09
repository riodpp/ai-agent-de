"""Test multiple real public APIs."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.agent_core import DataEngineerAgent


def test_api(name, url, params=None, description=""):
    """Test a single API."""
    print(f"\n{'='*80}")
    print(f"Testing: {name}")
    print(f"Description: {description}")
    print(f"URL: {url}")
    print(f"{'='*80}\n")
    
    agent = DataEngineerAgent()
    
    config = {"url": url}
    if params:
        config["params"] = params
    
    result = agent.run(
        source_name=name,
        connector_type="api",
        source_config=config
    )
    
    if result["success"]:
        qr = result["quality_report"]
        print(f"✅ Success! Fetched {qr['row_count']} rows")
        print(f"   Issues: {len(qr['issues'])} ({qr['summary']['critical_count']} critical)")
        print(f"   Duration: {result['duration_seconds']:.2f}s")
    else:
        print(f"❌ Failed: {result.get('error', 'Unknown error')}")
    
    return result["success"]


def main():
    """Test multiple public APIs."""
    print("\n" + "="*80)
    print("🌐 Testing Real Public APIs")
    print("="*80)
    
    results = {}
    
    # Test 1: CoinGecko
    results["crypto"] = test_api(
        "crypto_prices",
        "https://api.coingecko.com/api/v3/coins/markets",
        {"vs_currency": "usd", "per_page": 50},
        "Top 50 cryptocurrencies by market cap"
    )
    
    # Test 2: REST Countries
    results["countries"] = test_api(
        "countries",
        "https://restcountries.com/v3.1/all",
        None,
        "All countries with detailed information"
    )
    
    # Test 3: Open Brewery DB
    results["breweries"] = test_api(
        "breweries",
        "https://api.openbrewerydb.org/v1/breweries",
        {"per_page": 50},
        "Breweries database"
    )
    
    # Test 4: Cat Facts
    results["cat_facts"] = test_api(
        "cat_facts",
        "https://catfact.ninja/facts",
        {"limit": 100},
        "Random cat facts"
    )
    
    # Test 5: JSONPlaceholder
    results["posts"] = test_api(
        "posts",
        "https://jsonplaceholder.typicode.com/posts",
        None,
        "Sample blog posts"
    )
    
    # Summary
    print("\n" + "="*80)
    print("📊 SUMMARY")
    print("="*80)
    
    passed = sum(1 for v in results.values() if v)
    total = len(results)
    
    print(f"\nTests passed: {passed}/{total}")
    print("\nResults:")
    for name, success in results.items():
        status = "✅" if success else "❌"
        print(f"  {status} {name}")
    
    print("\n" + "="*80)
    print("✅ Testing complete! Check logs/audit.json for details")
    print("="*80 + "\n")


if __name__ == "__main__":
    main()
