"""Tests for deterministic confidence scoring."""

import pytest

from src.confidence import (
    score_issue,
    filter_by_threshold,
    ScoreResult,
    _parse_added_lines,
    _parse_removed_lines,
    _extract_identifiers,
)
from src.models import Issue, FileChange, CodeLocation, Severity


def make_issue(**kwargs) -> Issue:
    """Helper to create an Issue with defaults.

    Default has start_line=0 (no line bonus) for predictable base score.
    """
    defaults = {
        "id": "test-1",
        "severity": Severity.MEDIUM,
        "category": "BUG",
        "title": "Test issue",
        "description": "A test issue description",
        "suggestion": "Fix it",
        "location": CodeLocation(file="test.py", start_line=0, end_line=0),
        "confidence": 0.8,
        "code_snippet": "x = 1",
        "function_name": "test_func",
        "diff_hunk": "@@ -1,5 +1,10 @@\n+def test_func():\n+    x = 1",
    }
    defaults.update(kwargs)
    return Issue(**defaults)


def make_file_change(**kwargs) -> FileChange:
    """Helper to create a FileChange with defaults."""
    defaults = {
        "filename": "test.py",
        "status": "modified",
        "patch": "@@ -1,5 +1,10 @@\n+def test_func():\n+    x = 1\n+    y = 2",
        "content": "def test_func():\n    x = 1\n    y = 2\n",
        "language": "python",
    }
    defaults.update(kwargs)
    return FileChange(**defaults)


class TestScoreIssue:
    """Test the score_issue function."""

    def test_base_score(self):
        """All issues start at 40."""
        issue = make_issue()
        result = score_issue(issue)
        assert result.score == 40

    def test_specific_line_location(self):
        """Issues with specific line get +25."""
        issue = make_issue(location=CodeLocation(file="test.py", start_line=10, end_line=15))
        result = score_issue(issue)
        assert result.score == 65  # 40 + 25
        assert any("定位到具体行" in r for r in result.reasons)

    def test_no_line_location(self):
        """Issues with start_line=0 don't get line bonus."""
        issue = make_issue(location=CodeLocation(file="test.py", start_line=0, end_line=0))
        result = score_issue(issue)
        assert result.score == 40

    def test_new_code_bonus(self):
        """Issues on new code get +25."""
        issue = make_issue(
            location=CodeLocation(file="test.py", start_line=2, end_line=3),
        )
        file_change = make_file_change(
            patch="@@ -1,3 +1,5 @@\n old\n+new line 1\n+new line 2\n",
        )
        result = score_issue(issue, file_change)
        assert result.score == 90  # 40 + 25 (line) + 25 (new code)

    def test_cites_rule(self):
        """Issues citing OWASP get +20."""
        issue = make_issue(description="This violates OWASP A03:2021")
        result = score_issue(issue)
        assert result.score == 60  # 40 + 20
        assert any("引用具体规则" in r for r in result.reasons)

    def test_cites_cwe(self):
        """Issues citing CWE get +20."""
        issue = make_issue(description="CWE-79: Cross-site Scripting")
        result = score_issue(issue)
        assert result.score == 60

    def test_reproducible_scenario(self):
        """Issues with reproduction steps get +15."""
        issue = make_issue(description="当输入为空时会抛出异常")
        result = score_issue(issue)
        assert result.score == 55  # 40 + 15
        assert any("可复现场景" in r for r in result.reasons)

    def test_reproducible_english(self):
        """English reproduction patterns also work."""
        issue = make_issue(description="When input is null, it will throw NPE")
        result = score_issue(issue)
        assert result.score == 55

    def test_deleted_code_penalty(self):
        """Issues on deleted code get -30."""
        issue = make_issue(
            location=CodeLocation(file="test.py", start_line=2, end_line=2),
        )
        file_change = make_file_change(
            patch="@@ -1,5 +1,3 @@\n keep\n-old line\n-removed\n keep\n+new\n",
        )
        result = score_issue(issue, file_change)
        # 40 + 25 (line) - 30 (deleted code) = 35
        assert result.score == 35

    def test_linter_catchable_penalty(self):
        """Style issues without rule citation get -25 (and also -25 for subjective style)."""
        issue = make_issue(category="STYLE", severity=Severity.LOW)
        result = score_issue(issue)
        # 40 - 25 (linter) - 25 (subjective style) = -10, clamped to 0
        assert result.score == 0

    def test_style_with_rule_no_penalty(self):
        """Style issues with rule citation don't get double penalty."""
        issue = make_issue(
            category="STYLE",
            severity=Severity.LOW,
            description="Violates OWASP naming convention",
        )
        result = score_issue(issue)
        # 40 + 20 (rule) - 25 (style) = 35
        assert result.score == 35

    def test_subjective_style_penalty(self):
        """Pure style preferences get -25 (and also -25 for linter catchable)."""
        issue = make_issue(category="STYLE", severity=Severity.INFO)
        result = score_issue(issue)
        # 40 - 25 (linter) - 25 (subjective style) = -10, clamped to 0
        assert result.score == 0

    def test_hallucinated_symbol_penalty(self):
        """Issues referencing non-existent symbols get -50."""
        issue = make_issue(description="The function nonExistentFunc has a bug")
        file_change = make_file_change(content="def real_func(): pass")
        result = score_issue(issue, file_change)
        # 40 - 50 = -10, clamped to 0
        assert result.score == 0

    def test_existing_symbol_no_penalty(self):
        """Issues referencing existing symbols don't get penalized."""
        issue = make_issue(description="The function real_func has a bug")
        file_change = make_file_change(content="def real_func(): pass")
        result = score_issue(issue, file_change)
        assert result.score == 40

    def test_score_clamped_minimum(self):
        """Score is clamped to minimum 0."""
        issue = make_issue(
            category="STYLE",
            severity=Severity.INFO,
            description="The function nonExistentFunc has a style issue",
        )
        file_change = make_file_change(content="def real_func(): pass")
        result = score_issue(issue, file_change)
        # 40 - 25 (linter) - 25 (style) - 50 (hallucination) = -60 -> clamped to 0
        assert result.score == 0

    def test_score_clamped_maximum(self):
        """Score is clamped to maximum 100."""
        issue = make_issue(
            description="This violates OWASP A03:2021. When input is null it will throw NPE",
            location=CodeLocation(file="test.py", start_line=2, end_line=3),
        )
        file_change = make_file_change(
            patch="@@ -1,3 +1,5 @@\n old\n+new line 1\n+new line 2\n",
        )
        result = score_issue(issue, file_change)
        # 40 + 25 (line) + 25 (new code) + 20 (rule) + 15 (repro) = 125 -> clamped to 100
        assert result.score == 100

    def test_no_file_change(self):
        """Works without file_change context."""
        issue = make_issue()
        result = score_issue(issue, file_change=None)
        assert result.score == 40


