"""Deterministic confidence scoring for code review issues.

Uses pure rules (no LLM) to calculate a 0-100 confidence score for each issue.
Based on the Claude Prism open-source framework.
"""

import re
from dataclasses import dataclass

from src.models import Issue, FileChange, Severity


@dataclass
class ScoreResult:
    """Result of confidence scoring."""
    score: int
    reasons: list[str]


# Keywords that indicate a rule citation
RULE_KEYWORDS = [
    "OWASP", "CWE", "CVE", "ISO", "NIST", "PCI", "GDPR", "HIPAA",
    "SANS", "CERT", "MISRA", "SEI", "STRIDE", "LINDDUN",
]

# Patterns that indicate a reproducible scenario
REPRODUCTION_PATTERNS = [
    r"当.*时", r"如果.*会", r"输入.*输出", r"预期.*实际",
    r"when.*will", r"when.*then", r"if.*will", r"if.*then",
    r"input.*output", r"expected.*actual",
    r"步骤:", r"重现:", r"复现:", r"steps:", r"reproduce:",
    r"抛出", r"导致", r"引发", r"throw", r"cause", r"result in",
]

# Style-related categories
STYLE_CATEGORIES = {"STYLE", "FORMAT", "NAMING", "IMPORT"}


def score_issue(issue: Issue, file_change: FileChange | None = None) -> ScoreResult:
    """Calculate deterministic confidence score for an issue.

    Args:
        issue: The code review issue to score.
        file_change: The file change context (optional, for patch-based checks).

    Returns:
        ScoreResult with score (0-100) and list of scoring reasons.
    """
    score = 40  # Base score
    reasons = []

    # === Positive factors ===

    # Specific line location (+25)
    if issue.location and issue.location.start_line > 0:
        score += 25
        reasons.append(f"定位到具体行 (+25)")

    # New code in this PR (+25)
    if file_change and _is_new_code(issue, file_change):
        score += 25
        reasons.append("本次PR新增代码 (+25)")

    # Cites specific rule (+20)
    if _cites_rule(issue):
        score += 20
        reasons.append("引用具体规则 (+20)")

    # Reproducible scenario (+15)
    if _has_reproduction(issue):
        score += 15
        reasons.append("可复现场景 (+15)")

    # === Negative factors ===

    # Comments deleted code (-30)
    if file_change and _references_removed_code(issue, file_change):
        score -= 30
        reasons.append("评论已删除代码 (-30)")

    # Linter catchable (-25)
    if _is_linter_catchable(issue):
        score -= 25
        reasons.append("linter可捕获 (-25)")

    # Pure style preference (-25)
    if _is_subjective_style(issue):
        score -= 25
        reasons.append("纯风格偏好 (-25)")

    # Hallucinated symbol (-50)
    if file_change and _has_hallucinated_symbol(issue, file_change):
        score -= 50
        reasons.append("引用不存在的符号 (-50)")

    # Clamp to 0-100
    score = max(0, min(100, score))

    return ScoreResult(score=score, reasons=reasons)


def filter_by_threshold(
    issues: list[Issue],
    file_changes: dict[str, FileChange],
    threshold: int = 80,
) -> list[tuple[Issue, ScoreResult]]:
    """Filter issues by confidence threshold.

    Args:
        issues: List of issues to filter.
        file_changes: Dict mapping filename to FileChange.
        threshold: Minimum confidence score to pass.

    Returns:
        List of (issue, score_result) tuples that pass the threshold.
    """
    results = []
    for issue in issues:
        file_change = file_changes.get(issue.location.file)
        score_result = score_issue(issue, file_change)
        if score_result.score >= threshold:
            results.append((issue, score_result))
    return results


def _is_new_code(issue: Issue, file_change: FileChange) -> bool:
    """Check if the issue references code added in this PR."""
    if not file_change.patch:
        return False

    line = issue.location.start_line
    # Parse added lines from patch
    added_lines = _parse_added_lines(file_change.patch)
    return line in added_lines


def _references_removed_code(issue: Issue, file_change: FileChange) -> bool:
    """Check if the issue only references deleted code."""
    if not file_change.patch:
        return False

    line = issue.location.start_line
    removed_lines = _parse_removed_lines(file_change.patch)
    added_lines = _parse_added_lines(file_change.patch)

    # Only penalize if line is in removed but not in added
    return line in removed_lines and line not in added_lines


def _cites_rule(issue: Issue) -> bool:
    """Check if the issue cites a specific rule or standard."""
    text = f"{issue.title} {issue.description} {issue.suggestion}".upper()
    return any(keyword in text for keyword in RULE_KEYWORDS)


