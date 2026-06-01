"""Context provider interface and data models."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..models import FileChange
    from .resolver import FileContentResolver


class ContextKind(Enum):
    """Context type for priority ordering and prompt assembly."""

    DIFF_SLICE = "diff_slice"
    CALL_CHAIN = "call_chain"
    PR_INTENT = "pr_intent"


@dataclass
class ContextPiece:
    """A single piece of context for LLM review."""

    kind: ContextKind
    source: str
    content: str
    token_count: int
    priority: int = 0
    metadata: dict = field(default_factory=dict)


class ContextProvider(ABC):
    """Abstract base class for context providers."""

    @abstractmethod
    def provide(
        self,
        changes: list["FileChange"],
        repo_path: str,
        **kwargs,
    ) -> list[ContextPiece]:
        """Provide context pieces for the given changes.

        Args:
            changes: List of file changes from the PR.
            repo_path: Repository root path or identifier.
            **kwargs: Additional parameters (e.g., github_client, pr_info).

        Returns:
            List of ContextPiece objects.
        """
        pass
