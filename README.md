# Agentic Data Engineer 🤖

An AI agent that monitors, debugs, and improves data pipelines autonomously. Think of it as a "junior data engineer" that can read logs, run quality checks, write SQL, and fix simple issues by itself.

## Features

✨ **Multi-Source Data Ingestion**
- CSV files (local or remote)
- REST APIs with pagination support
- SQL databases via SQLAlchemy

🔍 **Comprehensive Data Quality Checks**
- Null value detection and thresholds
- Duplicate row identification
- Statistical anomaly detection (Z-score based)
- Schema drift detection (added/removed columns, type changes)
- Suspicious value patterns

🧠 **LLM-Powered Decision Engine**
- Analyzes quality reports and makes intelligent decisions
- Actions: FIX, ALERT, RERUN, SKIP, UPDATE_SCHEMA
- Provides reasoning and confidence scores for every decision
- Uses OpenRouter for flexible LLM provider selection

⚡ **Automated Actions**
- Auto-fix data issues (remove duplicates, impute nulls)
- Send alerts via email or Slack
- Mark pipelines for re-run
- Update schema registry

💻 **Code Generation**
- Generate SQL transformations from natural language
- Generate PySpark code for distributed processing
- Template-based patterns for common operations
- Code validation and safety checks

📊 **Full Audit Trail**
- Logs all decisions with reasoning
- Tracks data lineage
- Performance metrics
- Structured JSON logging for easy querying

🔄 **Airflow Integration**
- Run as Airflow DAGs
- Local standalone mode or Docker deployment

## Technology Stack

- **LLM Provider**: OpenRouter (supports multiple models)
- **Data Warehouse**: DuckDB (embedded, serverless)
- **Orchestration**: Apache Airflow (local execution)
- **Agent Framework**: LangChain + LangGraph
- **Data Processing**: Pandas + DuckDB
- **Quality Validation**: Great Expectations

## Quick Start

### 1. Installation

```bash
# Clone the repository
cd /Users/riodpp/Documents/Projects/ai-agent-de

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configuration

```bash
# Copy environment template
cp .env.example .env

# Edit .env and add your OpenRouter API key
# OPENROUTER_API_KEY=your_key_here
```

### 3. Run Example Pipeline

```bash
# Run the example with sample data
python examples/sample_pipeline.py
```

This will:
1. Ingest data from `examples/data/customers.csv`
2. Run quality checks (detect nulls, duplicates, anomalies)
3. Make decisions using LLM
4. Execute actions (fix issues, send alerts)
5. Log everything to `logs/audit.json`

## Usage

### CLI Commands

#### Run Agent on Data Source

```bash
# From CSV file
python main.py run \
  --source-name customers \
  --connector-type csv \
  --source-config '{"path": "data/customers.csv"}'

# From API
python main.py run \
  --source-name api_data \
  --connector-type api \
  --source-config '{"url": "https://api.example.com/data", "data_path": "results"}'

# From database
python main.py run \
  --source-name db_table \
  --connector-type database \
  --source-config '{"connection_string": "postgresql://user:pass@localhost/db", "table": "users"}'

# Using config file
python main.py run --config config/pipeline.yaml
```

#### List Recent Runs

```bash
python main.py list --limit 10
```

#### Show Run Details

```bash
python main.py show <run-id>
```

#### Generate SQL

```bash
python main.py gen-sql "Remove duplicates based on email" \
  --table customers \
  --schema '{"email": "string", "name": "string"}'
```

#### Generate PySpark

```bash
python main.py gen-pyspark "Calculate total revenue by customer segment" \
  --schema '{"customer_id": "int", "segment": "string", "revenue": "float"}'
```

### Python API

```python
from src.agent_core import DataEngineerAgent

# Initialize agent
agent = DataEngineerAgent()

# Run on data source
result = agent.run(
    source_name="customers",
    connector_type="csv",
    source_config={"path": "data/customers.csv"}
)

# Check results
if result["success"]:
    print(f"Quality issues found: {len(result['quality_report']['issues'])}")
    print(f"Decisions made: {len(result['decisions'])}")
    
# Get recent runs
runs = agent.get_recent_runs(limit=5)

# Get specific run details
run_details = agent.get_run_details(run_id)
```

### Configuration File Format

Create a YAML config file (e.g., `config/pipeline.yaml`):

```yaml
source_name: customers
connector_type: csv
source_config:
  path: data/customers.csv
  delimiter: ","
  encoding: utf-8