def _has_reproduction(issue: Issue) -> bool:
    """Check if the issue describes a reproducible scenario."""
    text = f"{issue.title} {issue.description} {issue.suggestion}"
    return any(re.search(pattern, text, re.IGNORECASE) for pattern in REPRODUCTION_PATTERNS)


def _is_linter_catchable(issue: Issue) -> bool:
    """Check if the issue could be caught by a linter."""
    return (
        issue.category.upper() in STYLE_CATEGORIES
        and not _cites_rule(issue)
    )


def _is_subjective_style(issue: Issue) -> bool:
    """Check if the issue is a pure style preference."""
    return (
        issue.category.upper() in STYLE_CATEGORIES
        and issue.severity in (Severity.LOW, Severity.INFO)
    )


def _has_hallucinated_symbol(issue: Issue, file_change: FileChange) -> bool:
    """Check if the issue references symbols not found in the code.

    Only flags identifiers that look like code (camelCase, snake_case, PascalCase)
    and are not found in the file content.
    """
    if not file_change.content:
        return False

    # Extract identifiers from issue description
    identifiers = _extract_identifiers(issue.description)

    # Check if each identifier exists in the file content
    for ident in identifiers:
        if len(ident) < 4:  # Skip short identifiers
            continue
        if ident not in file_change.content:
            return True

    return False


def _extract_identifiers(text: str) -> list[str]:
    """Extract potential code identifiers from text.

    Only extracts identifiers that look like code (camelCase, snake_case, PascalCase).
    Filters out common English words and Chinese characters.
    """
    # Match camelCase, snake_case, PascalCase identifiers
    # Must have at least one uppercase or underscore to be "code-like"
    pattern = r'\b[a-z_][a-zA-Z0-9_]*[A-Z][a-zA-Z0-9_]*\b'  # camelCase/PascalCase
    pattern2 = r'\b[a-zA-Z_]+_[a-zA-Z0-9_]+\b'  # snake_case
    identifiers = re.findall(pattern, text) + re.findall(pattern2, text)

    # Also match single capitalized words (PascalCase like ClassName)
    pattern3 = r'\b[A-Z][a-zA-Z0-9]{2,}\b'
    identifiers += re.findall(pattern3, text)

    # Filter out common English words and acronyms
    stop_words = {
        "The", "This", "That", "These", "Those", "When", "Where", "How",
        "What", "Which", "Who", "Whom", "Why", "All", "Each", "Every",
        "Both", "Few", "More", "Most", "Other", "Some", "Such", "Than",
        "Too", "Very", "Just", "About", "Above", "After", "Again", "Also",
        "Any", "Because", "Before", "Between", "During", "Here", "There",
        "Through", "Under", "Down", "Out", "Off", "Over", "Own", "Same",
        "Into", "Only", "New", "Code", "File", "Line", "Function",
        "Method", "Class", "Variable", "Value", "Return", "Check",
        "Error", "Issue", "Problem", "Bug", "Test", "May", "Might",
        "Could", "Would", "Should", "Will", "Can",
        # Common acronyms that are not code symbols
        "OWASP", "CWE", "CVE", "NPE", "NPE", "SQL", "XSS", "CSRF",
        "HTTP", "HTTPS", "API", "URL", "URI", "JSON", "XML", "HTML",
        "CSS", "JS", "TS", "SQL", "NoSQL", "REST", "GraphQL", "GRPC",
    }

    return [i for i in identifiers if i not in stop_words]


def _parse_added_lines(patch: str) -> set[int]:
    """Parse line numbers of added lines from a diff patch."""
    added = set()
    current_line = 0

    for line in patch.split("\n"):
        # Match @@ -a,b +c,d @@ header
        hunk_match = re.match(r'^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@', line)
        if hunk_match:
            current_line = int(hunk_match.group(1))
            continue

        if line.startswith("+") and not line.startswith("+++"):
            added.add(current_line)
            current_line += 1
        elif line.startswith("-") and not line.startswith("---"):
            # Removed lines don't increment the new line counter
            pass
        else:
            current_line += 1

    return added


def _parse_removed_lines(patch: str) -> set[int]:
    """Parse line numbers of removed lines from a diff patch."""
    removed = set()
    current_old_line = 0

    for line in patch.split("\n"):
        hunk_match = re.match(r'^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@', line)
        if hunk_match:
            current_old_line = int(hunk_match.group(1))
            continue

        if line.startswith("-") and not line.startswith("---"):
            removed.add(current_old_line)
            current_old_line += 1
        elif line.startswith("+") and not line.startswith("+++"):
            pass
        else:
            current_old_line += 1

    return removed
