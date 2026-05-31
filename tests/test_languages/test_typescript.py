"""Tests for TypeScript/JavaScript language analyzer."""

import pytest
from src.languages.typescript import TypeScriptAnalyzer, JavaScriptAnalyzer


@pytest.fixture
def ts_analyzer():
    """Create TypeScriptAnalyzer instance."""
    return TypeScriptAnalyzer()


@pytest.fixture
def js_analyzer():
    """Create JavaScriptAnalyzer instance."""
    return JavaScriptAnalyzer()


# --- TypeScript Analyzer Tests ---

def test_typescript_language_name(ts_analyzer):
    """Test TypeScript language name."""
    assert ts_analyzer.LANGUAGE_NAME == "typescript"


def test_typescript_file_extensions(ts_analyzer):
    """Test TypeScript file extensions."""
    assert ".ts" in ts_analyzer.FILE_EXTENSIONS
    assert ".tsx" in ts_analyzer.FILE_EXTENSIONS


def test_typescript_supports_file(ts_analyzer):
    """Test TypeScript file support detection."""
    assert ts_analyzer.supports_file("main.ts") is True
    assert ts_analyzer.supports_file("main.tsx") is True
    # JavaScript extensions are handled by JavaScriptAnalyzer, not TypeScriptAnalyzer
    assert ts_analyzer.supports_file("main.js") is False
    assert ts_analyzer.supports_file("main.jsx") is False
    assert ts_analyzer.supports_file("main.mjs") is False
    assert ts_analyzer.supports_file("main.cjs") is False
    assert ts_analyzer.supports_file("main.py") is False
    assert ts_analyzer.supports_file("main.java") is False


def test_typescript_find_function_at_line(ts_analyzer):
    """Test finding function at specific line in TypeScript."""
    code = """
function function1() {
    console.log("function1");
}

function function2() {
    console.log("function2");
}
"""
    tree = ts_analyzer.parser.parse(bytes(code, "utf-8"))

    # Line 2 (0-indexed) is inside function1
    start, end, name = ts_analyzer.find_function_at_line(tree, 2)
    assert name == "function1"

    # Line 6 (0-indexed) is inside function2
    start, end, name = ts_analyzer.find_function_at_line(tree, 6)
    assert name == "function2"


def test_typescript_find_function_at_line_not_in_function(ts_analyzer):
    """Test finding function when line is not in any function."""
    code = """
// This is a comment

function function1() {
    console.log("function1");
}
"""
    tree = ts_analyzer.parser.parse(bytes(code, "utf-8"))

    # Line 1 (0-indexed) is a comment, not in any function
    start, end, name = ts_analyzer.find_function_at_line(tree, 1)
    assert name == ""


def test_typescript_find_method_at_line(ts_analyzer):
    """Test finding method inside a class in TypeScript."""
    code = """
class MyClass {
    method1() {
        console.log("method1");
    }

    method2() {
        console.log("method2");
    }
}
"""
    tree = ts_analyzer.parser.parse(bytes(code, "utf-8"))

    # Line 3 (0-indexed) is inside method1
    start, end, name = ts_analyzer.find_function_at_line(tree, 3)
    assert name == "method1"

    # Line 7 (0-indexed) is inside method2
    start, end, name = ts_analyzer.find_function_at_line(tree, 7)
    assert name == "method2"


def test_typescript_find_arrow_function_at_line(ts_analyzer):
    """Test finding arrow function at specific line."""
    code = """
const greet = () => {
    console.log("hello");
};
"""
    tree = ts_analyzer.parser.parse(bytes(code, "utf-8"))

    # Line 2 (0-indexed) is inside the arrow function
    start, end, name = ts_analyzer.find_function_at_line(tree, 2)
    assert name == "greet"
    assert start == 1
    assert end == 3


def test_typescript_slice_file(ts_analyzer):
    """Test slicing a TypeScript file."""
    code = """
function function1() {
    console.log("function1");
}

function function2() {
    console.log("function2");
}
"""
    patch = """@@ -2,1 +2,2 @@
     console.log("function1");
+    // added comment"""

    slices = ts_analyzer.slice_file("main.ts", code, patch)
    assert len(slices) == 1
    assert slices[0].function_name == "function1"
    assert slices[0].language == "typescript"


def test_typescript_slice_file_empty_content(ts_analyzer):
    """Test slicing with empty content."""
    slices = ts_analyzer.slice_file("main.ts", "", "@@ -1,0 +1,1 @@\n+new line")
    assert slices == []


