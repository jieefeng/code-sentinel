"""Tests for context slicer."""

from src.context_slicer import JavaContextSlicer, ContextSlice
from src.models import FileChange


def test_extract_changed_lines():
    """Test extraction of changed lines from patch."""
    slicer = JavaContextSlicer()

    patch = """@@ -10, +10, +13 @@
     public void method() {
-        int x = 1;
+        int x = 2;
+        int y = 3;
     }"""

    lines = slicer.extract_changed_lines(patch)
    assert 10 in lines
    assert 11 in lines


def test_find_method_at_line():
    """Test finding method at specific line."""
    slicer = JavaContextSlicer()

    code = """
public class Test {
    public void method1() {
        int x = 1;
    }

    public void method2() {
        int y = 2;
    }
}"""

    tree = slicer.parser.parse(bytes(code, "utf-8"))

    # Line 3 (0-indexed) is in method1
    start, end, name = slicer.find_method_at_line(tree, 3)
    assert name == "method1"

    # Line 7 (0-indexed) is in method2
    start, end, name = slicer.find_method_at_line(tree, 7)
    assert name == "method2"


def test_slice_file():
    """Test file slicing with context."""
    slicer = JavaContextSlicer()

    change = FileChange(
        filename="Test.java",
        status="modified",
        patch="@@ -3, +3 @@\n-        int x = 1;\n+        int x = 2;",
    )

    content = """
public class Test {
    public void method1() {
        int x = 1;
    }

    public void method2() {
        int y = 2;
    }
}"""

    slices = slicer.slice_file(change, content)
    assert len(slices) > 0
    assert slices[0].method_name == "method1"
    assert slices[0].file == "Test.java"
