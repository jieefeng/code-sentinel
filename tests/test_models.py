"""Tests for data models."""

from src.models import (
    Severity,
    Category,
    CodeLocation,
    Issue,
    ReviewResult,
    PRInfo,
    FileChange,
)


def test_severity_enum():
    """Test Severity enum values."""
    assert Severity.HIGH == "HIGH"
    assert Severity.MEDIUM == "MEDIUM"
    assert Severity.LOW == "LOW"
    assert Severity.INFO == "INFO"


def test_category_enum():
    """Test Category enum values."""
    assert Category.TRANSACTION == "TRANSACTION"
    assert Category.SQL_RISK == "SQL_RISK"
    assert Category.RESOURCE_LEAK == "RESOURCE_LEAK"


def test_code_location():
    """Test CodeLocation creation."""
    loc = CodeLocation(file="test.java", start_line=10, end_line=20)
    assert loc.file == "test.java"
    assert loc.start_line == 10
    assert loc.end_line == 20


def test_issue():
    """Test Issue creation."""
    issue = Issue(
        id="ISS-001",
        severity=Severity.HIGH,
        category=Category.TRANSACTION,
        title="Test Issue",
        description="Test description",
        suggestion="Test suggestion",
        location=CodeLocation(file="test.java", start_line=10, end_line=20),
        confidence=0.95,
    )
    assert issue.id == "ISS-001"
    assert issue.severity == Severity.HIGH
    assert issue.confidence == 0.95


def test_review_result():
    """Test ReviewResult creation."""
    result = ReviewResult(summary="Test summary", issues=[])
    assert result.summary == "Test summary"
    assert len(result.issues) == 0


def test_pr_info():
    """Test PRInfo creation."""
    pr = PRInfo(
        owner="testuser",
        repo="testrepo",
        number=1,
        title="Test PR",
        description="Test description",
    )
    assert pr.owner == "testuser"
    assert pr.number == 1


def test_file_change():
    """Test FileChange creation."""
    change = FileChange(
        filename="test.java",
        status="modified",
        patch="@@ -1, +1 @@",
    )
    assert change.filename == "test.java"
    assert change.status == "modified"
    assert change.content is None
