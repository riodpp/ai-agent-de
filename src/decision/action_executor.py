"""Action executor for carrying out agent decisions."""

import pandas as pd
from typing import Any, Dict, List, Optional
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import requests

from src.config import config
from src.decision.decision_engine import ActionType, Decision
from src.quality.quality_report import QualityReport


class ActionResult:
    """Result of an action execution."""

    def __init__(
        self,
        success: bool,
        action_type: ActionType,
        message: str,
        details: Optional[Dict[str, Any]] = None,
    ):
        self.success = success
        self.action_type = action_type
        self.message = message
        self.details = details or {}

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "success": self.success,
            "action_type": self.action_type.value,
            "message": self.message,
            "details": self.details,
        }


class ActionExecutor:
    """Execute actions decided by the decision engine."""

    def __init__(self):
        self.config = config

    def execute(
        self,
        decision: Decision,
        df: pd.DataFrame,
        quality_report: QualityReport,
    ) -> ActionResult:
        """
        Execute a decision.

        Args:
            decision: Decision to execute
            df: DataFrame to operate on
            quality_report: Quality report context

        Returns:
            ActionResult with execution status
        """
        if decision.action == ActionType.FIX:
            return self._execute_fix(decision, df, quality_report)
        elif decision.action == ActionType.ALERT:
            return self._execute_alert(decision, quality_report)
        elif decision.action == ActionType.RERUN:
            return self._execute_rerun(decision, quality_report)
        elif decision.action == ActionType.SKIP:
            return self._execute_skip(decision)
        elif decision.action == ActionType.UPDATE_SCHEMA:
            return self._execute_update_schema(decision, quality_report)
        else:
            return ActionResult(
                success=False,
                action_type=decision.action,
                message=f"Unknown action type: {decision.action}",
            )

    def _execute_fix(
        self, decision: Decision, df: pd.DataFrame, quality_report: QualityReport
    ) -> ActionResult:
        """Execute data fixes."""
        try:
            fix_strategy = decision.details.get("fix_strategy", "")
            modified_df = df.copy()

            if fix_strategy == "remove_duplicates":
                original_count = len(modified_df)
                modified_df = modified_df.drop_duplicates()
                removed_count = original_count - len(modified_df)
                result = ActionResult(
                    success=True,
                    action_type=ActionType.FIX,
                    message=f"Removed {removed_count} duplicate rows",
                    details={
                        "rows_removed": removed_count,
                        "original_count": original_count,
                        "final_count": len(modified_df)
                    },
                )
                # Store DataFrame separately (not in details to avoid JSON serialization issues)
                result.modified_df = modified_df
                return result

            elif fix_strategy == "impute_or_filter_nulls":
                # Simple strategy: drop rows with too many nulls, impute numeric columns
                null_threshold = 0.5  # Drop rows with >50% nulls
                original_count = len(modified_df)
                row_null_pct = modified_df.isnull().sum(axis=1) / len(modified_df.columns)
                modified_df = modified_df[row_null_pct <= null_threshold]

                # Impute numeric columns with median
                imputed_columns = []
                for col in modified_df.select_dtypes(include=["number"]).columns:
                    if modified_df[col].isnull().any():
                        median_val = modified_df[col].median()
                        modified_df[col] = modified_df[col].fillna(median_val)
                        imputed_columns.append(col)

                result = ActionResult(
                    success=True,
                    action_type=ActionType.FIX,
                    message="Applied null value fixes (filtering and imputation)",
                    details={
                        "original_count": original_count,
                        "final_count": len(modified_df),
                        "rows_filtered": original_count - len(modified_df),
                        "imputed_columns": imputed_columns
                    },
                )
                # Store DataFrame separately (not in details to avoid JSON serialization issues)
                result.modified_df = modified_df
                return result

            else:
                return ActionResult(
                    success=False,
                    action_type=ActionType.FIX,
                    message=f"Unknown fix strategy: {fix_strategy}",
                )

        except Exception as e:
            return ActionResult(
                success=False,
                action_type=ActionType.FIX,
                message=f"Failed to execute fix: {e}",
            )

    def _execute_alert(
        self, decision: Decision, quality_report: QualityReport
    ) -> ActionResult:
        """Send alerts via configured channels."""
        alert_message = decision.details.get(
            "alert_message", f"Data quality issue in {quality_report.source_name}"
        )
        priority = decision.details.get("priority", "medium")

        alerts_sent = []

        # Send email alert if configured
        if self.config.alerts.enable_email_alerts:
            try:
                self._send_email_alert(alert_message, priority, quality_report)
                alerts_sent.append("email")
            except Exception as e:
                return ActionResult(
                    success=False,
                    action_type=ActionType.ALERT,
                    message=f"Failed to send email alert: {e}",
                )

        # Send Slack alert if configured
        if self.config.alerts.enable_slack_alerts:
            try:
                self._send_slack_alert(alert_message, priority, quality_report)
                alerts_sent.append("slack")
            except Exception as e:
                return ActionResult(
                    success=False,
                    action_type=ActionType.ALERT,
                    message=f"Failed to send Slack alert: {e}",
                )

        if alerts_sent:
            return ActionResult(
                success=True,
                action_type=ActionType.ALERT,
                message=f"Alerts sent via: {', '.join(alerts_sent)}",
                details={"channels": alerts_sent, "priority": priority},
            )
        else:
            # No alerts configured, just log
            return ActionResult(
                success=True,
                action_type=ActionType.ALERT,
                message="Alert logged (no notification channels configured)",
                details={"alert_message": alert_message, "priority": priority},
            )

    def _execute_rerun(
        self, decision: Decision, quality_report: QualityReport
    ) -> ActionResult:
        """Mark for re-run (actual re-run would be handled by orchestrator)."""
        return ActionResult(
            success=True,
            action_type=ActionType.RERUN,
            message=f"Marked {quality_report.source_name} for re-run",
            details={"source_name": quality_report.source_name},
        )

    def _execute_skip(self, decision: Decision) -> ActionResult:
        """Skip action - no operation needed."""
        return ActionResult(
            success=True,
            action_type=ActionType.SKIP,
            message="Skipped - no action needed",
        )

    def _execute_update_schema(
        self, decision: Decision, quality_report: QualityReport
    ) -> ActionResult:
        """Update schema registry (actual update handled by schema registry)."""
        return ActionResult(
            success=True,
            action_type=ActionType.UPDATE_SCHEMA,
            message="Schema update approved",
            details=decision.details,
        )

    def _send_email_alert(
        self, message: str, priority: str, quality_report: QualityReport
    ):
        """Send email alert."""
        msg = MIMEMultipart()
        msg["From"] = self.config.alerts.email_from
        msg["To"] = self.config.alerts.email_to
        msg["Subject"] = f"[{priority.upper()}] Data Quality Alert: {quality_report.source_name}"

        body = f"""
Data Quality Alert

Source: {quality_report.source_name}
Priority: {priority}
Timestamp: {quality_report.timestamp}

Message:
{message}

Summary:
{quality_report.get_summary()}

Suggested Actions:
{chr(10).join('- ' + action for action in quality_report.get_suggested_actions())}
"""
        msg.attach(MIMEText(body, "plain"))

        with smtplib.SMTP(
            self.config.alerts.email_smtp_host, self.config.alerts.email_smtp_port
        ) as server:
            server.starttls()
            server.send_message(msg)

    def _send_slack_alert(
        self, message: str, priority: str, quality_report: QualityReport
    ):
        """Send Slack alert."""
        color_map = {"low": "#36a64f", "medium": "#ff9900", "high": "#ff0000", "critical": "#8b0000"}

        payload = {
            "attachments": [
                {
                    "color": color_map.get(priority, "#808080"),
                    "title": f"Data Quality Alert: {quality_report.source_name}",
                    "text": message,
                    "fields": [
                        {"title": "Priority", "value": priority.upper(), "short": True},
                        {"title": "Row Count", "value": str(quality_report.row_count), "short": True},
                        {"title": "Summary", "value": quality_report.get_summary(), "short": False},
                    ],
                    "footer": "Agentic Data Engineer",
                    "ts": quality_report.timestamp,
                }
            ]
        }

        response = requests.post(
            self.config.alerts.slack_webhook_url,
            json=payload,
            timeout=10,
        )
        response.raise_for_status()
