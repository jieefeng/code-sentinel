"""File content resolver interface."""

from abc import ABC, abstractmethod
from typing import Optional


class FileContentResolver(ABC):
    """Abstract interface for retrieving file content."""

    @abstractmethod
    def get_content(self, file_path: str) -> Optional[str]:
        """Get the content of a file.

        Args:
            file_path: Path to the file (relative to repo root).

        Returns:
            File content as string, or None if not found.
        """
        pass
