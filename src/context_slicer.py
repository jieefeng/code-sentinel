"""Context slicer using language-specific analyzers."""

from dataclasses import dataclass
from typing import Optional

from .models import FileChange
from .languages.base import CodeSlice
from .languages.registry import LanguageRegistry


@dataclass
class ContextSlice:
    """Backward-compatible alias for CodeSlice.

    Preserves the old field names (method_name, method_code) used by
    llm_analyzer.py and test_llm_analyzer.py.  New code should use
    CodeSlice from languages.base instead.
    """
    file: str
    method_name: str
    method_code: str
    start_line: int
    end_line: int
    token_count: int
    language: str = "java"

    def to_code_slice(self) -> CodeSlice:
        """Convert to a CodeSlice instance."""
        return CodeSlice(
            file=self.file,
            function_name=self.method_name,
            function_code=self.method_code,
            start_line=self.start_line,
            end_line=self.end_line,
            token_count=self.token_count,
            language=self.language,
        )


class JavaContextSlicer:
    """Deprecated: use ContextSlicer with LanguageRegistry instead.

    This wrapper keeps cli.py and test_integration.py working until they
    are migrated to the new ContextSlicer API.
    """

    def __init__(self):
        from .languages.java import JavaAnalyzer
        self._analyzer = JavaAnalyzer()

    def slice_file(self, change: FileChange, content: str) -> list[ContextSlice]:
        """Slice a Java file using the JavaAnalyzer.

        Args:
            change: FileChange with patch info.
            content: Full file content.

        Returns:
            List of ContextSlice (backward-compatible) objects.
        """
        if not content or not change.patch:
            return []
        code_slices = self._analyzer.slice_file(change.filename, content, change.patch)
        return [
            ContextSlice(
                file=cs.file,
                method_name=cs.function_name,
                method_code=cs.function_code,
                start_line=cs.start_line,
                end_line=cs.end_line,
                token_count=cs.token_count,
                language=cs.language,
            )
            for cs in code_slices
        ]


class ContextSlicer:
    """Extract code context using language-specific analyzers."""

    def __init__(self, language_registry: Optional[LanguageRegistry] = None):
        """Initialize the context slicer.

        Args:
            language_registry: LanguageRegistry instance for language detection.
                If None, a default LanguageRegistry is created.
        """
        self.language_registry = language_registry or LanguageRegistry()

    def slice_file(self, change: FileChange) -> list[CodeSlice]:
        """Extract context slices for a file based on its changes.

        Args:
            change: FileChange object with patch information.

        Returns:
            List of CodeSlice objects.
        """
        if not change.content or not change.patch:
            return []

        # Get analyzer for the file
        analyzer = self.language_registry.get_analyzer_for_file(change.filename)
        if not analyzer:
            return []

        # Use analyzer to extract code slices
        return analyzer.slice_file(change.filename, change.content, change.patch)

    def slice_files(self, changes: list[FileChange]) -> list[CodeSlice]:
        """Extract context slices for multiple files.

        Args:
            changes: List of FileChange objects.

        Returns:
            List of CodeSlice objects from all files.
        """
        all_slices: list[CodeSlice] = []
        for change in changes:
            slices = self.slice_file(change)
            all_slices.extend(slices)
        return all_slices
