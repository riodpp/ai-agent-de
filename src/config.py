"""Configuration management for the agentic data engineer."""

from pathlib import Path
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class OpenRouterConfig(BaseSettings):
    """OpenRouter LLM configuration."""

    api_key: str = Field(..., alias="OPENROUTER_API_KEY")
    model: str = Field(
        default="anthropic/claude-3.5-sonnet", alias="OPENROUTER_MODEL"
    )
    base_url: str = Field(
        default="https://openrouter.ai/api/v1", alias="OPENROUTER_BASE_URL"
    )
    temperature: float = 0.1
    max_tokens: int = 4000

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


class DuckDBConfig(BaseSettings):
    """DuckDB data warehouse configuration."""

    path: str = Field(default="data/warehouse.duckdb", alias="DUCKDB_PATH")
    memory_limit: str = Field(default="4GB", alias="DUCKDB_MEMORY_LIMIT")
    threads: int = Field(default=4, alias="DUCKDB_THREADS")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


class QualityThresholds(BaseSettings):
    """Data quality threshold configuration."""

    max_null_percentage: float = Field(default=5.0, alias="MAX_NULL_PERCENTAGE")
    max_anomaly_score: float = Field(default=3.0, alias="MAX_ANOMALY_SCORE")
    min_row_count: int = Field(default=1, alias="MIN_ROW_COUNT")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


class AgentConfig(BaseSettings):
    """Agent behavior configuration."""

    name: str = Field(default="DataEngineerAgent", alias="AGENT_NAME")
    log_level: str = Field(default="INFO", alias="AGENT_LOG_LEVEL")
    max_retries: int = Field(default=3, alias="AGENT_MAX_RETRIES")
    timeout_seconds: int = Field(default=300, alias="AGENT_TIMEOUT_SECONDS")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


class AlertConfig(BaseSettings):
    """Alert and notification configuration."""

    enable_email_alerts: bool = Field(default=False, alias="ENABLE_EMAIL_ALERTS")
    email_smtp_host: Optional[str] = Field(default=None, alias="EMAIL_SMTP_HOST")
    email_smtp_port: Optional[int] = Field(default=None, alias="EMAIL_SMTP_PORT")
    email_from: Optional[str] = Field(default=None, alias="EMAIL_FROM")
    email_to: Optional[str] = Field(default=None, alias="EMAIL_TO")

    enable_slack_alerts: bool = Field(default=False, alias="ENABLE_SLACK_ALERTS")
    slack_webhook_url: Optional[str] = Field(default=None, alias="SLACK_WEBHOOK_URL")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


class DashboardConfig(BaseSettings):
    """Dashboard web server configuration."""

    host: str = Field(default="0.0.0.0", alias="DASHBOARD_HOST")
    port: int = Field(default=8000, alias="DASHBOARD_PORT")
    reload: bool = Field(default=True, alias="DASHBOARD_RELOAD")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


class LoggingConfig(BaseSettings):
    """Logging and audit configuration."""

    audit_log_path: str = Field(default="logs/audit.json", alias="AUDIT_LOG_PATH")
    performance_log_path: str = Field(
        default="logs/performance.json", alias="PERFORMANCE_LOG_PATH"
    )
    error_log_path: str = Field(default="logs/errors.log", alias="ERROR_LOG_PATH")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


class Config:
    """Main configuration aggregator."""

    def __init__(self):
        self.openrouter = OpenRouterConfig()
        self.duckdb = DuckDBConfig()
        self.quality = QualityThresholds()
        self.agent = AgentConfig()
        self.alerts = AlertConfig()
        self.dashboard = DashboardConfig()
        self.logging = LoggingConfig()

        # Ensure directories exist
        self._ensure_directories()

    def _ensure_directories(self):
        """Create necessary directories if they don't exist."""
        Path("data").mkdir(exist_ok=True)
        Path("logs").mkdir(exist_ok=True)
        Path("dags").mkdir(exist_ok=True)


# Global config instance
config = Config()
