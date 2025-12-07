"""Data source connectors for CSV, API, and database sources."""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, List, Optional

import duckdb
import pandas as pd
import requests
from sqlalchemy import create_engine, text
from tenacity import retry, stop_after_attempt, wait_exponential

from src.config import config


class BaseConnector(ABC):
    """Abstract base class for data connectors."""

    def __init__(self, name: str, source_config: Dict[str, Any]):
        self.name = name
        self.source_config = source_config

    @abstractmethod
    def read(self) -> pd.DataFrame:
        """Read data from the source and return as DataFrame."""
        pass

    @abstractmethod
    def get_schema(self) -> Dict[str, str]:
        """Get the schema of the data source."""
        pass


class CSVConnector(BaseConnector):
    """Connector for CSV files (local or remote)."""

    def __init__(self, name: str, source_config: Dict[str, Any]):
        """
        Initialize CSV connector.

        Args:
            name: Connector name
            source_config: Must contain 'path' key with file path or URL
        """
        super().__init__(name, source_config)
        self.path = source_config["path"]
        self.delimiter = source_config.get("delimiter", ",")
        self.encoding = source_config.get("encoding", "utf-8")

    def read(self) -> pd.DataFrame:
        """Read CSV file into DataFrame."""
        try:
            if self.path.startswith(("http://", "https://")):
                df = pd.read_csv(
                    self.path,
                    delimiter=self.delimiter,
                    encoding=self.encoding,
                )
            else:
                df = pd.read_csv(
                    Path(self.path),
                    delimiter=self.delimiter,
                    encoding=self.encoding,
                )
            return df
        except Exception as e:
            raise RuntimeError(f"Failed to read CSV from {self.path}: {e}")

    def get_schema(self) -> Dict[str, str]:
        """Infer schema from CSV file."""
        df = self.read()
        return {col: str(dtype) for col, dtype in df.dtypes.items()}


class APIConnector(BaseConnector):
    """Connector for REST API endpoints."""

    def __init__(self, name: str, source_config: Dict[str, Any]):
        """
        Initialize API connector.

        Args:
            name: Connector name
            source_config: Must contain 'url' key, optional 'headers', 'params', 'auth'
        """
        super().__init__(name, source_config)
        self.url = source_config["url"]
        self.headers = source_config.get("headers", {})
        self.params = source_config.get("params", {})
        self.auth = source_config.get("auth")
        self.data_path = source_config.get("data_path")  # JSON path to data array
        self.pagination = source_config.get("pagination", {})

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
    )
    def _fetch_page(self, url: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """Fetch a single page with retry logic."""
        response = requests.get(
            url,
            headers=self.headers,
            params=params,
            auth=self.auth,
            timeout=30,
        )
        response.raise_for_status()
        return response.json()

    def read(self) -> pd.DataFrame:
        """Read data from API endpoint."""
        try:
            all_data = []
            params = self.params.copy()

            # Handle pagination if configured
            if self.pagination:
                page_param = self.pagination.get("page_param", "page")
                page_size_param = self.pagination.get("page_size_param", "limit")
                max_pages = self.pagination.get("max_pages", 10)

                params[page_size_param] = self.pagination.get("page_size", 100)

                for page in range(1, max_pages + 1):
                    params[page_param] = page
                    data = self._fetch_page(self.url, params)

                    # Extract data from nested JSON if path specified
                    if self.data_path:
                        for key in self.data_path.split("."):
                            data = data[key]

                    if not data:
                        break

                    all_data.extend(data if isinstance(data, list) else [data])
            else:
                data = self._fetch_page(self.url, params)

                # Extract data from nested JSON if path specified
                if self.data_path:
                    for key in self.data_path.split("."):
                        data = data[key]

                all_data = data if isinstance(data, list) else [data]

            return pd.DataFrame(all_data)

        except Exception as e:
            raise RuntimeError(f"Failed to read from API {self.url}: {e}")

    def get_schema(self) -> Dict[str, str]:
        """Infer schema from API response."""
        df = self.read()
        return {col: str(dtype) for col, dtype in df.dtypes.items()}


class DatabaseConnector(BaseConnector):
    """Connector for SQL databases."""

    def __init__(self, name: str, source_config: Dict[str, Any]):
        """
        Initialize database connector.

        Args:
            name: Connector name
            source_config: Must contain 'connection_string' and 'query' or 'table'
        """
        super().__init__(name, source_config)
        self.connection_string = source_config["connection_string"]
        self.query = source_config.get("query")
        self.table = source_config.get("table")

        if not self.query and not self.table:
            raise ValueError("Either 'query' or 'table' must be specified")

        self.engine = create_engine(self.connection_string)

    def read(self) -> pd.DataFrame:
        """Read data from database."""
        try:
            if self.query:
                df = pd.read_sql(text(self.query), self.engine)
            else:
                df = pd.read_sql_table(self.table, self.engine)
            return df
        except Exception as e:
            raise RuntimeError(
                f"Failed to read from database {self.connection_string}: {e}"
            )

    def get_schema(self) -> Dict[str, str]:
        """Get schema from database."""
        df = self.read()
        return {col: str(dtype) for col, dtype in df.dtypes.items()}


class ConnectorFactory:
    """Factory for creating appropriate connectors."""

    _connector_types = {
        "csv": CSVConnector,
        "api": APIConnector,
        "database": DatabaseConnector,
    }

    @classmethod
    def create(cls, name: str, connector_type: str, source_config: Dict[str, Any]) -> BaseConnector:
        """
        Create a connector instance.

        Args:
            name: Connector name
            connector_type: Type of connector ('csv', 'api', 'database')
            source_config: Configuration dict for the connector

        Returns:
            Connector instance
        """
        connector_class = cls._connector_types.get(connector_type.lower())
        if not connector_class:
            raise ValueError(
                f"Unknown connector type: {connector_type}. "
                f"Available types: {list(cls._connector_types.keys())}"
            )
        return connector_class(name, source_config)
