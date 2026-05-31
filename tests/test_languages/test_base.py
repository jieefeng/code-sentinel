"""Tests for LanguageAnalyzer base class."""

import pytest
from src.languages.base import LanguageAnalyzer, CodeSlice


def test_code_slice_creation():
    """Test CodeSlice dataclass creation."""
    slice = CodeSlice(
        file="test.py",
        function_name="test_func",
        function_code="def test_func(): pass",
        start_line=1,
        end_line=1,
        token_count=10,
        language="python",
    )
    assert slice.file == "test.py"
    assert slice.function_name == "test_func"
    assert slice.language == "python"


def test_language_analyzer_supports_file():
    """Test supports_file class method."""

    class TestAnalyzer(LanguageAnalyzer):
        LANGUAGE_NAME = "test"
        FILE_EXTENSIONS = [".test", ".tst"]

        def extract_changed_lines(self, patch):
            return []

        def find_function_at_line(self, tree, line):
            return (0, 0, "")

        def slice_file(self, filename, content, patch):
            return []

    assert TestAnalyzer.supports_file("file.test") is True
    assert TestAnalyzer.supports_file("file.tst") is True
    assert TestAnalyzer.supports_file("file.py") is False
    assert TestAnalyzer.supports_file("file.java") is False


def test_language_analyzer_is_abstract():
    """Test that LanguageAnalyzer cannot be instantiated directly."""
    with pytest.raises(TypeError):
        LanguageAnalyzer()


def test_module_level_slices():
    """Test _module_level_slices extracts module-level context."""

    class TestAnalyzer(LanguageAnalyzer):
        LANGUAGE_NAME = "test"
        FILE_EXTENSIONS = [".test"]

        def find_function_at_line(self, tree, line):
            return (0, 0, "")

        def slice_file(self, filename, content, patch):
            return []

    analyzer = TestAnalyzer()
    lines = ["import os", "import sys", "", "def foo():", "    pass"]

    # Single contiguous range
    slices = analyzer._module_level_slices([0, 1], "test.py", lines)
    assert len(slices) == 1
    assert slices[0].function_name == "<module>"
    assert slices[0].file == "test.py"
    assert slices[0].language == "test"
    assert slices[0].start_line >= 1  # 1-indexed
    assert slices[0].end_line >= slices[0].start_line


def test_module_level_slices_empty():
    """Test _module_level_slices with no changed lines."""

    class TestAnalyzer(LanguageAnalyzer):
        LANGUAGE_NAME = "test"
        FILE_EXTENSIONS = [".test"]

        def find_function_at_line(self, tree, line):
            return (0, 0, "")

        def slice_file(self, filename, content, patch):
            return []

    analyzer = TestAnalyzer()
    assert analyzer._module_level_slices([], "test.py", ["line1"]) == []
