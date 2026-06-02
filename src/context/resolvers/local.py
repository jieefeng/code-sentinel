"""Local filesystem resolver."""

import logging
import os
from typing import Optional

from ..resolver import FileContentResolver

logger = logging.getLogger(__name__)


class LocalFSResolver(FileContentResolver):
    """Resolve file content from the local filesystem."""

    def __init__(self, repo_path: str):
        """Initialize with the repository root path.

        Args:
            repo_path: Absolute path to the repository root.
        """
        self.repo_path = repo_path

    def get_content(self, file_path: str) -> Optional[str]:
        """Read file content from the local filesystem.

        Args:
            file_path: Relative path from repo root.

        Returns:
            File content as string, or None if file not found.
        """
        full_path = os.path.join(self.repo_path, file_path)
        try:
            with open(full_path, "r", encoding="utf-8") as f:
                return f.read()
        except (FileNotFoundError, PermissionError, UnicodeDecodeError) as e:
            logger.debug(f"Could not read {full_path}: {e}")
            return None
