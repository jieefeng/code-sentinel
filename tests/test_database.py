"""Tests for database operations."""

import pytest

from app.database import init_db, record_review, record_issue, record_feedback, get_review, get_stats


@pytest.fixture
def db_path(tmp_path):
    """Create a temporary database path."""
    return str(tmp_path / "test.db")


class TestDatabase:
    """Test database operations."""

    def test_init_db(self, db_path):
        """Creates tables successfully."""
        init_db(db_path)
        review_id = record_review(pr_url="https://github.com/test/repo/pull/1", repo="test/repo", pr_number=1, db_path=db_path)
        assert review_id > 0

    def test_record_review(self, db_path):
        """Records a review."""
        init_db(db_path)
        review_id = record_review(
            pr_url="https://github.com/test/repo/pull/1",
            repo="test/repo",
            pr_number=1,
            issues_found=5,
            issues_published=3,
            cost_cents=0.5,
            db_path=db_path,
        )
        assert review_id > 0

    def test_record_issue(self, db_path):
        """Records an issue."""
        init_db(db_path)
        review_id = record_review(pr_url="https://github.com/test/repo/pull/1", repo="test/repo", pr_number=1, db_path=db_path)
        issue_id = record_issue(
            review_id=review_id,
            file_path="src/main.py",
            line_number=10,
            severity="HIGH",
            confidence_score=85,
            description="Test issue",
            db_path=db_path,
        )
        assert issue_id > 0

    def test_record_feedback(self, db_path):
        """Records feedback."""
        init_db(db_path)
        review_id = record_review(pr_url="https://github.com/test/repo/pull/1", repo="test/repo", pr_number=1, db_path=db_path)
        issue_id = record_issue(review_id=review_id, file_path="src/main.py", db_path=db_path)
        feedback_id = record_feedback(issue_id=issue_id, feedback_type="false_positive", db_path=db_path)
        assert feedback_id > 0

    def test_get_review(self, db_path):
        """Gets review with issues."""
        init_db(db_path)
        review_id = record_review(pr_url="https://github.com/test/repo/pull/1", repo="test/repo", pr_number=1, issues_found=2, db_path=db_path)
        record_issue(review_id=review_id, file_path="src/a.py", db_path=db_path)
        record_issue(review_id=review_id, file_path="src/b.py", db_path=db_path)

        review = get_review(review_id, db_path)
        assert review is not None
        assert review["pr_number"] == 1
        assert len(review["issues"]) == 2

    def test_get_review_not_found(self, db_path):
        """Returns None for non-existent review."""
        init_db(db_path)
        assert get_review(999, db_path) is None

    def test_get_stats_empty(self, db_path):
        """Returns zeros for empty database."""
        init_db(db_path)
        stats = get_stats(db_path)
        assert stats["total_reviews"] == 0
        assert stats["total_issues"] == 0

    def test_get_stats_with_data(self, db_path):
        """Aggregates statistics correctly."""
        init_db(db_path)
        record_review(pr_url="https://github.com/test/repo/pull/1", repo="test/repo", pr_number=1, issues_found=5, issues_published=3, cost_cents=10.0, db_path=db_path)
        record_review(pr_url="https://github.com/test/repo/pull/2", repo="test/repo", pr_number=2, issues_found=3, issues_published=2, cost_cents=20.0, db_path=db_path)

        stats = get_stats(db_path)
        assert stats["total_reviews"] == 2
        assert stats["total_issues"] == 8
        assert stats["total_published"] == 5
        assert abs(stats["avg_cost_cents"] - 15.0) < 0.01
