"""Tests for Java language analyzer."""

import pytest
from src.languages.java import JavaAnalyzer


@pytest.fixture
def analyzer():
    """Create JavaAnalyzer instance."""
    return JavaAnalyzer()


def test_language_name(analyzer):
    """Test language name."""
    assert analyzer.LANGUAGE_NAME == "java"


def test_file_extensions(analyzer):
    """Test file extensions."""
    assert ".java" in analyzer.FILE_EXTENSIONS


def test_supports_file(analyzer):
    """Test file support detection."""
    assert analyzer.supports_file("Main.java") is True
    assert analyzer.supports_file("Main.py") is False
    assert analyzer.supports_file("Main.ts") is False


def test_extract_changed_lines(analyzer):
    """Test extracting changed lines from patch."""
    patch = """@@ -1,5 +1,6 @@
 import java.util.List;
+import java.util.ArrayList;

 public class Main {
     public static void main(String[] args) {"""

    lines = analyzer.extract_changed_lines(patch)
    assert 1 in lines  # Line 1 was added (0-indexed)


def test_extract_changed_lines_multiple_hunks(analyzer):
    """Test extracting changed lines from patch with multiple hunks."""
    patch = """@@ -1,3 +1,4 @@
+import java.util.ArrayList;
 import java.util.List;

 public class Main {
@@ -10,3 +11,4 @@
     public void method1() {
+        // added comment
     }
 }"""

    lines = analyzer.extract_changed_lines(patch)
    assert 0 in lines  # First hunk
    assert 11 in lines  # Second hunk


def test_find_function_at_line(analyzer):
    """Test finding method at specific line."""
    code = """
public class Main {
    public void method1() {
        System.out.println("method1");
    }

    public void method2() {
        System.out.println("method2");
    }
}
"""
    tree = analyzer.parser.parse(bytes(code, "utf-8"))

    # Line 3 (0-indexed) is inside method1
    start, end, name = analyzer.find_function_at_line(tree, 3)
    assert name == "method1"

    # Line 8 (0-indexed) is inside method2
    start, end, name = analyzer.find_function_at_line(tree, 8)
    assert name == "method2"


def test_find_function_at_line_not_in_method(analyzer):
    """Test finding method when line is not in any method."""
    code = """
public class Main {
    // This is a comment

    public void method1() {
        System.out.println("method1");
    }
}
"""
    tree = analyzer.parser.parse(bytes(code, "utf-8"))

    # Line 2 (0-indexed) is a comment, not in any method
    start, end, name = analyzer.find_function_at_line(tree, 2)
    assert name == ""


def test_slice_file(analyzer):
    """Test slicing a Java file."""
    code = """
public class Main {
    public void method1() {
        System.out.println("method1");
    }

    public void method2() {
        System.out.println("method2");
    }
}
"""
    patch = """@@ -3,1 +3,2 @@
     public void method1() {
+        // added comment
         System.out.println("method1");"""

    slices = analyzer.slice_file("Main.java", code, patch)
    assert len(slices) == 1
    assert slices[0].function_name == "method1"
    assert slices[0].language == "java"


def test_slice_file_empty_content(analyzer):
    """Test slicing with empty content."""
    slices = analyzer.slice_file("Main.java", "", "@@ -1,0 +1,1 @@\n+new line")
    assert slices == []


def test_slice_file_empty_patch(analyzer):
    """Test slicing with empty patch."""
    code = "public class Main {}"
    slices = analyzer.slice_file("Main.java", code, "")
    assert slices == []


def test_slice_file_no_changes_in_methods(analyzer):
    """Test slicing when changes are not in methods."""
    code = """
public class Main {
    // This is a comment

    public void method1() {
        System.out.println("method1");
    }
}
"""
    patch = """@@ -2,1 +2,2 @@
     // This is a comment
+    // Another comment"""

    slices = analyzer.slice_file("Main.java", code, patch)
    assert len(slices) == 1
    assert slices[0].function_name == "<module>"
    assert slices[0].language == "java"


def test_slice_file_token_budget(analyzer):
    """Test that token budget is respected."""
    # Create a large method
    large_method = "    public void largeMethod() {\n"
    for i in range(1000):
        large_method += f"        System.out.println(\"line {i}\");\n"
    large_method += "    }"

    code = f"""
public class Main {{
{large_method}
}}
"""
    patch = """@@ -3,1 +3,2 @@
         System.out.println("line 0");
+        // added comment"""

    slices = analyzer.slice_file("Main.java", code, patch)
    # Should be empty because the method is too large
    assert len(slices) == 0