def test_typescript_slice_file_empty_patch(ts_analyzer):
    """Test slicing with empty patch."""
    code = "function function1() {}"
    slices = ts_analyzer.slice_file("main.ts", code, "")
    assert slices == []


def test_typescript_slice_file_no_changes_in_functions(ts_analyzer):
    """Test slicing when changes are not in functions."""
    code = """
// This is a comment

function function1() {
    console.log("function1");
}
"""
    patch = """@@ -1,1 +1,2 @@
 // This is a comment
+// Another comment"""

    slices = ts_analyzer.slice_file("main.ts", code, patch)
    assert len(slices) == 1
    assert slices[0].function_name == "<module>"
    assert slices[0].language == "typescript"


# --- JavaScript Analyzer Tests ---

def test_javascript_language_name(js_analyzer):
    """Test JavaScript language name."""
    assert js_analyzer.LANGUAGE_NAME == "javascript"


def test_javascript_file_extensions(js_analyzer):
    """Test JavaScript file extensions."""
    assert ".js" in js_analyzer.FILE_EXTENSIONS
    assert ".jsx" in js_analyzer.FILE_EXTENSIONS
    assert ".mjs" in js_analyzer.FILE_EXTENSIONS
    assert ".cjs" in js_analyzer.FILE_EXTENSIONS


def test_javascript_supports_file(js_analyzer):
    """Test JavaScript file support detection."""
    assert js_analyzer.supports_file("main.js") is True
    assert js_analyzer.supports_file("main.jsx") is True
    assert js_analyzer.supports_file("main.mjs") is True
    assert js_analyzer.supports_file("main.cjs") is True
    assert js_analyzer.supports_file("main.ts") is False
    assert js_analyzer.supports_file("main.py") is False


def test_javascript_find_function_at_line(js_analyzer):
    """Test finding function at specific line in JavaScript."""
    code = """
function function1() {
    console.log("function1");
}

function function2() {
    console.log("function2");
}
"""
    tree = js_analyzer.parser.parse(bytes(code, "utf-8"))

    # Line 2 (0-indexed) is inside function1
    start, end, name = js_analyzer.find_function_at_line(tree, 2)
    assert name == "function1"

    # Line 6 (0-indexed) is inside function2
    start, end, name = js_analyzer.find_function_at_line(tree, 6)
    assert name == "function2"


def test_javascript_find_method_at_line(js_analyzer):
    """Test finding method inside a class in JavaScript."""
    code = """
class MyClass {
    method1() {
        console.log("method1");
    }

    method2() {
        console.log("method2");
    }
}
"""
    tree = js_analyzer.parser.parse(bytes(code, "utf-8"))

    # Line 3 (0-indexed) is inside method1
    start, end, name = js_analyzer.find_function_at_line(tree, 3)
    assert name == "method1"

    # Line 7 (0-indexed) is inside method2
    start, end, name = js_analyzer.find_function_at_line(tree, 7)
    assert name == "method2"


def test_javascript_find_arrow_function_at_line(js_analyzer):
    """Test finding arrow function at specific line in JavaScript."""
    code = """
const greet = () => {
    console.log("hello");
};
"""
    tree = js_analyzer.parser.parse(bytes(code, "utf-8"))

    # Line 2 (0-indexed) is inside the arrow function
    start, end, name = js_analyzer.find_function_at_line(tree, 2)
    assert name == "greet"
    assert start == 1
    assert end == 3


def test_javascript_slice_file(js_analyzer):
    """Test slicing a JavaScript file."""
    code = """
function function1() {
    console.log("function1");
}

function function2() {
    console.log("function2");
}
"""
    patch = """@@ -2,1 +2,2 @@
     console.log("function1");
+    // added comment"""

    slices = js_analyzer.slice_file("main.js", code, patch)
    assert len(slices) == 1
    assert slices[0].function_name == "function1"
    assert slices[0].language == "javascript"


def test_javascript_slice_file_empty_content(js_analyzer):
    """Test slicing with empty content."""
    slices = js_analyzer.slice_file("main.js", "", "@@ -1,0 +1,1 @@\n+new line")
    assert slices == []


def test_javascript_slice_file_empty_patch(js_analyzer):
    """Test slicing with empty patch."""
    code = "function function1() {}"
    slices = js_analyzer.slice_file("main.js", code, "")
    assert slices == []
