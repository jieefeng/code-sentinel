"""SQLite database for Code Sentinel."""

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Optional

DEFAULT_DB_PATH = "data/code-sentinel.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pr_url TEXT NOT NULL,
    repo TEXT NOT NULL,
    pr_number INTEGER NOT NULL,
    status TEXT DEFAULT 'pending',
    issues_found INTEGER DEFAULT 0,
    issues_published INTEGER DEFAULT 0,
    token_input INTEGER DEFAULT 0,
    token_output INTEGER DEFAULT 0,
    cost_cents REAL DEFAULT 0,
    duration_ms INTEGER DEFAULT 0,
    llm_model TEXT,
    llm_provider TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS issues (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    review_id INTEGER REFERENCES reviews(id),
    file_path TEXT NOT NULL,
    line_number INTEGER,
    severity TEXT,
    confidence_score INTEGER,
    published BOOLEAN,
    category TEXT,
    description TEXT,
    code_snippet TEXT,
    function_name TEXT,
    diff_hunk TEXT
);

CREATE TABLE IF NOT EXISTS feedbacks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    issue_id INTEGER REFERENCES issues(id),
    feedback_type TEXT,
    user_comment TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""


@contextmanager
def get_connection(db_path: Optional[str] = None):
    """Get a database connection with WAL mode."""
    path = db_path or DEFAULT_DB_PATH
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Optional[str] = None):
    """Initialize database tables."""
    with get_connection(db_path) as conn:
        conn.executescript(SCHEMA)


def record_review(
    pr_url: str,
    repo: str,
    pr_number: int,
    status: str = "completed",
    issues_found: int = 0,
    issues_published: int = 0,
    token_input: int = 0,
    token_output: int = 0,
    cost_cents: float = 0,
    duration_ms: int = 0,
    llm_model: str = "",
    llm_provider: str = "",
    db_path: Optional[str] = None,
) -> int:
    """Record a review and return its ID."""
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """INSERT INTO reviews
            (pr_url, repo, pr_number, status, issues_found, issues_published,
             token_input, token_output, cost_cents, duration_ms, llm_model, llm_provider)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (pr_url, repo, pr_number, status, issues_found, issues_published,
             token_input, token_output, cost_cents, duration_ms, llm_model, llm_provider),
        )
        return cursor.lastrowid


def record_issue(
    review_id: int,
    file_path: str,
    line_number: int = 0,
    severity: str = "",
    confidence_score: int = 0,
    published: bool = True,
    category: str = "",
    description: str = "",
    code_snippet: str = "",
    function_name: str = "",
    diff_hunk: str = "",
    db_path: Optional[str] = None,
) -> int:
    """Record an issue and return its ID."""
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """INSERT INTO issues
            (review_id, file_path, line_number, severity, confidence_score,
             published, category, description, code_snippet, function_name, diff_hunk)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (review_id, file_path, line_number, severity, confidence_score,
             published, category, description, code_snippet, function_name, diff_hunk),
        )
        return cursor.lastrowid


def record_feedback(
    issue_id: int,
    feedback_type: str,
    user_comment: str = "",
    db_path: Optional[str] = None,
) -> int:
    """Record user feedback and return its ID."""
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            "INSERT INTO feedbacks (issue_id, feedback_type, user_comment) VALUES (?, ?, ?)",
            (issue_id, feedback_type, user_comment),
        )
        return cursor.lastrowid


def get_review(review_id: int, db_path: Optional[str] = None) -> Optional[dict]:
    """Get a review with its issues."""
    with get_connection(db_path) as conn:
        review = conn.execute("SELECT * FROM reviews WHERE id = ?", (review_id,)).fetchone()
        if not review:
            return None
        issues = conn.execute("SELECT * FROM issues WHERE review_id = ?", (review_id,)).fetchall()
        return {**dict(review), "issues": [dict(i) for i in issues]}


def get_stats(db_path: Optional[str] = None) -> dict:
    """Get aggregated statistics."""
    with get_connection(db_path) as conn:
        stats = conn.execute("""
            SELECT
                COUNT(*) as total_reviews,
                SUM(issues_found) as total_issues,
                SUM(issues_published) as total_published,
                AVG(cost_cents) as avg_cost,
                AVG(duration_ms) as avg_duration
            FROM reviews
        """).fetchone()

        feedback_count = conn.execute("SELECT COUNT(*) FROM feedbacks").fetchone()

        return {
            "total_reviews": stats["total_reviews"] or 0,
            "total_issues": stats["total_issues"] or 0,
            "total_published": stats["total_published"] or 0,
            "avg_cost_cents": round(stats["avg_cost"] or 0, 2),
            "avg_duration_ms": int(stats["avg_duration"] or 0),
            "total_feedbacks": feedback_count[0] or 0,
        }
