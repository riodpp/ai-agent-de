"""Data quality validators using Great Expectations and custom checks."""

from typing import Any, Dict, List, Optional

import pandas as pd
import great_expectations as gx

from src.config import config


class QualityIssue:
    """Represents a data quality issue."""

    def __init__(
        self,
        severity: str,  # 'critical', 'warning', 'info'
        check_name: str,
        description: str,
        affected_columns: List[str],
        affected_rows: Optional[int] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        self.severity = severity
        self.check_name = check_name
        self.description = description
        self.affected_columns = affected_columns
        self.affected_rows = affected_rows
        self.details = details or {}

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "severity": self.severity,
            "check_name": self.check_name,
            "description": self.description,
            "affected_columns": self.affected_columns,
            "affected_rows": self.affected_rows,
            "details": self.details,
        }


class DataQualityValidator:
    """Validate data quality using various checks."""

    def __init__(self):
        self.thresholds = config.quality

    def validate(self, df: pd.DataFrame, source_name: str) -> List[QualityIssue]:
        """
        Run all quality checks on a DataFrame.

        Args:
            df: DataFrame to validate
            source_name: Name of the data source

        Returns:
            List of quality issues found
        """
        issues = []

        # Check for empty dataset
        if len(df) == 0:
            issues.append(
                QualityIssue(
                    severity="critical",
                    check_name="empty_dataset",
                    description="Dataset is empty",
                    affected_columns=[],
                    affected_rows=0,
                )
            )
            return issues

        # Check minimum row count
        if len(df) < self.thresholds.min_row_count:
            issues.append(
                QualityIssue(
                    severity="warning",
                    check_name="low_row_count",
                    description=f"Row count {len(df)} below threshold {self.thresholds.min_row_count}",
                    affected_columns=[],
                    affected_rows=len(df),
                )
            )

        # Check for null values
        issues.extend(self._check_null_values(df))

        # Check for duplicate rows
        issues.extend(self._check_duplicates(df))

        # Check data types
        issues.extend(self._check_data_types(df))

        # Check for suspicious values
        issues.extend(self._check_suspicious_values(df))

        return issues

    def _check_null_values(self, df: pd.DataFrame) -> List[QualityIssue]:
        """Check for excessive null values."""
        issues = []
        null_percentages = (df.isnull().sum() / len(df)) * 100

        for column, null_pct in null_percentages.items():
            if null_pct > self.thresholds.max_null_percentage:
                issues.append(
                    QualityIssue(
                        severity="warning" if null_pct < 50 else "critical",
                        check_name="excessive_nulls",
                        description=f"Column has {null_pct:.2f}% null values (threshold: {self.thresholds.max_null_percentage}%)",
                        affected_columns=[column],
                        affected_rows=int(df[column].isnull().sum()),
                        details={"null_percentage": null_pct},
                    )
                )

        return issues

    def _check_duplicates(self, df: pd.DataFrame) -> List[QualityIssue]:
        """Check for duplicate rows."""
        issues = []
        
        try:
            duplicate_count = df.duplicated().sum()

            if duplicate_count > 0:
                duplicate_pct = (duplicate_count / len(df)) * 100
                issues.append(
                    QualityIssue(
                        severity="warning" if duplicate_pct < 10 else "critical",
                        check_name="duplicate_rows",
                        description=f"Found {duplicate_count} duplicate rows ({duplicate_pct:.2f}%)",
                        affected_columns=list(df.columns),
                        affected_rows=duplicate_count,
                        details={"duplicate_percentage": duplicate_pct},
                    )
                )
        except TypeError as e:
            # Handle unhashable types (e.g., dicts in columns from nested JSON)
            # Skip duplicate check for complex data structures
            pass

        return issues

    def _check_data_types(self, df: pd.DataFrame) -> List[QualityIssue]:
        """Check for data type inconsistencies."""
        issues = []

        for column in df.columns:
            # Check if numeric columns have non-numeric values
            if df[column].dtype == "object":
                # Try to identify columns that should be numeric
                non_null_values = df[column].dropna()
                if len(non_null_values) > 0:
                    # Check if most values look numeric
                    numeric_count = non_null_values.apply(
                        lambda x: str(x).replace(".", "").replace("-", "").isdigit()
                    ).sum()
                    numeric_pct = (numeric_count / len(non_null_values)) * 100

                    if numeric_pct > 80 and numeric_pct < 100:
                        issues.append(
                            QualityIssue(
                                severity="warning",
                                check_name="mixed_types",
                                description=f"Column appears mostly numeric ({numeric_pct:.1f}%) but has non-numeric values",
                                affected_columns=[column],
                                details={"numeric_percentage": numeric_pct},
                            )
                        )

        return issues

    def _check_suspicious_values(self, df: pd.DataFrame) -> List[QualityIssue]:
        """Check for suspicious or placeholder values."""
        issues = []
        suspicious_patterns = [
            "unknown",
            "n/a",
            "null",
            "none",
            "test",
            "dummy",
            "placeholder",
            "xxx",
        ]

        for column in df.select_dtypes(include=["object"]).columns:
            for pattern in suspicious_patterns:
                matches = df[column].astype(str).str.lower().str.contains(pattern, na=False).sum()
                if matches > 0:
                    match_pct = (matches / len(df)) * 100
                    if match_pct > 1:  # More than 1% suspicious values
                        issues.append(
                            QualityIssue(
                                severity="info",
                                check_name="suspicious_values",
                                description=f"Column contains '{pattern}' in {matches} rows ({match_pct:.2f}%)",
                                affected_columns=[column],
                                affected_rows=matches,
                                details={"pattern": pattern, "match_percentage": match_pct},
                            )
                        )

        return issues

    def validate_with_great_expectations(
        self, df: pd.DataFrame, expectations: List[Dict[str, Any]]
    ) -> List[QualityIssue]:
        """
        Validate using Great Expectations.

        Args:
            df: DataFrame to validate
            expectations: List of expectation configurations

        Returns:
            List of quality issues
        """
        issues = []
        
        try:
            # Create an in-memory GX context
            context = gx.get_context(mode="ephemeral")
            
            # Use the default pandas datasource
            datasource = context.data_sources.pandas_default
            
            # Add a dataframe asset and batch definition
            asset = datasource.add_dataframe_asset(name="validation_asset")
            batch_definition = asset.add_batch_definition_whole_dataframe("validation_batch")
            
            # Create an expectation suite
            suite_name = "validation_suite"
            suite = context.suites.add(gx.ExpectationSuite(name=suite_name))
            
            # Add expectations to the suite
            for exp_config in expectations:
                exp_type = exp_config["expectation_type"]
                kwargs = exp_config.get("kwargs", {})
                
                try:
                    # Get the expectation class and create an instance
                    # Convert snake_case expectation_type to PascalCase class name
                    # e.g., expect_column_values_to_not_be_null -> ExpectColumnValuesToNotBeNull
                    class_name = ''.join(word.capitalize() for word in exp_type.split('_'))
                    
                    # Get the expectation class from gx.expectations
                    expectation_class = getattr(gx.expectations, class_name)
                    expectation = expectation_class(**kwargs)
                    suite.add_expectation(expectation)
                except AttributeError as e:
                    issues.append(
                        QualityIssue(
                            severity="info",
                            check_name=exp_type,
                            description=f"Expectation class not found: {class_name}",
                            affected_columns=[],
                            details={"error": str(e), "class_name": class_name},
                        )
                    )
                except Exception as e:
                    issues.append(
                        QualityIssue(
                            severity="info",
                            check_name=exp_type,
                            description=f"Failed to add expectation: {e}",
                            affected_columns=[],
                            details={"error": str(e)},
                        )
                    )
            
            # Create a validation definition
            validation_definition = context.validation_definitions.add(
                gx.ValidationDefinition(
                    name="validation_definition",
                    data=batch_definition,
                    suite=suite,
                )
            )
            
            # Run validation with the dataframe passed as batch parameters
            validation_result = validation_definition.run(
                batch_parameters={"dataframe": df}
            )
            
            # Process results
            for result in validation_result.results:
                if not result.success:
                    exp_config = result.expectation_config
                    # Get column name if available
                    column = exp_config.kwargs.get("column", "")
                    affected_columns = [column] if column else []
                    
                    issues.append(
                        QualityIssue(
                            severity="warning",
                            check_name=exp_config.type,
                            description=f"Great Expectations check failed: {exp_config.type}",
                            affected_columns=affected_columns,
                            details=result.to_json_dict(),
                        )
                    )
                    
        except Exception as e:
            issues.append(
                QualityIssue(
                    severity="info",
                    check_name="gx_validation",
                    description=f"Failed to run GX validation: {e}",
                    affected_columns=[],
                    details={"error": str(e)},
                )
            )

        return issues
