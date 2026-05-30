"""Tests for context slicer."""

import pytest
from unittest.mock import Mock
from src.context_slicer import ContextSlicer
from src.models import FileChange
from src.languages.registry import LanguageRegistry
from src.languages.base import CodeSlice


@pytest.fixture
def mock_registry():
    """Create mock language registry."""
    registry = Mock(spec=LanguageRegistry)
    return registry


@pytest.fixture
def slicer(mock_registry):
    """Create ContextSlicer instance with mock registry."""
    return ContextSlicer(language_registry=mock_registry)


def test_slice_file_with_supported_language(slicer, mock_registry):
    """Test slicing file with supported language."""
    # Mock analyzer
    mock_analyzer = Mock()
    mock_analyzer.slice_file.return_value = [
        CodeSlice(
            file="main.py",
            function_name="test_func",
            function_code="def test_func(): pass",
            start_line=1,
            end_line=1,
            token_count=10,
            language="python",
        )
    ]
    mock_registry.get_analyzer_for_file.return_value = mock_analyzer

    # Create file change
    change = FileChange(
        filename="main.py",
        status="modified",
        patch="@@ -1,1 +1,2 @@\n+new line",
        content="def test_func(): pass",
        language="python",
    )

    slices = slicer.slice_file(change)
    assert len(slices) == 1
    assert slices[0].function_name == "test_func"
    mock_analyzer.slice_file.assert_called_once_with("main.py", "def test_func(): pass", "@@ -1,1 +1,2 @@\n+new line")


def test_slice_file_with_unsupported_language(slicer, mock_registry):
    """Test slicing file with unsupported language."""
    mock_registry.get_analyzer_for_file.return_value = None

    change = FileChange(
        filename="main.go",
        status="modified",
        patch="@@ -1,1 +1,2 @@\n+new line",
        content="package main",
        language="go",
    )

    slices = slicer.slice_file(change)
    assert slices == []


def test_slice_file_empty_content(slicer, mock_registry):
    """Test slicing file with empty content."""
    change = FileChange(
        filename="main.py",
        status="modified",
        patch="@@ -1,1 +1,2 @@\n+new line",
        content="",
        language="python",
    )

    slices = slicer.slice_file(change)
    assert slices == []


def test_slice_file_empty_patch(slicer, mock_registry):
    """Test slicing file with empty patch."""
    change = FileChange(
        filename="main.py",
        status="modified",
        patch="",
        content="def test_func(): pass",
        language="python",
    )

    slices = slicer.slice_file(change)
    assert slices == []


def test_slice_files_multiple_files(slicer, mock_registry):
    """Test slicing multiple files."""
    # Mock analyzer
    mock_analyzer = Mock()
    mock_analyzer.slice_file.return_value = [
        CodeSlice(
            file="main.py",
            function_name="test_func",
            function_code="def test_func(): pass",
            start_line=1,
            end_line=1,
            token_count=10,
            language="python",
        )
    ]
    mock_registry.get_analyzer_for_file.return_value = mock_analyzer

    # Create file changes
    changes = [
        FileChange(
            filename="main.py",
            status="modified",
            patch="@@ -1,1 +1,2 @@\n+new line",
            content="def test_func(): pass",
            language="python",
        ),
        FileChange(
            filename="utils.py",
            status="modified",
            patch="@@ -1,1 +1,2 @@\n+new line",
            content="def helper(): pass",
            language="python",
        ),
    ]

    slices = slicer.slice_files(changes)
    assert len(slices) == 2
    assert mock_analyzer.slice_file.call_count == 2


def test_slice_files_mixed_languages(slicer, mock_registry):
    """Test slicing files with mixed languages."""
    # Mock analyzers
    python_analyzer = Mock()
    python_analyzer.slice_file.return_value = [
        CodeSlice(
            file="main.py",
            function_name="test_func",
            function_code="def test_func(): pass",
            start_line=1,
            end_line=1,
            token_count=10,
            language="python",
        )
    ]

    java_analyzer = Mock()
    java_analyzer.slice_file.return_value = [
        CodeSlice(
            file="Main.java",
            function_name="testMethod",
            function_code="public void testMethod() {}",
            start_line=1,
            end_line=1,
            token_count=15,
            language="java",
        )
    ]

    def mock_get_analyzer(filename):
        if filename.endswith(".py"):
            return python_analyzer
        elif filename.endswith(".java"):
            return java_analyzer
        return None

    mock_registry.get_analyzer_for_file.side_effect = mock_get_analyzer

    # Create file changes
    changes = [
        FileChange(
            filename="main.py",
            status="modified",
            patch="@@ -1,1 +1,2 @@\n+new line",
            content="def test_func(): pass",
            language="python",
        ),
        FileChange(
            filename="Main.java",
            status="modified",
            patch="@@ -1,1 +1,2 @@\n+new line",
            content="public void testMethod() {}",
            language="java",
        ),
    ]

    slices = slicer.slice_files(changes)
    assert len(slices) == 2
    assert slices[0].language == "python"
    assert slices[1].language == "java"


def test_slice_file_integration():
    """Integration test: ContextSlicer + LanguageRegistry + JavaAnalyzer."""
    slicer = ContextSlicer()  # Uses real LanguageRegistry

    code = """
public class Main {
    public void method1() {
        System.out.println("method1");
    }
}
"""
    patch = """@@ -3,1 +3,2 @@
     public void method1() {
+        // added comment
         System.out.println("method1");"""

    change = FileChange(
        filename="Main.java",
        status="modified",
        patch=patch,
        content=code,
        language="java",
    )

    slices = slicer.slice_file(change)
    assert len(slices) == 1
    assert slices[0].function_name == "method1"
    assert slices[0].language == "java"
