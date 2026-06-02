"""Tests for GitHub commenter."""

import pytest
from unittest.mock import Mock, patch, MagicMock

from src.github_commenter import GitHubCommenter, SEVERITY_EMOJI
from src.models import Issue, ReviewResult, CodeLocation, Severity
from src.confidence import ScoreResult


def make_issue(**kwargs) -> Issue:
    """Helper to create an Issue with defaults."""
    defaults = {
        "id": "test-1",
        "severity": Severity.HIGH,
        "category": "BUG",
        "title": "Test issue",
        "description": "A test issue description",
        "suggestion": "Fix it",
        "location": CodeLocation(file="test.py", start_line=10, end_line=15),
        "confidence": 0.8,
        "code_snippet": "x = 1",
        "function_name": "test_func",
        "diff_hunk": "@@ -1,5 +1,10 @@\n+def test_func():\n+    x = 1",
    }
    defaults.update(kwargs)
    return Issue(**defaults)


class TestGitHubCommenter:
    """Test the GitHubCommenter class."""

    def test_format_comment_body_basic(self):
        """Formats basic comment body."""
        commenter = GitHubCommenter("test-token")
        issue = make_issue()
        result = commenter._format_comment_body(issue, None)

        assert "🔴 **HIGH**" in result
        assert "**Test issue**" in result
        assert "A test issue description" in result

    def test_format_comment_body_with_code_snippet(self):
        """Includes code snippet in comment."""
        commenter = GitHubCommenter("test-token")
        issue = make_issue(code_snippet="x = 1\ny = 2")
        result = commenter._format_comment_body(issue, None)

        assert "```python" in result
        assert "x = 1" in result

    def test_format_comment_body_with_suggestion(self):
        """Includes suggestion in comment."""
        commenter = GitHubCommenter("test-token")
        issue = make_issue(suggestion="Add null check")
        result = commenter._format_comment_body(issue, None)

        assert "**建议修复:**" in result
        assert "Add null check" in result

    def test_format_comment_body_with_score(self):
        """Includes confidence score in comment."""
        commenter = GitHubCommenter("test-token")
        issue = make_issue()
        score = ScoreResult(score=85, reasons=["定位到具体行 (+25)", "本次PR新增代码 (+25)"])
        result = commenter._format_comment_body(issue, score)

        assert "置信度: 85/100" in result
        assert "<details>" in result
        assert "评分依据" in result

    def test_format_summary(self):
        """Formats review summary."""
        commenter = GitHubCommenter("test-token")
        review_result = ReviewResult(summary="Found 3 issues", issues=[])
        result = commenter._format_summary(review_result, 3)

        assert "## 🤖 Code Sentinel 审查报告" in result
        assert "Found 3 issues" in result
        assert "共发现 0 个问题，发布 3 条评论" in result

    def test_severity_emoji_mapping(self):
        """All severity levels have emoji mapping."""
        assert Severity.HIGH in SEVERITY_EMOJI
        assert Severity.MEDIUM in SEVERITY_EMOJI
        assert Severity.LOW in SEVERITY_EMOJI
        assert Severity.INFO in SEVERITY_EMOJI

    def test_calculate_diff_position_with_hunk(self):
        """Calculates diff position from hunk."""
        commenter = GitHubCommenter("test-token")
        issue = make_issue(
            location=CodeLocation(file="test.py", start_line=2, end_line=2),
            diff_hunk="@@ -1,3 +1,5 @@\n old\n+new line 1\n+new line 2\n still here",
        )
        position = commenter._calculate_diff_position(issue)
        assert position is not None
        assert position > 0

    def test_calculate_diff_position_without_hunk(self):
        """Returns None when no diff hunk available."""
        commenter = GitHubCommenter("test-token")
        issue = make_issue(diff_hunk="")
        position = commenter._calculate_diff_position(issue)
        assert position is None

    def test_submit_review_no_issues(self):
        """Returns no_issues when there are no issues."""
        commenter = GitHubCommenter("test-token")
        review_result = ReviewResult(summary="No issues", issues=[])
        result = commenter.submit_review("owner", "repo", 1, review_result, {})

        assert result["status"] == "no_issues"

    def test_submit_review_with_issues(self):
        """Submits review with issues."""
        # Create commenter and mock its session
        commenter = GitHubCommenter("test-token")
        mock_response = Mock()
        mock_response.json.return_value = {"id": 123}
        mock_response.raise_for_status.return_value = None
        commenter.session.post = Mock(return_value=mock_response)

        issue = make_issue(
            diff_hunk="@@ -1,3 +1,5 @@\n old\n+new line 1\n+new line 2\n",
        )
        review_result = ReviewResult(summary="Found 1 issue", issues=[issue])
        scores = {"test-1": ScoreResult(score=85, reasons=["test"])}

        result = commenter.submit_review("owner", "repo", 1, review_result, scores)

        assert result["status"] == "submitted"
        commenter.session.post.assert_called_once()
