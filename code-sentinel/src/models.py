"""Data models for Code Sentinel."""

from dataclasses import dataclass
from enum import Enum
from typing import Optional


class Severity(str, Enum):
    """Issue severity levels."""
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INFO = "INFO"


class Category(str, Enum):
    """Issue categories for Java code review."""
    TRANSACTION = "TRANSACTION"
    SQL_RISK = "SQL_RISK"
    RESOURCE_LEAK = "RESOURCE_LEAK"
    CONCURRENCY = "CONCURRENCY"
    EXCEPTION = "EXCEPTION"
    SECURITY = "SECURITY"
    OTHER = "OTHER"


@dataclass
class CodeLocation:
    """Location of an issue in source code."""
    file: str
    start_line: int
    end_line: int


@dataclass
class Issue:
    """A single code review issue."""
    id: str
    severity: Severity
    category: Category
    title: str
    description: str
    suggestion: str
    location: CodeLocation
    confidence: float


@dataclass
class ReviewResult:
    """Complete review result for a PR."""
    summary: str
    issues: list[Issue]


@dataclass
class PRInfo:
    """GitHub PR metadata."""
    owner: str
    repo: str
    number: int
    title: str
    description: str


@dataclass
class FileChange:
    """A single file change in a PR."""
    filename: str
    status: str  # added, modified, removed
    patch: str  # diff content
    content: Optional[str] = None  # full file content
