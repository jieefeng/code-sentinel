"""Tests for data models."""

import pytest
from src.models import (
    Severity,
    CodeLocation,
    Issue,
    ReviewResult,
    PRInfo,
    FileChange,
)


def test_severity_values():
    """Test severity level values."""
    assert Severity.HIGH == "HIGH"
    assert Severity.MEDIUM == "MEDIUM"
    assert Severity.LOW == "LOW"
    assert Severity.INFO == "INFO"


def test_code_location():
    """Test CodeLocation creation."""
    location = CodeLocation(file="test.py", start_line=10, end_line=20)
    assert location.file == "test.py"
    assert location.start_line == 10
    assert location.end_line == 20


def test_issue_creation():
    """Test Issue creation with string category."""
    location = CodeLocation(file="test.py", start_line=10, end_line=20)
    issue = Issue(
        id="TEST-001",
        severity="HIGH",
        category="SECURITY",
        title="Test Issue",
        description="Test description",
        suggestion="Fix it",
        location=location,
        confidence=0.9,
    )
    assert issue.id == "TEST-001"
    assert issue.severity == "HIGH"
    assert issue.category == "SECURITY"
    assert issue.confidence == 0.9


def test_review_result():
    """Test ReviewResult creation."""
    result = ReviewResult(summary="Test summary", issues=[])
    assert result.summary == "Test summary"
    assert result.issues == []


def test_pr_info():
    """Test PRInfo creation."""
    pr_info = PRInfo(
        owner="testowner",
        repo="testrepo",
        number=123,
        title="Test PR",
        description="Test description",
    )
    assert pr_info.owner == "testowner"
    assert pr_info.repo == "testrepo"
    assert pr_info.number == 123


def test_file_change():
    """Test FileChange creation with language field."""
    change = FileChange(
        filename="test.py",
        status="modified",
        patch="@@",
        content="def test(): pass",
        language="python",
    )
    assert change.filename == "test.py"
    assert change.status == "modified"
    assert change.language == "python"


def test_file_change_without_language():
    """Test FileChange creation without language field."""
    change = FileChange(
        filename="test.py",
        status="modified",
        patch="@@",
        content="def test(): pass",
    )
    assert change.language is None
