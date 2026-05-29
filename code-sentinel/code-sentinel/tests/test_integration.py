"""Integration tests for Code Sentinel."""

from unittest.mock import MagicMock, patch

from src.github_client import GitHubClient
from src.context_slicer import JavaContextSlicer
from src.llm_analyzer import LLMAnalyzer
from src.report_generator import ReportGenerator
from src.models import FileChange, ReviewResult, Issue, Severity, Category, CodeLocation


def test_full_workflow():
    """Test full workflow from PR URL to HTML report."""
    # Mock GitHub client
    mock_github = MagicMock(spec=GitHubClient)
    mock_github.parse_pr_url.return_value = ("owner", "repo", 123)
    mock_github.get_pr_info.return_value = MagicMock(
        owner="owner",
        repo="repo",
        number=123,
        title="Test PR",
        description="Test description",
    )
    mock_github.get_pr_files.return_value = [
        FileChange(
            filename="Test.java",
            status="modified",
            patch="@@ -3, +3 @@\n-        int x = 1;\n+        int x = 2;",
        )
    ]
    mock_github.get_pr_head_sha.return_value = "abc123"
    mock_github.get_file_content.return_value = """
public class Test {
    public void method1() {
        int x = 1;
    }
}"""

    # Mock LLM analyzer
    mock_llm = MagicMock(spec=LLMAnalyzer)
    mock_llm.analyze.return_value = ReviewResult(
        summary="测试总结",
        issues=[
            Issue(
                id="ISS-001",
                severity=Severity.HIGH,
                category=Category.TRANSACTION,
                title="测试问题",
                description="测试描述",
                suggestion="测试建议",
                location=CodeLocation(file="Test.java", start_line=3, end_line=5),
                confidence=0.95,
            )
        ],
    )

    # Test workflow
    context_slicer = JavaContextSlicer()

    # 1. Parse PR URL
    owner, repo, pr_number = mock_github.parse_pr_url("https://github.com/owner/repo/pull/123")
    assert owner == "owner"
    assert repo == "repo"
    assert pr_number == 123

    # 2. Get PR info
    pr_info = mock_github.get_pr_info(owner, repo, pr_number)
    assert pr_info.title == "Test PR"

    # 3. Get file changes
    changes = mock_github.get_pr_files(owner, repo, pr_number)
    assert len(changes) == 1

    # 4. Get file content and slice context
    content = mock_github.get_file_content(owner, repo, changes[0].filename, "abc123")
    slices = context_slicer.slice_file(changes[0], content)
    assert len(slices) > 0

    # 5. Analyze with LLM
    result = mock_llm.analyze(slices)
    assert len(result.issues) == 1

    # 6. Generate report
    report_generator = ReportGenerator()
    html = report_generator.generate_html(result)
    assert "Code Sentinel" in html
    assert "测试总结" in html