class TestFilterByThreshold:
    """Test the filter_by_threshold function."""

    def test_filter_passes_high_score(self):
        """Issues above threshold pass."""
        issues = [
            make_issue(
                id="1",
                description="OWASP violation. When input is null it will throw NPE",
                location=CodeLocation(file="test.py", start_line=10, end_line=15),
            ),
        ]
        file_changes = {"test.py": make_file_change()}
        results = filter_by_threshold(issues, file_changes, threshold=80)
        assert len(results) == 1

    def test_filter_rejects_low_score(self):
        """Issues below threshold are filtered out."""
        issues = [
            make_issue(id="1", category="STYLE", severity=Severity.INFO),
        ]
        file_changes = {"test.py": make_file_change()}
        results = filter_by_threshold(issues, file_changes, threshold=80)
        assert len(results) == 0

    def test_filter_mixed_scores(self):
        """Only high-scoring issues pass."""
        issues = [
            make_issue(
                id="1",
                description="OWASP violation. When input is null it will throw NPE",
                location=CodeLocation(file="test.py", start_line=10, end_line=15),
            ),
            make_issue(id="2", category="STYLE", severity=Severity.INFO),
        ]
        file_changes = {"test.py": make_file_change()}
        results = filter_by_threshold(issues, file_changes, threshold=80)
        assert len(results) == 1
        assert results[0][0].id == "1"


class TestParsePatch:
    """Test patch parsing utilities."""

    def test_parse_added_lines(self):
        """Correctly identifies added lines."""
        patch = "@@ -1,3 +1,5 @@\n old\n+new1\n+new2\n still here"
        added = _parse_added_lines(patch)
        assert 2 in added
        assert 3 in added
        assert 1 not in added
        assert 4 not in added

    def test_parse_removed_lines(self):
        """Correctly identifies removed lines."""
        patch = "@@ -1,5 +1,3 @@\n keep\n-removed1\n-removed2\n+new\n keep"
        removed = _parse_removed_lines(patch)
        assert 2 in removed
        assert 3 in removed
        assert 1 not in removed

    def test_parse_multiple_hunks(self):
        """Handles multiple hunks."""
        patch = "@@ -1,3 +1,3 @@\n keep\n-old1\n+new1\n keep\n@@ -10,3 +10,3 @@\n keep\n-old2\n+new2\n keep"
        added = _parse_added_lines(patch)
        removed = _parse_removed_lines(patch)
        assert 2 in added
        assert 11 in added
        assert 2 in removed
        assert 11 in removed

    def test_extract_identifiers(self):
        """Extracts code identifiers from text."""
        text = "The function calculateTotal has a bug in OrderService"
        identifiers = _extract_identifiers(text)
        assert "calculateTotal" in identifiers  # camelCase
        assert "OrderService" in identifiers  # PascalCase

    def test_extract_identifiers_filters_short(self):
        """Short identifiers and non-code-like words are filtered."""
        text = "x = y + z in myFunction"
        identifiers = _extract_identifiers(text)
        # myFunction is camelCase, so it should be extracted
        assert "myFunction" in identifiers
        # x, y, z are short and not code-like, so they should be filtered
        assert "x" not in identifiers
        assert "y" not in identifiers
        assert "z" not in identifiers
