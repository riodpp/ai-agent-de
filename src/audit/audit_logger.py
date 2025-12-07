"""Comprehensive audit logging for agent decisions and actions."""

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
import numpy as np

import structlog

from src.config import config
from src.decision.decision_engine import Decision
from src.decision.action_executor import ActionResult
from src.quality.quality_report import QualityReport


class NumpyEncoder(json.JSONEncoder):
    """Custom JSON encoder for numpy types."""
    def default(self, obj):
        if isinstance(obj, (np.integer, np.int64)):
            return int(obj)
        elif isinstance(obj, (np.floating, np.float64)):
            return float(obj)
        elif isinstance(obj, np.ndarray):
            return obj.tolist()
        return super().default(obj)


class AuditLogger:
    """Log agent decisions, actions, and reasoning for auditability."""

    def __init__(self):
        self.config = config.logging

        # Ensure log directories exist
        Path(self.config.audit_log_path).parent.mkdir(parents=True, exist_ok=True)
        Path(self.config.performance_log_path).parent.mkdir(parents=True, exist_ok=True)
        Path(self.config.error_log_path).parent.mkdir(parents=True, exist_ok=True)

        # Configure structured logging
        structlog.configure(
            processors=[
                structlog.processors.TimeStamper(fmt="iso"),
                structlog.processors.JSONRenderer(),
            ],
            logger_factory=structlog.PrintLoggerFactory(),
        )

        self.logger = structlog.get_logger()

    def log_pipeline_run(
        self,
        run_id: str,
        source_name: str,
        quality_report: QualityReport,
        decisions: List[Decision],
        action_results: List[ActionResult],
        duration_seconds: float,
    ):
        """
        Log a complete pipeline run with all decisions and actions.

        Args:
            run_id: Unique identifier for this run
            source_name: Data source name
            quality_report: Quality report generated
            decisions: List of decisions made
            action_results: List of action execution results
            duration_seconds: Total execution time
        """
        audit_entry = {
            "run_id": run_id,
            "timestamp": datetime.now().isoformat(),
            "source_name": source_name,
            "duration_seconds": duration_seconds,
            "quality_report": quality_report.to_dict(),
            "decisions": [d.to_dict() for d in decisions],
            "action_results": [r.to_dict() for r in action_results],
            "summary": {
                "total_issues": len(quality_report.issues),
                "critical_issues": len(quality_report.get_critical_issues()),
                "decisions_made": len(decisions),
                "actions_executed": len(action_results),
                "successful_actions": sum(1 for r in action_results if r.success),
            },
        }

        # Write to audit log file (append mode)
        self._append_to_json_log(self.config.audit_log_path, audit_entry)

        # Also log to structured logger
        self.logger.info(
            "pipeline_run_completed",
            run_id=run_id,
            source_name=source_name,
            duration=duration_seconds,
            issues=len(quality_report.issues),
            decisions=len(decisions),
        )

    def log_decision(
        self,
        run_id: str,
        source_name: str,
        decision: Decision,
        context: Optional[Dict[str, Any]] = None,
    ):
        """Log a single decision with its reasoning."""
        decision_entry = {
            "run_id": run_id,
            "timestamp": datetime.now().isoformat(),
            "source_name": source_name,
            "decision": decision.to_dict(),
            "context": context or {},
        }

        self._append_to_json_log(self.config.audit_log_path, decision_entry)

        self.logger.info(
            "decision_made",
            run_id=run_id,
            action=decision.action.value,
            confidence=decision.confidence,
            reasoning=decision.reasoning[:100],  # Truncate for readability
        )

    def log_action_result(
        self,
        run_id: str,
        source_name: str,
        action_result: ActionResult,
    ):
        """Log the result of an action execution."""
        result_entry = {
            "run_id": run_id,
            "timestamp": datetime.now().isoformat(),
            "source_name": source_name,
            "action_result": action_result.to_dict(),
        }

        self._append_to_json_log(self.config.audit_log_path, result_entry)

        log_method = self.logger.info if action_result.success else self.logger.error
        log_method(
            "action_executed",
            run_id=run_id,
            action=action_result.action_type.value,
            success=action_result.success,
            message=action_result.message,
        )

    def log_performance(
        self,
        run_id: str,
        source_name: str,
        metrics: Dict[str, Any],
    ):
        """Log performance metrics."""
        perf_entry = {
            "run_id": run_id,
            "timestamp": datetime.now().isoformat(),
            "source_name": source_name,
            "metrics": metrics,
        }

        self._append_to_json_log(self.config.performance_log_path, perf_entry)

    def log_error(
        self,
        run_id: str,
        source_name: str,
        error: Exception,
        context: Optional[Dict[str, Any]] = None,
    ):
        """Log errors with context."""
        error_entry = {
            "run_id": run_id,
            "timestamp": datetime.now().isoformat(),
            "source_name": source_name,
            "error_type": type(error).__name__,
            "error_message": str(error),
            "context": context or {},
        }

        self._append_to_json_log(self.config.error_log_path, error_entry)

        self.logger.error(
            "error_occurred",
            run_id=run_id,
            source_name=source_name,
            error_type=type(error).__name__,
            error_message=str(error),
        )

    def _append_to_json_log(self, log_path: str, entry: Dict[str, Any]):
        """Append entry to JSON log file (newline-delimited JSON)."""
        with open(log_path, "a") as f:
            f.write(json.dumps(entry, cls=NumpyEncoder) + "\n")

    def get_recent_runs(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get recent pipeline runs from audit log."""
        if not Path(self.config.audit_log_path).exists():
            return []

        runs = []
        with open(self.config.audit_log_path, "r") as f:
            for line in f:
                try:
                    entry = json.loads(line)
                    if "quality_report" in entry:  # Full pipeline run entry
                        runs.append(entry)
                except json.JSONDecodeError:
                    continue

        # Return most recent runs
        return sorted(runs, key=lambda x: x["timestamp"], reverse=True)[:limit]

    def get_run_by_id(self, run_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific run by ID."""
        if not Path(self.config.audit_log_path).exists():
            return None

        with open(self.config.audit_log_path, "r") as f:
            for line in f:
                try:
                    entry = json.loads(line)
                    if entry.get("run_id") == run_id and "quality_report" in entry:
                        return entry
                except json.JSONDecodeError:
                    continue

        return None
