"""LLM-powered decision engine for determining actions based on quality reports."""

import json
from enum import Enum
from typing import Any, Dict, List, Optional

from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

from src.config import config
from src.quality.quality_report import QualityReport


class ActionType(Enum):
    """Types of actions the agent can take."""

    FIX = "fix"  # Auto-correct data issues
    ALERT = "alert"  # Notify humans
    RERUN = "rerun"  # Retry data ingestion
    SKIP = "skip"  # Ignore minor issues
    UPDATE_SCHEMA = "update_schema"  # Update schema registry


class Decision:
    """Represents a decision made by the agent."""

    def __init__(
        self,
        action: ActionType,
        reasoning: str,
        confidence: float,
        details: Optional[Dict[str, Any]] = None,
    ):
        self.action = action
        self.reasoning = reasoning
        self.confidence = confidence  # 0.0 to 1.0
        self.details = details or {}

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "action": self.action.value,
            "reasoning": self.reasoning,
            "confidence": self.confidence,
            "details": self.details,
        }


class DecisionEngine:
    """LLM-powered decision maker for data quality issues."""

    def __init__(self):
        # Initialize OpenRouter-compatible LLM client
        self.llm = ChatOpenAI(
            model=config.openrouter.model,
            api_key=config.openrouter.api_key,
            base_url=config.openrouter.base_url,
            temperature=config.openrouter.temperature,
            max_tokens=config.openrouter.max_tokens,
        )

        self.decision_prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    """You are an expert data engineer agent responsible for monitoring data quality and making decisions.

Your role is to analyze data quality reports and decide what action to take:
- FIX: Auto-correct the issue (e.g., remove duplicates, impute nulls)
- ALERT: Notify humans for critical issues that need manual intervention
- RERUN: Retry data ingestion if the issue seems transient
- SKIP: Ignore minor issues that are below threshold
- UPDATE_SCHEMA: Update the schema registry to accept new schema

When making decisions, consider:
1. Severity of the issue (critical, warning, info)
2. Impact on downstream processes
3. Whether the issue can be safely auto-fixed
4. Historical patterns (if available)

Provide your decision in JSON format with:
{{
    "action": "fix|alert|rerun|skip|update_schema",
    "reasoning": "Detailed explanation of why you chose this action",
    "confidence": 0.0-1.0,
    "details": {{
        "fix_strategy": "if action is fix, describe how to fix",
        "alert_message": "if action is alert, provide message for humans",
        "priority": "low|medium|high|critical"
    }}
}}""",
                ),
                ("human", "{quality_report}"),
            ]
        )

    def decide(self, quality_report: QualityReport) -> List[Decision]:
        """
        Analyze quality report and make decisions.

        Args:
            quality_report: Quality report to analyze

        Returns:
            List of decisions (one per major issue or issue category)
        """
        decisions = []

        # Handle critical issues first
        if quality_report.has_critical_issues():
            for issue in quality_report.get_critical_issues():
                decision = self._decide_for_issue(issue, quality_report)
                decisions.append(decision)

        # Handle schema drift
        if quality_report.has_schema_drift():
            decision = self._decide_for_schema_drift(quality_report)
            decisions.append(decision)

        # Handle warnings (group by check_name to avoid too many LLM calls)
        warnings_by_type = {}
        for warning in quality_report.get_warnings():
            check_name = warning.check_name
            if check_name not in warnings_by_type:
                warnings_by_type[check_name] = []
            warnings_by_type[check_name].append(warning)

        for check_name, warnings in warnings_by_type.items():
            # Make one decision per warning type
            decision = self._decide_for_warnings(warnings, quality_report)
            decisions.append(decision)

        # If no issues, skip
        if not decisions:
            decisions.append(
                Decision(
                    action=ActionType.SKIP,
                    reasoning="No data quality issues detected",
                    confidence=1.0,
                )
            )

        return decisions

    def _decide_for_issue(
        self, issue: Dict[str, Any], quality_report: QualityReport
    ) -> Decision:
        """Make decision for a single critical issue."""
        report_context = f"""
Quality Report Summary:
{quality_report.get_summary()}

Critical Issue:
- Check: {issue.check_name}
- Description: {issue.description}
- Affected columns: {', '.join(issue.affected_columns) if issue.affected_columns else 'N/A'}
- Affected rows: {issue.affected_rows or 'N/A'}
- Details: {json.dumps(issue.details, indent=2)}

Suggested actions from rule-based system:
{chr(10).join('- ' + action for action in quality_report.get_suggested_actions())}
"""

        try:
            chain = self.decision_prompt | self.llm
            response = chain.invoke({"quality_report": report_context})

            # Parse LLM response
            response_text = response.content.strip()

            # Extract JSON from response (handle markdown code blocks)
            if "```json" in response_text:
                response_text = response_text.split("```json")[1].split("```")[0].strip()
            elif "```" in response_text:
                response_text = response_text.split("```")[1].split("```")[0].strip()

            decision_data = json.loads(response_text)

            return Decision(
                action=ActionType(decision_data["action"]),
                reasoning=decision_data["reasoning"],
                confidence=decision_data["confidence"],
                details=decision_data.get("details", {}),
            )

        except Exception as e:
            # Fallback to rule-based decision
            return self._fallback_decision(issue)

    def _decide_for_schema_drift(self, quality_report: QualityReport) -> Decision:
        """Make decision for schema drift."""
        drift = quality_report.schema_drift

        # If only new columns added, update schema
        if drift.get("added_columns") and not drift.get("removed_columns") and not drift.get("type_changes"):
            return Decision(
                action=ActionType.UPDATE_SCHEMA,
                reasoning=f"New columns detected: {', '.join(drift['added_columns'])}. Safe to update schema.",
                confidence=0.9,
                details={"added_columns": drift["added_columns"]},
            )

        # If columns removed or types changed, alert
        return Decision(
            action=ActionType.ALERT,
            reasoning=f"Schema drift detected: {drift}. Manual review required.",
            confidence=0.95,
            details={
                "schema_drift": drift,
                "priority": "high",
                "alert_message": f"Schema drift in {quality_report.source_name}: {drift}",
            },
        )

    def _decide_for_warnings(
        self, warnings: List[Any], quality_report: QualityReport
    ) -> Decision:
        """Make decision for a group of warnings."""
        # Simple rule-based decisions for warnings
        check_name = warnings[0].check_name

        if check_name == "excessive_nulls":
            # If nulls are < 20%, try to fix; otherwise alert
            max_null_pct = max(w.details.get("null_percentage", 0) for w in warnings)
            if max_null_pct < 20:
                return Decision(
                    action=ActionType.FIX,
                    reasoning=f"Null percentage ({max_null_pct:.1f}%) is manageable. Will impute or filter.",
                    confidence=0.7,
                    details={"fix_strategy": "impute_or_filter_nulls"},
                )
            else:
                return Decision(
                    action=ActionType.ALERT,
                    reasoning=f"High null percentage ({max_null_pct:.1f}%) requires manual review.",
                    confidence=0.9,
                    details={
                        "priority": "medium",
                        "alert_message": f"High null percentage in {quality_report.source_name}",
                    },
                )

        elif check_name == "duplicate_rows":
            return Decision(
                action=ActionType.FIX,
                reasoning="Duplicate rows detected. Will remove duplicates before loading.",
                confidence=0.85,
                details={"fix_strategy": "remove_duplicates"},
            )

        elif check_name == "low_row_count":
            return Decision(
                action=ActionType.ALERT,
                reasoning="Row count below threshold. May indicate upstream issue.",
                confidence=0.8,
                details={
                    "priority": "medium",
                    "alert_message": f"Low row count in {quality_report.source_name}",
                },
            )

        else:
            return Decision(
                action=ActionType.SKIP,
                reasoning=f"Minor {check_name} issues. Below action threshold.",
                confidence=0.6,
            )

    def _fallback_decision(self, issue: Any) -> Decision:
        """Fallback rule-based decision when LLM fails."""
        if issue.severity == "critical":
            if issue.check_name == "empty_dataset":
                return Decision(
                    action=ActionType.RERUN,
                    reasoning="Dataset is empty. Likely transient ingestion error.",
                    confidence=0.8,
                )
            else:
                return Decision(
                    action=ActionType.ALERT,
                    reasoning=f"Critical issue: {issue.description}",
                    confidence=0.9,
                    details={"priority": "critical"},
                )
        else:
            return Decision(
                action=ActionType.SKIP,
                reasoning="Non-critical issue. Skipping for now.",
                confidence=0.5,
            )
