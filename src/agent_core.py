"""Main agent orchestrator using LangGraph for state management."""

import time
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, TypedDict

import pandas as pd
from langgraph.graph import StateGraph, END

from src.audit.audit_logger import AuditLogger
from src.config import config
from src.decision.action_executor import ActionExecutor
from src.decision.decision_engine import ActionType, DecisionEngine
from src.ingestion.connectors import BaseConnector, ConnectorFactory
from src.ingestion.schema_registry import SchemaRegistry
from src.quality.anomaly_detector import AnomalyDetector
from src.quality.quality_report import QualityReport
from src.quality.validators import DataQualityValidator


class AgentState(TypedDict):
    """State for the agent workflow."""

    run_id: str
    source_name: str
    connector: Optional[BaseConnector]
    df: Optional[pd.DataFrame]
    schema: Optional[Dict[str, str]]
    quality_report: Optional[QualityReport]
    decisions: List[Any]
    action_results: List[Any]
    error: Optional[str]
    should_rerun: bool
    start_time: float


class DataEngineerAgent:
    """Main agentic data engineer orchestrator."""

    def __init__(self):
        self.schema_registry = SchemaRegistry()
        self.validator = DataQualityValidator()
        self.anomaly_detector = AnomalyDetector()
        self.decision_engine = DecisionEngine()
        self.action_executor = ActionExecutor()
        self.audit_logger = AuditLogger()

        # Build the workflow graph
        self.workflow = self._build_workflow()

    def _build_workflow(self) -> StateGraph:
        """Build the agent workflow using LangGraph."""
        workflow = StateGraph(AgentState)

        # Define nodes
        workflow.add_node("ingest", self._ingest_data)
        workflow.add_node("validate", self._validate_quality)
        workflow.add_node("decide", self._make_decisions)
        workflow.add_node("act", self._execute_actions)
        workflow.add_node("log", self._log_results)

        # Define edges
        workflow.set_entry_point("ingest")
        workflow.add_edge("ingest", "validate")
        workflow.add_edge("validate", "decide")
        workflow.add_edge("decide", "act")
        workflow.add_edge("act", "log")
        workflow.add_edge("log", END)

        return workflow.compile()

    def run(
        self,
        source_name: str,
        connector_type: str,
        source_config: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Run the agent on a data source.

        Args:
            source_name: Name of the data source
            connector_type: Type of connector ('csv', 'api', 'database')
            source_config: Configuration for the connector

        Returns:
            Dict with run results
        """
        run_id = str(uuid.uuid4())
        start_time = time.time()

        # Initialize state
        initial_state: AgentState = {
            "run_id": run_id,
            "source_name": source_name,
            "connector": ConnectorFactory.create(source_name, connector_type, source_config),
            "df": None,
            "schema": None,
            "quality_report": None,
            "decisions": [],
            "action_results": [],
            "error": None,
            "should_rerun": False,
            "start_time": start_time,
        }

        try:
            # Execute workflow
            final_state = self.workflow.invoke(initial_state)

            duration = time.time() - start_time

            return {
                "run_id": run_id,
                "success": final_state["error"] is None,
                "duration_seconds": duration,
                "quality_report": final_state["quality_report"].to_dict() if final_state["quality_report"] else None,
                "decisions": [d.to_dict() for d in final_state["decisions"]],
                "action_results": [r.to_dict() for r in final_state["action_results"]],
                "error": final_state["error"],
            }

        except Exception as e:
            duration = time.time() - start_time
            self.audit_logger.log_error(run_id, source_name, e)

            return {
                "run_id": run_id,
                "success": False,
                "duration_seconds": duration,
                "error": str(e),
            }

    def _ingest_data(self, state: AgentState) -> AgentState:
        """Ingest data from source."""
        try:
            connector = state["connector"]
            df = connector.read()
            schema = connector.get_schema()

            # Check for schema drift
            drift_info = self.schema_registry.detect_drift(state["source_name"], schema)

            state["df"] = df
            state["schema"] = schema

            # Store drift info for later use in validation
            state["schema_drift"] = drift_info

            return state

        except Exception as e:
            state["error"] = f"Ingestion failed: {e}"
            return state

    def _validate_quality(self, state: AgentState) -> AgentState:
        """Validate data quality."""
        if state["error"]:
            return state

        try:
            df = state["df"]
            source_name = state["source_name"]

            # Create quality report
            quality_report = QualityReport(source_name, len(df))

            # Run validators
            validation_issues = self.validator.validate(df, source_name)
            quality_report.add_issues(validation_issues)

            # Run anomaly detection
            anomaly_issues = self.anomaly_detector.detect_anomalies(df, source_name)
            quality_report.add_issues(anomaly_issues)

            # Add schema drift info
            if "schema_drift" in state:
                quality_report.add_schema_drift(state["schema_drift"])

            state["quality_report"] = quality_report

            return state

        except Exception as e:
            state["error"] = f"Validation failed: {e}"
            return state

    def _make_decisions(self, state: AgentState) -> AgentState:
        """Make decisions based on quality report."""
        if state["error"]:
            return state

        try:
            quality_report = state["quality_report"]

            # Use decision engine to make decisions
            decisions = self.decision_engine.decide(quality_report)

            state["decisions"] = decisions

            # Log decisions
            for decision in decisions:
                self.audit_logger.log_decision(
                    state["run_id"],
                    state["source_name"],
                    decision,
                )

            return state

        except Exception as e:
            state["error"] = f"Decision making failed: {e}"
            return state

    def _execute_actions(self, state: AgentState) -> AgentState:
        """Execute decided actions."""
        if state["error"]:
            return state

        try:
            df = state["df"]
            quality_report = state["quality_report"]
            decisions = state["decisions"]

            action_results = []

            for decision in decisions:
                result = self.action_executor.execute(decision, df, quality_report)
                action_results.append(result)

                # If action modified the DataFrame, update state
                if result.success and hasattr(result, 'modified_df'):
                    df = result.modified_df

                # Check if we should rerun
                if decision.action == ActionType.RERUN:
                    state["should_rerun"] = True

                # Update schema if needed
                if decision.action == ActionType.UPDATE_SCHEMA and result.success:
                    self.schema_registry.register_schema(
                        state["source_name"],
                        state["schema"],
                    )

                # Log action result
                self.audit_logger.log_action_result(
                    state["run_id"],
                    state["source_name"],
                    result,
                )

            state["df"] = df
            state["action_results"] = action_results

            return state

        except Exception as e:
            state["error"] = f"Action execution failed: {e}"
            return state

    def _log_results(self, state: AgentState) -> AgentState:
        """Log final results."""
        try:
            duration = time.time() - state["start_time"]

            if not state["error"]:
                self.audit_logger.log_pipeline_run(
                    state["run_id"],
                    state["source_name"],
                    state["quality_report"],
                    state["decisions"],
                    state["action_results"],
                    duration,
                )

                # Log performance metrics
                self.audit_logger.log_performance(
                    state["run_id"],
                    state["source_name"],
                    {
                        "duration_seconds": duration,
                        "row_count": len(state["df"]) if state["df"] is not None else 0,
                        "issues_found": len(state["quality_report"].issues) if state["quality_report"] else 0,
                        "decisions_made": len(state["decisions"]),
                        "actions_executed": len(state["action_results"]),
                    },
                )

            return state

        except Exception as e:
            state["error"] = f"Logging failed: {e}"
            return state

    def get_recent_runs(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get recent pipeline runs."""
        return self.audit_logger.get_recent_runs(limit)

    def get_run_details(self, run_id: str) -> Optional[Dict[str, Any]]:
        """Get details of a specific run."""
        return self.audit_logger.get_run_by_id(run_id)
