"""Anomaly detection for data quality monitoring."""

from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from scipy import stats

from src.config import config
from src.quality.validators import QualityIssue


class AnomalyDetector:
    """Detect anomalies in data using statistical methods."""

    def __init__(self):
        self.thresholds = config.quality

    def detect_anomalies(self, df: pd.DataFrame, source_name: str) -> List[QualityIssue]:
        """
        Detect anomalies in the dataset.

        Args:
            df: DataFrame to analyze
            source_name: Name of the data source

        Returns:
            List of quality issues related to anomalies
        """
        issues = []

        # Detect outliers in numeric columns
        issues.extend(self._detect_outliers(df))

        # Detect volume anomalies (row count)
        issues.extend(self._detect_volume_anomalies(df, source_name))

        return issues

    def _detect_outliers(self, df: pd.DataFrame) -> List[QualityIssue]:
        """Detect outliers using Z-score method."""
        issues = []

        for column in df.select_dtypes(include=[np.number]).columns:
            # Skip columns with too few values
            non_null_values = df[column].dropna()
            if len(non_null_values) < 10:
                continue

            # Calculate Z-scores
            z_scores = np.abs(stats.zscore(non_null_values))
            outliers = z_scores > self.thresholds.max_anomaly_score

            outlier_count = outliers.sum()
            if outlier_count > 0:
                outlier_pct = (outlier_count / len(non_null_values)) * 100

                # Only report if outliers are significant
                if outlier_pct > 0.5:  # More than 0.5% outliers
                    issues.append(
                        QualityIssue(
                            severity="info" if outlier_pct < 5 else "warning",
                            check_name="statistical_outliers",
                            description=f"Column has {outlier_count} outliers ({outlier_pct:.2f}%) based on Z-score > {self.thresholds.max_anomaly_score}",
                            affected_columns=[column],
                            affected_rows=outlier_count,
                            details={
                                "outlier_percentage": outlier_pct,
                                "mean": float(non_null_values.mean()),
                                "std": float(non_null_values.std()),
                                "min": float(non_null_values.min()),
                                "max": float(non_null_values.max()),
                            },
                        )
                    )

        return issues

    def _detect_volume_anomalies(
        self, df: pd.DataFrame, source_name: str
    ) -> List[QualityIssue]:
        """
        Detect volume anomalies by comparing row count to historical data.

        Note: This is a simplified version. In production, you'd store historical
        row counts and compare against them.
        """
        issues = []
        row_count = len(df)

        # For now, just check against minimum threshold
        if row_count < self.thresholds.min_row_count:
            issues.append(
                QualityIssue(
                    severity="warning",
                    check_name="volume_anomaly",
                    description=f"Row count {row_count} is below expected minimum {self.thresholds.min_row_count}",
                    affected_columns=[],
                    affected_rows=row_count,
                    details={"row_count": row_count},
                )
            )

        return issues

    def detect_distribution_shift(
        self,
        current_df: pd.DataFrame,
        reference_df: pd.DataFrame,
        column: str,
    ) -> Optional[QualityIssue]:
        """
        Detect distribution shift using Kolmogorov-Smirnov test.

        Args:
            current_df: Current dataset
            reference_df: Reference/historical dataset
            column: Column to compare

        Returns:
            QualityIssue if significant shift detected, None otherwise
        """
        if column not in current_df.columns or column not in reference_df.columns:
            return None

        # Only works for numeric columns
        if not pd.api.types.is_numeric_dtype(current_df[column]):
            return None

        current_values = current_df[column].dropna()
        reference_values = reference_df[column].dropna()

        if len(current_values) < 10 or len(reference_values) < 10:
            return None

        # Perform KS test
        statistic, p_value = stats.ks_2samp(current_values, reference_values)

        # Significant shift if p-value < 0.05
        if p_value < 0.05:
            return QualityIssue(
                severity="warning",
                check_name="distribution_shift",
                description=f"Significant distribution shift detected in column (KS statistic: {statistic:.4f}, p-value: {p_value:.4f})",
                affected_columns=[column],
                details={
                    "ks_statistic": statistic,
                    "p_value": p_value,
                    "current_mean": float(current_values.mean()),
                    "reference_mean": float(reference_values.mean()),
                    "current_std": float(current_values.std()),
                    "reference_std": float(reference_values.std()),
                },
            )

        return None
