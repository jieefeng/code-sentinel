"""GitHub Review API commenter for posting inline comments on PRs."""

import re
from dataclasses import dataclass
from typing import Optional

import requests

from .models import Issue, ReviewResult, Severity
from .confidence import ScoreResult


@dataclass
class ReviewComment:
    """A single comment to post on a PR."""
    path: str
    position: int  # Diff position (not absolute line number)
    body: str


# Severity emoji mapping
SEVERITY_EMOJI = {
    Severity.HIGH: "🔴",
    Severity.MEDIUM: "🟡",
    Severity.LOW: "🔵",
    Severity.INFO: "ℹ️",
}


class GitHubCommenter:
    """Post review results as inline comments on GitHub PRs."""

    BASE_URL = "https://api.github.com"

    def __init__(self, token: str):
        """Initialize commenter with GitHub token.

        Args:
            token: GitHub personal access token or installation token.
        """
        self.session = requests.Session()
        self.session.headers["Authorization"] = f"token {token}"
        self.session.headers["Accept"] = "application/vnd.github.v3+json"

    def submit_review(
        self,
        owner: str,
        repo: str,
        pr_number: int,
        review_result: ReviewResult,
        scores: dict[str, ScoreResult],
        commit_id: Optional[str] = None,
    ) -> dict:
        """Submit a review with inline comments to a GitHub PR.

        Args:
            owner: Repository owner.
            repo: Repository name.
            pr_number: Pull request number.
            review_result: The review result containing issues.
            scores: Dict mapping issue ID to ScoreResult.
            commit_id: Optional commit SHA to anchor the review.

        Returns:
            GitHub API response dict.
        """
        if not review_result.issues:
            return {"status": "no_issues"}

        # Build comments for each issue
        comments = []
        for issue in review_result.issues:
            score_result = scores.get(issue.id)
            comment_body = self._format_comment_body(issue, score_result)

            # Calculate diff position from patch
            position = self._calculate_diff_position(issue)
            if position is not None:
                comments.append({
                    "path": issue.location.file,
                    "position": position,
                    "body": comment_body,
                })

        if not comments:
            return {"status": "no_valid_comments"}

        # GitHub API limits 50 comments per review
        batches = [comments[i:i+50] for i in range(0, len(comments), 50)]

        results = []
        for batch in batches:
            payload = {
                "body": self._format_summary(review_result, len(batch)),
                "event": "COMMENT",
                "comments": batch,
            }
            if commit_id:
                payload["commit_id"] = commit_id

            response = self.session.post(
                f"{self.BASE_URL}/repos/{owner}/{repo}/pulls/{pr_number}/reviews",
                json=payload,
            )
            response.raise_for_status()
            results.append(response.json())

        return {"status": "submitted", "reviews": results}

    def _format_comment_body(self, issue: Issue, score_result: Optional[ScoreResult]) -> str:
        """Format a single issue as a Markdown comment.

        Args:
            issue: The issue to format.
            score_result: Optional score result for the issue.

        Returns:
            Formatted Markdown string.
        """
        emoji = SEVERITY_EMOJI.get(issue.severity, "ℹ️")
        severity = issue.severity

        # Build comment body
        lines = [
            f"{emoji} **{severity}**",
            "",
            f"**{issue.title}**",
            "",
            issue.description,
        ]

        # Add code snippet if available
        if issue.code_snippet:
            lines.extend([
                "",
                "**代码:**",
                f"```python",
                issue.code_snippet,
                "```",
            ])

        # Add suggestion if available
        if issue.suggestion:
            lines.extend([
                "",
                "**建议修复:**",
                issue.suggestion,
            ])

        # Add confidence score if available
        if score_result:
            lines.extend([
                "",
                f"置信度: {score_result.score}/100",
            ])
            if score_result.reasons:
                lines.append("<details>")
                lines.append("<summary>评分依据</summary>")
                lines.append("")
                for reason in score_result.reasons:
                    lines.append(f"- {reason}")
                lines.append("")
                lines.append("</details>")

        return "\n".join(lines)

    def _format_summary(self, review_result: ReviewResult, comment_count: int) -> str:
        """Format the review summary.

        Args:
            review_result: The review result.
            comment_count: Number of comments in this review.

        Returns:
            Formatted summary string.
        """
        lines = [
            "## 🤖 Code Sentinel 审查报告",
            "",
            review_result.summary,
            "",
            f"共发现 {len(review_result.issues)} 个问题，发布 {comment_count} 条评论。",
        ]
        return "\n".join(lines)

    def _calculate_diff_position(self, issue: Issue) -> Optional[int]:
        """Calculate the diff position for a line number.

        GitHub Review API uses position (offset within the diff) not absolute line numbers.
        This is a simplified version - in production, you'd parse the actual patch.

        Args:
            issue: The issue with location information.

        Returns:
            Diff position or None if cannot be determined.
        """
        # For MVP, we use a simplified approach:
        # If the issue has a diff_hunk, try to find the line within it
        if not issue.diff_hunk:
            return None

        # Parse the diff hunk to find the position
        position = 0
        current_line = 0

        for line in issue.diff_hunk.split("\n"):
            # Match @@ -a,b +c,d @@ header
            hunk_match = re.match(r'^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@', line)
            if hunk_match:
                current_line = int(hunk_match.group(1))
                continue

            if line.startswith("+") and not line.startswith("+++"):
                if current_line == issue.location.start_line:
                    return position
                current_line += 1
                position += 1
            elif line.startswith("-") and not line.startswith("---"):
                # Removed lines don't increment the new line counter
                position += 1
            else:
                if current_line == issue.location.start_line:
                    return position
                current_line += 1
                position += 1

        # If we couldn't find the exact position, return a position based on line number
        # This is a fallback - may not be perfectly accurate
        return max(1, issue.location.start_line)
