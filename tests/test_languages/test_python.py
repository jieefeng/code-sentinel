"""Tests for Python language analyzer."""

import pytest
from src.languages.python import PythonAnalyzer


@pytest.fixture
def analyzer():
    """Create PythonAnalyzer instance."""
    return PythonAnalyzer()


def test_language_name(analyzer):
    """Test language name."""
    assert analyzer.LANGUAGE_NAME == "python"


def test_file_extensions(analyzer):
    """Test file extensions."""
    assert ".py" in analyzer.FILE_EXTENSIONS
    assert ".pyw" in analyzer.FILE_EXTENSIONS


def test_supports_file(analyzer):
    """Test file support detection."""
    assert analyzer.supports_file("main.py") is True
    assert analyzer.supports_file("main.pyw") is True
    assert analyzer.supports_file("main.java") is False
    assert analyzer.supports_file("main.ts") is False


def test_extract_changed_lines(analyzer):
    """Test extracting changed lines from patch."""
    patch = """@@ -1,5 +1,6 @@
 import os
+import sys

 def main():
     print("hello")"""

    lines = analyzer.extract_changed_lines(patch)
    assert 1 in lines  # Line 1 was added (0-indexed)


def test_extract_changed_lines_multiple_hunks(analyzer):
    """Test extracting changed lines from patch with multiple hunks."""
    patch = """@@ -1,3 +1,4 @@
+import sys
 import os

 def main():
@@ -10,3 +11,4 @@
     def method1(self):
+        # added comment
         pass"""

    lines = analyzer.extract_changed_lines(patch)
    assert 0 in lines  # First hunk
    assert 11 in lines  # Second hunk


def test_find_function_at_line(analyzer):
    """Test finding function at specific line."""
    code = """
def function1():
    print("function1")

def function2():
    print("function2")
"""
    tree = analyzer.parser.parse(bytes(code, "utf-8"))

    # Line 2 (0-indexed) is inside function1
    start, end, name = analyzer.find_function_at_line(tree, 2)
    assert name == "function1"

    # Line 5 (0-indexed) is inside function2
    start, end, name = analyzer.find_function_at_line(tree, 5)
    assert name == "function2"


def test_find_function_at_line_not_in_function(analyzer):
    """Test finding function when line is not in any function."""
    code = """
# This is a comment

def function1():
    print("function1")
"""
    tree = analyzer.parser.parse(bytes(code, "utf-8"))

    # Line 1 (0-indexed) is a comment, not in any function
    start, end, name = analyzer.find_function_at_line(tree, 1)
    assert name == ""


def test_find_method_at_line_in_class(analyzer):
    """Test finding method inside a class."""
    code = """
class MyClass:
    def method1(self):
        print("method1")

    def method2(self):
        print("method2")
"""
    tree = analyzer.parser.parse(bytes(code, "utf-8"))

    # Line 3 (0-indexed) is inside method1
    start, end, name = analyzer.find_function_at_line(tree, 3)
    assert name == "method1"

    # Line 6 (0-indexed) is inside method2
    start, end, name = analyzer.find_function_at_line(tree, 6)
    assert name == "method2"


def test_slice_file(analyzer):
    """Test slicing a Python file."""
    code = """
def function1():
    print("function1")

def function2():
    print("function2")
"""
    patch = """@@ -2,1 +2,2 @@
     print("function1")
+    # added comment"""

    slices = analyzer.slice_file("main.py", code, patch)
    assert len(slices) == 1
    assert slices[0].function_name == "function1"
    assert slices[0].language == "python"


def test_slice_file_empty_content(analyzer):
    """Test slicing with empty content."""
    slices = analyzer.slice_file("main.py", "", "@@ -1,0 +1,1 @@\n+new line")
    assert slices == []


def test_slice_file_empty_patch(analyzer):
    """Test slicing with empty patch."""
    code = "def function1(): pass"
    slices = analyzer.slice_file("main.py", code, "")
    assert slices == []


def test_slice_file_no_changes_in_functions(analyzer):
    """Test slicing when changes are not in functions (module-level fallback)."""
    code = """
# This is a comment

def function1():
    print("function1")
"""
    patch = """@@ -1,1 +1,2 @@
 # This is a comment
+# Another comment"""

    slices = analyzer.slice_file("main.py", code, patch)
    assert len(slices) == 1
    assert slices[0].function_name == "<module>"
    assert slices[0].language == "python"


def test_slice_file_module_level_imports(analyzer):
    """Test module-level import changes produce slices."""
    code = """
import os
import sys

def hello():
    print("hello")
"""
    patch = """@@ -1,2 +1,3 @@
 import os
 import sys
+import json"""

    slices = analyzer.slice_file("main.py", code, patch)
    assert len(slices) >= 1
    assert any(s.function_name == "<module>" for s in slices)


def test_slice_file_module_level_decorator(analyzer):
    """Test module-level decorator changes produce slices."""
    code = """
import click

@click.command()
@click.option("--name", default="world")
def hello(name):
    click.echo(f"hello {name}")
"""
    patch = """@@ -3,2 +3,3 @@
 @click.command()
+@click.option("--verbose", is_flag=True)
 @click.option("--name", default="world")"""

    slices = analyzer.slice_file("main.py", code, patch)
    assert len(slices) >= 1
    assert any(s.function_name == "<module>" for s in slices)


def test_slice_file_token_budget(analyzer):
    """Test that token budget is respected."""
    # Create a large function
    large_function = "def large_function():\n"
    for i in range(1000):
        large_function += f"    print(\"line {i}\")\n"

    code = f"""
{large_function}
"""
    patch = """@@ -2,1 +2,2 @@
     print("line 0")
+    # added comment"""

    slices = analyzer.slice_file("main.py", code, patch)
    # Should be empty because the function is too large
    assert len(slices) == 0