```

## Airflow Integration

### Setup Airflow (Standalone Mode)

```bash
# Initialize Airflow database
export AIRFLOW_HOME=./airflow
airflow db init

# Create admin user
airflow users create \
    --username admin \
    --firstname Admin \
    --lastname User \
    --role Admin \
    --email admin@example.com

# Start Airflow standalone (includes webserver + scheduler)
airflow standalone
```

Access the UI at `http://localhost:8080`

### Create DAG

See `dags/example_agent_dag.py` for a sample DAG that runs the agent on a schedule.

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Data Sources                             │
│              CSV / API / Database / ...                      │
└────────────────────┬────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────┐
│                  Data Ingestion                              │
│         Connectors + Schema Registry                         │
└────────────────────┬────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────┐
│               Quality Validation                             │
│    Validators + Anomaly Detection + Reports                  │
└────────────────────┬────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────┐
│              Decision Engine (LLM)                           │
│         Analyze → Decide → Explain                           │
└────────────────────┬────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────┐
│              Action Executor                                 │
│      Fix / Alert / Rerun / Skip / Update Schema              │
└────────────────────┬────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────┐
│                 Audit Logger                                 │
│        Track decisions, actions, reasoning                   │
└─────────────────────────────────────────────────────────────┘
```

## Project Structure

```
ai-agent-de/
├── src/
│   ├── agent_core.py          # Main agent orchestrator (LangGraph)
│   ├── config.py              # Configuration management
│   ├── ingestion/             # Data connectors
│   │   ├── connectors.py      # CSV/API/DB connectors
│   │   └── schema_registry.py # Schema tracking & drift detection
│   ├── quality/               # Data quality
│   │   ├── validators.py      # Quality checks
│   │   ├── anomaly_detector.py # Anomaly detection
│   │   └── quality_report.py  # Report generation
│   ├── decision/              # Decision making
│   │   ├── decision_engine.py # LLM-powered decisions
│   │   └── action_executor.py # Action execution
│   ├── codegen/               # Code generation
│   │   ├── sql_generator.py   # SQL generation
│   │   └── pyspark_generator.py # PySpark generation
│   └── audit/                 # Logging & audit
│       └── audit_logger.py    # Audit trail
├── examples/
│   ├── data/                  # Sample data
│   └── sample_pipeline.py     # Example usage
├── dags/                      # Airflow DAGs
├── main.py                    # CLI entry point
├── requirements.txt           # Dependencies
└── .env.example              # Environment template
```

## Environment Variables

See `.env.example` for all configuration options:

- **OpenRouter**: API key, model selection
- **DuckDB**: Database path, memory limits
- **Quality Thresholds**: Max null %, anomaly scores
- **Alerts**: Email/Slack configuration
- **Logging**: Audit log paths

## Development

### Running Tests

```bash
pytest tests/ -v --cov=src
```

### Code Formatting

```bash
black src/ tests/
ruff check src/ tests/
```

## Examples of Agent Decisions

### Example 1: Duplicate Rows

**Issue**: 5% of rows are duplicates

**Decision**: FIX (confidence: 0.85)

**Reasoning**: "Duplicate percentage is manageable. Will remove duplicates before loading to warehouse."

**Action**: Removed duplicates, reduced dataset from 1000 to 950 rows

### Example 2: High Null Percentage

**Issue**: 45% null values in revenue column

**Decision**: ALERT (confidence: 0.9)

**Reasoning**: "High null percentage requires manual review. May indicate upstream data collection issue."

**Action**: Sent Slack alert to data team

### Example 3: Schema Drift

**Issue**: New column "customer_segment" added

**Decision**: UPDATE_SCHEMA (confidence: 0.9)

**Reasoning**: "New column detected. Safe to update schema registry."

**Action**: Updated schema registry with new column

## Roadmap

- [ ] Web dashboard for monitoring
- [ ] Support for streaming data sources
- [ ] ML-based anomaly detection
- [ ] Auto-remediation learning from human feedback
- [ ] Integration with dbt for transformation management
- [ ] Support for more data warehouses (Snowflake, BigQuery)

## License

MIT

## Contributing

Contributions welcome! Please open an issue or PR.
