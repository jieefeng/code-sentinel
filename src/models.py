"""Data models for Code Sentinel."""

from dataclasses import dataclass
from typing import Optional


class Severity(str):
    """Issue severity levels."""
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INFO = "INFO"


# Category is now a plain string, not limited to Java-specific categories.
# Using strings allows different languages to use different category systems.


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
    severity: str  # use string instead of Severity enum
    category: str  # use string instead of Category enum
    title: str
    description: str
    suggestion: str
    location: CodeLocation
    confidence: float
    code_snippet: str = ""      # LLM 返回的触发 issue 的代码片段
    function_name: str = ""     # 所属函数/方法名
    diff_hunk: str = ""         # 整个函数的 diff hunk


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
    language: Optional[str] = None  # file language type


@dataclass
class ConfidenceThreshold:
    """Confidence threshold configuration."""
    high: float = 0.8
    medium: float = 0.6
    low: float = 0.4
    info: float = 0.2
