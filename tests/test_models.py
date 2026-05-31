"""Tests for data models."""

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


def test_issue_traceability_defaults():
    """Test Issue traceability fields have empty string defaults."""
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
    assert issue.code_snippet == ""
    assert issue.function_name == ""
    assert issue.diff_hunk == ""


def test_issue_traceability_with_values():
    """Test Issue traceability fields with actual values."""
    location = CodeLocation(file="OrderService.java", start_line=45, end_line=50)
    issue = Issue(
        id="ISS-001",
        severity="HIGH",
        category="SECURITY",
        title="事务方法缺少回滚配置",
        description="updateOrderStatus 方法缺少 rollbackFor",
        suggestion="添加 rollbackFor = Exception.class",
        location=location,
        confidence=0.95,
        code_snippet="45  @Transactional\n46  public void updateOrderStatus(Long orderId, String status) {",
        function_name="OrderService.updateOrderStatus",
        diff_hunk="@@ -42,8 +42,10 @@\n public class OrderService {\n+    @Transactional\n     public void updateOrderStatus(",
    )
    assert issue.code_snippet == "45  @Transactional\n46  public void updateOrderStatus(Long orderId, String status) {"
    assert issue.function_name == "OrderService.updateOrderStatus"
    assert "@Transactional" in issue.diff_hunk
