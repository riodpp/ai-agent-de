"""Quality report generation and aggregation."""

from datetime import datetime
from typing import Dict, List, Any

from src.quality.validators import QualityIssue


class QualityReport:
    """Aggregate and format quality check results."""

    def __init__(self, source_name: str, row_count: int):
        self.source_name = source_name
        self.row_count = row_count
        self.timestamp = datetime.now().isoformat()
        self.issues: List[QualityIssue] = []
        self.schema_drift: Dict[str, List[str]] = {}

    def add_issues(self, issues: List[QualityIssue]):
        """Add quality issues to the report."""
        self.issues.extend(issues)

    def add_schema_drift(self, drift_info: Dict[str, List[str]]):
        """Add schema drift information."""
        self.schema_drift = drift_info

    def get_critical_issues(self) -> List[QualityIssue]:
        """Get only critical severity issues."""
        return [issue for issue in self.issues if issue.severity == "critical"]

    def get_warnings(self) -> List[QualityIssue]:
        """Get warning severity issues."""
        return [issue for issue in self.issues if issue.severity == "warning"]

    def get_info_issues(self) -> List[QualityIssue]:
        """Get info severity issues."""
        return [issue for issue in self.issues if issue.severity == "info"]

    def has_critical_issues(self) -> bool:
        """Check if there are any critical issues."""
        return len(self.get_critical_issues()) > 0

    def has_schema_drift(self) -> bool:
        """Check if there is schema drift."""
        return any(
            self.schema_drift.get("added_columns", [])
            or self.schema_drift.get("removed_columns", [])
            or self.schema_drift.get("type_changes", [])
        )

    def get_summary(self) -> str:
        """Get a human-readable summary of the report."""
        critical_count = len(self.get_critical_issues())
        warning_count = len(self.get_warnings())
        info_count = len(self.get_info_issues())

        summary_parts = [
            f"Quality Report for '{self.source_name}'",
            f"Row count: {self.row_count:,}",
            f"Issues: {critical_count} critical, {warning_count} warnings, {info_count} info",
        ]

        if self.has_schema_drift():
            drift_parts = []
            if self.schema_drift.get("added_columns"):
                drift_parts.append(
                    f"{len(self.schema_drift['added_columns'])} columns added"
                )
            if self.schema_drift.get("removed_columns"):
                drift_parts.append(
                    f"{len(self.schema_drift['removed_columns'])} columns removed"
                )
            if self.schema_drift.get("type_changes"):
                drift_parts.append(
                    f"{len(self.schema_drift['type_changes'])} type changes"
                )
            summary_parts.append(f"Schema drift: {', '.join(drift_parts)}")

        return "\n".join(summary_parts)

    def to_dict(self) -> Dict[str, Any]:
        """Convert report to dictionary for serialization."""
        return {
            "source_name": self.source_name,
            "row_count": self.row_count,
            "timestamp": self.timestamp,
            "issues": [issue.to_dict() for issue in self.issues],
            "schema_drift": self.schema_drift,
            "summary": {
                "critical_count": len(self.get_critical_issues()),
                "warning_count": len(self.get_warnings()),
                "info_count": len(self.get_info_issues()),
                "has_schema_drift": self.has_schema_drift(),
            },
        }

    def get_suggested_actions(self) -> List[str]:
        """Get suggested remediation actions based on issues."""
        actions = []

        for issue in self.get_critical_issues():
            if issue.check_name == "empty_dataset":
                actions.append("Re-run data ingestion - dataset is empty")
            elif issue.check_name == "excessive_nulls":
                actions.append(
                    f"Fix null values in {', '.join(issue.affected_columns)} - consider imputation or filtering"
                )
            elif issue.check_name == "duplicate_rows":
                actions.append("Remove duplicate rows before loading to warehouse")

        for issue in self.get_warnings():
            if issue.check_name == "low_row_count":
                actions.append("Alert: Row count below expected threshold")
            elif issue.check_name == "mixed_types":
                actions.append(
                    f"Clean data types in {', '.join(issue.affected_columns)}"
                )

        if self.has_schema_drift():
            if self.schema_drift.get("removed_columns"):
                actions.append(
                    f"Alert: Columns removed from schema - {', '.join(self.schema_drift['removed_columns'])}"
                )
            if self.schema_drift.get("added_columns"):
                actions.append(
                    f"Update schema to include new columns - {', '.join(self.schema_drift['added_columns'])}"
                )
            if self.schema_drift.get("type_changes"):
                actions.append(
                    f"Alert: Column type changes detected - {', '.join(self.schema_drift['type_changes'])}"
                )

        return actions
