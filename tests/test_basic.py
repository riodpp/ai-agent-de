"""Basic tests for core functionality."""

import pytest
import pandas as pd
from src.quality.validators import DataQualityValidator, QualityIssue
from src.quality.anomaly_detector import AnomalyDetector
from src.ingestion.schema_registry import SchemaRegistry


def test_quality_validator_null_detection():
    """Test that null value detection works."""
    validator = DataQualityValidator()

    # Create test data with nulls
    df = pd.DataFrame({
        "col1": [1, 2, None, 4, 5],
        "col2": ["a", "b", "c", "d", "e"],
    })

    issues = validator.validate(df, "test_source")

    # Should detect null values in col1
    null_issues = [i for i in issues if i.check_name == "excessive_nulls"]
    assert len(null_issues) > 0


def test_quality_validator_duplicates():
    """Test that duplicate detection works."""
    validator = DataQualityValidator()

    # Create test data with duplicates
    df = pd.DataFrame({
        "col1": [1, 2, 2, 3, 3, 3],
        "col2": ["a", "b", "b", "c", "c", "c"],
    })

    issues = validator.validate(df, "test_source")

    # Should detect duplicates
    dup_issues = [i for i in issues if i.check_name == "duplicate_rows"]
    assert len(dup_issues) > 0


def test_anomaly_detector():
    """Test anomaly detection."""
    detector = AnomalyDetector()

    # Create data with outliers
    df = pd.DataFrame({
        "value": [10, 12, 11, 13, 12, 100, 11, 12],  # 100 is an outlier
    })

    issues = detector.detect_anomalies(df, "test_source")

    # Should detect outliers
    outlier_issues = [i for i in issues if i.check_name == "statistical_outliers"]
    assert len(outlier_issues) > 0


def test_schema_registry():
    """Test schema registry and drift detection."""
    registry = SchemaRegistry(registry_path="data/test_schema_registry.json")

    # Register initial schema
    schema_v1 = {"col1": "int64", "col2": "object"}
    registry.register_schema("test_source", schema_v1)

    # Check no drift with same schema
    drift = registry.detect_drift("test_source", schema_v1)
    assert not registry.has_drift(drift)

    # Check drift with new column
    schema_v2 = {"col1": "int64", "col2": "object", "col3": "float64"}
    drift = registry.detect_drift("test_source", schema_v2)
    assert registry.has_drift(drift)
    assert "col3" in drift["added_columns"]


def test_csv_connector():
    """Test CSV connector."""
    from src.ingestion.connectors import CSVConnector

    connector = CSVConnector(
        "test_csv",
        {"path": "examples/data/customers.csv"}
    )

    df = connector.read()
    assert len(df) > 0
    assert "name" in df.columns

    schema = connector.get_schema()
    assert "name" in schema


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
