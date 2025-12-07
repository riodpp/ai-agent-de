"""Schema registry for tracking and detecting schema drift."""

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd


class SchemaRegistry:
    """Track and version data schemas to detect drift."""

    def __init__(self, registry_path: str = "data/schema_registry.json"):
        self.registry_path = Path(registry_path)
        self.registry_path.parent.mkdir(parents=True, exist_ok=True)
        self.schemas = self._load_registry()

    def _load_registry(self) -> Dict:
        """Load existing schema registry."""
        if self.registry_path.exists():
            with open(self.registry_path, "r") as f:
                return json.load(f)
        return {}

    def _save_registry(self):
        """Save schema registry to disk."""
        with open(self.registry_path, "w") as f:
            json.dump(self.schemas, f, indent=2)

    def register_schema(self, source_name: str, schema: Dict[str, str], version: Optional[str] = None):
        """
        Register a new schema version.

        Args:
            source_name: Name of the data source
            schema: Schema dict mapping column names to types
            version: Optional version string (defaults to timestamp)
        """
        if version is None:
            version = datetime.now().isoformat()

        if source_name not in self.schemas:
            self.schemas[source_name] = {
                "current_version": version,
                "versions": {},
            }

        self.schemas[source_name]["versions"][version] = {
            "schema": schema,
            "registered_at": datetime.now().isoformat(),
        }
        self.schemas[source_name]["current_version"] = version
        self._save_registry()

    def get_current_schema(self, source_name: str) -> Optional[Dict[str, str]]:
        """Get the current schema for a source."""
        if source_name not in self.schemas:
            return None

        current_version = self.schemas[source_name]["current_version"]
        return self.schemas[source_name]["versions"][current_version]["schema"]

    def detect_drift(self, source_name: str, new_schema: Dict[str, str]) -> Dict[str, List[str]]:
        """
        Detect schema drift by comparing with current schema.

        Args:
            source_name: Name of the data source
            new_schema: New schema to compare

        Returns:
            Dict with drift information:
            - added_columns: Columns in new schema but not in current
            - removed_columns: Columns in current schema but not in new
            - type_changes: Columns with different types
        """
        current_schema = self.get_current_schema(source_name)

        if current_schema is None:
            # First time seeing this source, register it
            self.register_schema(source_name, new_schema)
            return {
                "added_columns": list(new_schema.keys()),
                "removed_columns": [],
                "type_changes": [],
            }

        added = [col for col in new_schema if col not in current_schema]
        removed = [col for col in current_schema if col not in new_schema]
        type_changes = [
            col
            for col in new_schema
            if col in current_schema and new_schema[col] != current_schema[col]
        ]

        return {
            "added_columns": added,
            "removed_columns": removed,
            "type_changes": type_changes,
        }

    def infer_schema_from_dataframe(self, df: pd.DataFrame) -> Dict[str, str]:
        """Infer schema from a pandas DataFrame."""
        return {col: str(dtype) for col, dtype in df.dtypes.items()}

    def has_drift(self, drift_info: Dict[str, List[str]]) -> bool:
        """Check if there is any schema drift."""
        return any(
            drift_info["added_columns"]
            or drift_info["removed_columns"]
            or drift_info["type_changes"]
        )
