"""GitHub API client for fetching PR data."""

import re
from typing import Optional

import requests

from .models import PRInfo, FileChange
from .languages.registry import LanguageRegistry


class GitHubClient:
    """Client for interacting with GitHub API."""

    BASE_URL = "https://api.github.com"

    def __init__(self, token: Optional[str] = None, language_registry: Optional[LanguageRegistry] = None):
        """Initialize GitHub client.

        Args:
            token: GitHub personal access token for authentication.
            language_registry: LanguageRegistry instance for file filtering.
        """
        self.session = requests.Session()
        if token:
            self.session.headers["Authorization"] = f"token {token}"
        self.session.headers["Accept"] = "application/vnd.github.v3+json"

        # Use language registry for file filtering
        self.language_registry = language_registry or LanguageRegistry()

    def parse_pr_url(self, pr_url: str) -> tuple[str, str, int]:
        """Parse GitHub PR URL to extract owner, repo, and PR number.

        Args:
            pr_url: GitHub PR URL (e.g., https://github.com/owner/repo/pull/123)

        Returns:
            Tuple of (owner, repo, pr_number)

        Raises:
            ValueError: If URL format is invalid.
        """
        pattern = r"github\.com/([^/]+)/([^/]+)/pull/(\d+)"
        match = re.search(pattern, pr_url)
        if not match:
            raise ValueError(f"Invalid GitHub PR URL: {pr_url}")
        return match.group(1), match.group(2), int(match.group(3))

    def get_pr_info(self, owner: str, repo: str, pr_number: int) -> PRInfo:
        """Fetch PR metadata from GitHub.

        Args:
            owner: Repository owner.
            repo: Repository name.
            pr_number: Pull request number.

        Returns:
            PRInfo object with PR metadata.
        """
        url = f"{self.BASE_URL}/repos/{owner}/{repo}/pulls/{pr_number}"
        response = self.session.get(url)
        response.raise_for_status()
        data = response.json()

        return PRInfo(
            owner=owner,
            repo=repo,
            number=pr_number,
            title=data["title"],
            description=data.get("body", "") or "",
        )

    def get_pr_files(self, owner: str, repo: str, pr_number: int) -> list[FileChange]:
        """Fetch file changes for a PR.

        Args:
            owner: Repository owner.
            repo: Repository name.
            pr_number: Pull request number.

        Returns:
            List of FileChange objects for supported files.
        """
        url = f"{self.BASE_URL}/repos/{owner}/{repo}/pulls/{pr_number}/files"
        response = self.session.get(url)
        response.raise_for_status()
        files_data = response.json()

        changes = []
        for file_data in files_data:
            filename = file_data["filename"]

            # Use language registry to check if file is supported
            if not self.language_registry.is_supported_file(filename):
                continue

            # Get language type from registry
            analyzer = self.language_registry.get_analyzer_for_file(filename)
            language = analyzer.LANGUAGE_NAME if analyzer else None

            change = FileChange(
                filename=filename,
                status=file_data["status"],
                patch=file_data.get("patch", ""),
                content=None,
                language=language,
            )
            changes.append(change)

        return changes

    def get_file_content(self, owner: str, repo: str, path: str, ref: str) -> str:
        """Fetch file content from GitHub.

        Args:
            owner: Repository owner.
            repo: Repository name.
            path: File path in the repository.
            ref: Git reference (branch, commit SHA).

        Returns:
            File content as string.
        """
        url = f"{self.BASE_URL}/repos/{owner}/{repo}/contents/{path}"
        params = {"ref": ref}
        response = self.session.get(url, params=params)
        response.raise_for_status()
        data = response.json()

        import base64
        content = base64.b64decode(data["content"]).decode("utf-8")
        return content

    def get_pr_head_sha(self, owner: str, repo: str, pr_number: int) -> str:
        """Get the HEAD commit SHA of a PR.

        Args:
            owner: Repository owner.
            repo: Repository name.
            pr_number: Pull request number.

        Returns:
            HEAD commit SHA.
        """
        url = f"{self.BASE_URL}/repos/{owner}/{repo}/pulls/{pr_number}"
        response = self.session.get(url)
        response.raise_for_status()
        data = response.json()
        return data["head"]["sha"]
