# Quick Start Guide

## Installation

```bash
# 1. Navigate to project
cd /Users/riodpp/Documents/Projects/ai-agent-de

# 2. Run setup script
chmod +x setup.sh
./setup.sh

# 3. Activate virtual environment
source venv/bin/activate

# 4. Add your OpenRouter API key to .env
# Edit .env and set: OPENROUTER_API_KEY=your_key_here
```

## Run Example

```bash
# Run the example pipeline
python examples/sample_pipeline.py
```

## CLI Usage

```bash
# Run agent on CSV file
python main.py run \
  --source-name customers \
  --connector-type csv \
  --source-config '{"path": "data/customers.csv"}'

# List recent runs
python main.py list

# Show run details
python main.py show <run-id>

# Generate SQL
python main.py gen-sql "Remove duplicates" --table customers

# Generate PySpark
python main.py gen-pyspark "Calculate revenue by segment"
```

## Python API

```python
from src.agent_core import DataEngineerAgent

agent = DataEngineerAgent()

result = agent.run(
    source_name="customers",
    connector_type="csv",
    source_config={"path": "data/customers.csv"}
)

print(f"Success: {result['success']}")
print(f"Issues found: {len(result['quality_report']['issues'])}")
```

## Configuration

Edit `.env` file:

```bash
# Required
OPENROUTER_API_KEY=your_key_here

# Optional
OPENROUTER_MODEL=anthropic/claude-3.5-sonnet
MAX_NULL_PERCENTAGE=5.0
MAX_ANOMALY_SCORE=3.0
```

## Airflow Setup

```bash
# Initialize Airflow
export AIRFLOW_HOME=./airflow
airflow db init

# Create admin user
airflow users create --username admin --password admin --role Admin --email admin@example.com

# Start Airflow
airflow standalone

# Access UI at http://localhost:8080
```

## What the Agent Does

1. **Ingests** data from CSV/API/Database
2. **Validates** data quality (nulls, duplicates, anomalies, schema drift)
3. **Decides** what action to take using LLM (fix/alert/rerun/skip)
4. **Executes** actions automatically
5. **Logs** everything with reasoning for audit trail

## Example Output

```
✅ Run ID: abc-123
⏱️  Duration: 2.5 seconds

📋 QUALITY REPORT
   Row count: 20
   Critical issues: 0
   Warnings: 2

🤖 DECISIONS MADE
   1. fix: Remove duplicates (confidence: 0.85)
   2. skip: Minor nulls below threshold (confidence: 0.60)

⚡ ACTIONS EXECUTED
   1. ✓ Removed 1 duplicate rows
   2. ✓ Skipped - no action needed
```

## Next Steps

1. Add your OpenRouter API key to `.env`
2. Run the example: `python examples/sample_pipeline.py`
3. Check audit logs: `logs/audit.json`
4. Customize for your data sources
5. Set up Airflow for scheduled runs

## Need Help?

- See `README.md` for full documentation
- See `walkthrough.md` for detailed feature overview
- Check `examples/sample_pipeline.py` for usage examples
