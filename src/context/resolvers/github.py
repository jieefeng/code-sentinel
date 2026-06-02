"""GitHub API file content resolver."""

import base64
import logging
from typing import Optional

from ..resolver import FileContentResolver

logger = logging.getLogger(__name__)


class GitHubAPIResolver(FileContentResolver):
    """Resolve file content from GitHub API."""

    def __init__(self, github_client, owner: str, repo: str, ref: str):
        """Initialize with GitHub client and repo info.

        Args:
            github_client: GitHubClient instance with session.
            owner: Repository owner.
            repo: Repository name.
            ref: Git reference (branch, SHA).
        """
        self.github_client = github_client
        self.owner = owner
        self.repo = repo
        self.ref = ref

    def get_content(self, file_path: str) -> Optional[str]:
        """Fetch file content from GitHub API.

        Args:
            file_path: Path relative to repo root.

        Returns:
            File content as string, or None if not found.
        """
        url = f"{self.github_client.BASE_URL}/repos/{self.owner}/{self.repo}/contents/{file_path}"
        params = {"ref": self.ref}
        try:
            response = self.github_client.session.get(url, params=params)
            response.raise_for_status()
            data = response.json()
            return base64.b64decode(data["content"]).decode("utf-8")
        except Exception as e:
            logger.debug(f"Could not fetch {file_path} from GitHub: {e}")
            return None
