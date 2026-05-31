"""Language registry for managing language analyzers."""

from typing import Optional

from .base import LanguageAnalyzer
from .java import JavaAnalyzer
from .python import PythonAnalyzer
from .typescript import TypeScriptAnalyzer, JavaScriptAnalyzer


class LanguageRegistry:
    """Registry for managing language analyzers."""

    def __init__(self):
        """Initialize the language registry."""
        self._analyzers: dict[str, LanguageAnalyzer] = {}
        self._extension_map: dict[str, str] = {}  # extension -> language name

        # Register built-in analyzers
        self.register(JavaAnalyzer())
        self.register(PythonAnalyzer())
        self.register(TypeScriptAnalyzer())
        self.register(JavaScriptAnalyzer())

    def register(self, analyzer: LanguageAnalyzer) -> None:
        """Register a language analyzer.

        Args:
            analyzer: LanguageAnalyzer instance to register.
        """
        language_name = analyzer.LANGUAGE_NAME
        self._analyzers[language_name] = analyzer

        # Map file extensions to language name
        for ext in analyzer.FILE_EXTENSIONS:
            self._extension_map[ext] = language_name

    def get_analyzer(self, language: str) -> Optional[LanguageAnalyzer]:
        """Get analyzer for a specific language.

        Args:
            language: Language name (e.g., "python", "java").

        Returns:
            LanguageAnalyzer instance or None if not found.
        """
        return self._analyzers.get(language)

    def get_analyzer_for_file(self, filename: str) -> Optional[LanguageAnalyzer]:
        """Get analyzer for a specific file.

        Args:
            filename: File name to analyze.

        Returns:
            LanguageAnalyzer instance or None if not supported.
        """
        # Extract file extension
        if "." not in filename:
            return None

        ext = "." + filename.rsplit(".", 1)[1].lower()
        language = self._extension_map.get(ext)

        if language:
            return self._analyzers.get(language)

        return None

    def get_supported_languages(self) -> list[str]:
        """Get list of supported languages.

        Returns:
            List of supported language names.
        """
        return list(self._analyzers.keys())

    def get_supported_extensions(self) -> list[str]:
        """Get list of supported file extensions.

        Returns:
            List of supported file extensions.
        """
        return list(self._extension_map.keys())

    def is_supported_file(self, filename: str) -> bool:
        """Check if a file is supported.

        Args:
            filename: File name to check.

        Returns:
            True if the file is supported.
        """
        return self.get_analyzer_for_file(filename) is not None
