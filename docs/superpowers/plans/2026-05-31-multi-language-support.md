# 多语言支持实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 code-sentinel 支持 Java、Python、TypeScript/JavaScript 多语言 PR 分析

**Architecture:** 将现有的 JavaContextSlicer 重构为基类，每种语言一个实现；通过语言注册表自动选择解析器；统一处理多语言 PR

**Tech Stack:** Python 3.10+, tree-sitter, tree-sitter-python, tree-sitter-typescript, tree-sitter-javascript

---

## 文件结构

### 新增文件
- `src/languages/__init__.py` - 语言模块初始化
- `src/languages/base.py` - 语言解析器基类
- `src/languages/java.py` - Java 解析器（从 context_slicer.py 迁移）
- `src/languages/python.py` - Python 解析器
- `src/languages/typescript.py` - TypeScript/JavaScript 解析器
- `src/languages/registry.py` - 语言注册表
- `tests/test_languages/__init__.py` - 语言测试初始化
- `tests/test_languages/test_base.py` - 基类测试
- `tests/test_languages/test_java.py` - Java 解析器测试
- `tests/test_languages/test_python.py` - Python 解析器测试
- `tests/test_languages/test_typescript.py` - TypeScript 解析器测试
- `tests/test_languages/test_registry.py` - 注册表测试

### 修改文件
- `src/models.py` - 删除 Category 枚举，改为字符串
- `src/github_client.py` - 移除 `.java` 硬编码过滤
- `src/context_slicer.py` - 重构为使用语言注册表
- `requirements.txt` - 添加新依赖
- `tests/test_models.py` - 更新测试
- `tests/test_github_client.py` - 更新测试
- `tests/test_context_slicer.py` - 更新测试

---

## Task 1: 添加依赖并验证环境

**Files:**
- Modify: `requirements.txt`

- [ ] **Step 1: 添加 tree-sitter 语言依赖**

```txt
# requirements.txt
tree-sitter>=0.21.0
tree-sitter-java>=0.21.0
tree-sitter-python>=0.21.0
tree-sitter-typescript>=0.21.0
tree-sitter-javascript>=0.21.0
httpx>=0.27.0
pydantic>=2.0.0
jinja2>=3.0.0
click>=8.0.0
python-dotenv>=1.0.0
requests>=2.31.0
```

- [ ] **Step 2: 安装依赖**

Run: `pip install -r requirements.txt`
Expected: 所有依赖安装成功

- [ ] **Step 3: 验证 tree-sitter 语言包可用**

```python
# test_imports.py
import tree_sitter_java as tsjava
import tree_sitter_python as tspython
import tree_sitter_typescript as tstypescript
import tree_sitter_javascript as tsjavascript
from tree_sitter import Language, Parser

# 验证所有语言包都能正常加载
java_lang = Language(tsjava.language())
python_lang = Language(tspython.language())
typescript_lang = Language(tstypescript.language_typescript())
javascript_lang = Language(tsjavascript.language())

print("All language packages loaded successfully!")
```

Run: `python test_imports.py`
Expected: 输出 "All language packages loaded successfully!"

- [ ] **Step 4: 清理测试文件**

```bash
rm test_imports.py
```

- [ ] **Step 5: Commit**

```bash
git add requirements.txt
git commit -m "chore: add tree-sitter language dependencies"
```

---

## Task 2: 重构数据模型

**Files:**
- Modify: `src/models.py`
- Modify: `tests/test_models.py`

- [ ] **Step 1: 修改 Category 枚举为字符串类型**

```python
# src/models.py
"""Data models for Code Sentinel."""

from dataclasses import dataclass
from typing import Optional


class Severity(str):
    """Issue severity levels."""
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INFO = "INFO"


# Category 现在是普通字符串，不再限于 Java 特定分类
# 使用字符串允许不同语言使用不同的分类体系


@dataclass
class CodeLocation:
    """Location of an issue in source code."""
    file: str
    start_line: int
    end_line: int


@dataclass
class Issue:
    """A single code review issue."""
    id: str
    severity: str  # 使用字符串而不是 Severity 枚举
    category: str  # 使用字符串而不是 Category 枚举
    title: str
    description: str
    suggestion: str
    location: CodeLocation
    confidence: float


@dataclass
class ReviewResult:
    """Complete review result for a PR."""
    summary: str
    issues: list[Issue]


@dataclass
class PRInfo:
    """GitHub PR metadata."""
    owner: str
    repo: str
    number: int
    title: str
    description: str


@dataclass
class FileChange:
    """A single file change in a PR."""
    filename: str
    status: str  # added, modified, removed
    patch: str  # diff content
    content: Optional[str] = None  # full file content
    language: Optional[str] = None  # 文件语言类型
```

- [ ] **Step 2: 更新测试文件**

```python
# tests/test_models.py
"""Tests for data models."""

import pytest
from src.models import (
    Severity,
    CodeLocation,
    Issue,
    ReviewResult,
    PRInfo,
    FileChange,
)


def test_severity_values():
    """Test severity level values."""
    assert Severity.HIGH == "HIGH"
    assert Severity.MEDIUM == "MEDIUM"
    assert Severity.LOW == "LOW"
    assert Severity.INFO == "INFO"


def test_code_location():
    """Test CodeLocation creation."""
    location = CodeLocation(file="test.py", start_line=10, end_line=20)
    assert location.file == "test.py"
    assert location.start_line == 10
    assert location.end_line == 20


def test_issue_creation():
    """Test Issue creation with string category."""
    location = CodeLocation(file="test.py", start_line=10, end_line=20)
    issue = Issue(
        id="TEST-001",
        severity="HIGH",
        category="SECURITY",
        title="Test Issue",
        description="Test description",
        suggestion="Fix it",
        location=location,
        confidence=0.9,
    )
    assert issue.id == "TEST-001"
    assert issue.severity == "HIGH"
    assert issue.category == "SECURITY"
    assert issue.confidence == 0.9


def test_review_result():
    """Test ReviewResult creation."""
    result = ReviewResult(summary="Test summary", issues=[])
    assert result.summary == "Test summary"
    assert result.issues == []


def test_pr_info():
    """Test PRInfo creation."""
    pr_info = PRInfo(
        owner="testowner",
        repo="testrepo",
        number=123,
        title="Test PR",
        description="Test description",
    )
    assert pr_info.owner == "testowner"
    assert pr_info.repo == "testrepo"
    assert pr_info.number == 123


def test_file_change():
    """Test FileChange creation with language field."""
    change = FileChange(
        filename="test.py",
        status="modified",
        patch="@@" ,
        content="def test(): pass",
        language="python",
    )
    assert change.filename == "test.py"
    assert change.status == "modified"
    assert change.language == "python"


def test_file_change_without_language():
    """Test FileChange creation without language field."""
    change = FileChange(
        filename="test.py",
        status="modified",
        patch="@@" ,
        content="def test(): pass",
    )
    assert change.language is None
```

- [ ] **Step 3: 运行测试**

Run: `pytest tests/test_models.py -v`
Expected: 所有测试通过

- [ ] **Step 4: Commit**

```bash
git add src/models.py tests/test_models.py
git commit -m "refactor: change Category enum to string for multi-language support"
```

---

## Task 3: 创建语言解析器基类

**Files:**
- Create: `src/languages/__init__.py`
- Create: `src/languages/base.py`
- Create: `tests/test_languages/__init__.py`
- Create: `tests/test_languages/test_base.py`

- [ ] **Step 1: 创建语言模块初始化文件**

```python
# src/languages/__init__.py
"""Language-specific code analysis modules."""

from .base import LanguageAnalyzer
from .registry import LanguageRegistry

__all__ = ["LanguageAnalyzer", "LanguageRegistry"]
```

- [ ] **Step 2: 创建语言解析器基类**

```python
# src/languages/base.py
"""Base class for language-specific code analyzers."""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class CodeSlice:
    """A slice of code context around a change."""
    file: str
    function_name: str
    function_code: str
    start_line: int
    end_line: int
    token_count: int
    language: str


class LanguageAnalyzer(ABC):
    """Abstract base class for language-specific code analyzers."""

    # 子类必须定义这些属性
    LANGUAGE_NAME: str = ""  # 语言名称，如 "python", "java"
    FILE_EXTENSIONS: list[str] = []  # 支持的文件扩展名，如 [".py", ".pyw"]

    MAX_TOKENS: int = 4000  # 每个文件的 token 预算

    @abstractmethod
    def extract_changed_lines(self, patch: str) -> list[int]:
        """从 diff patch 中提取变更的行号。

        Args:
            patch: Unified diff patch 字符串。

        Returns:
            变更行号列表（0-indexed）。
        """
        pass

    @abstractmethod
    def find_function_at_line(self, tree, line: int) -> tuple[int, int, str]:
        """查找包含指定行的函数/方法。

        Args:
            tree: tree-sitter 语法树。
            line: 行号（0-indexed）。

        Returns:
            元组 (start_line, end_line, function_name)，未找到返回 (0, 0, "")。
        """
        pass

    @abstractmethod
    def slice_file(self, filename: str, content: str, patch: str) -> list[CodeSlice]:
        """从文件中提取代码切片。

        Args:
            filename: 文件名。
            content: 文件内容。
            patch: diff patch。

        Returns:
            CodeSlice 对象列表。
        """
        pass

    @classmethod
    def supports_file(cls, filename: str) -> bool:
        """检查是否支持该文件。

        Args:
            filename: 文件名。

        Returns:
            如果支持该文件返回 True。
        """
        return any(filename.endswith(ext) for ext in cls.FILE_EXTENSIONS)
```

- [ ] **Step 3: 创建测试初始化文件**

```python
# tests/test_languages/__init__.py
"""Tests for language-specific code analyzers."""
```

- [ ] **Step 4: 创建基类测试**

```python
# tests/test_languages/test_base.py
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
```

- [ ] **Step 5: 运行测试**

Run: `pytest tests/test_languages/test_base.py -v`
Expected: 所有测试通过

- [ ] **Step 6: Commit**

```bash
git add src/languages/__init__.py src/languages/base.py tests/test_languages/__init__.py tests/test_languages/test_base.py
git commit -m "feat: add language analyzer base class"
```

---

## Task 4: 创建 Java 语言解析器

**Files:**
- Create: `src/languages/java.py`
- Create: `tests/test_languages/test_java.py`

- [ ] **Step 1: 创建 Java 解析器**

```python
# src/languages/java.py
"""Java language analyzer using tree-sitter."""

import re

import tree_sitter_java as tsjava
from tree_sitter import Language, Parser

from .base import LanguageAnalyzer, CodeSlice


class JavaAnalyzer(LanguageAnalyzer):
    """Java-specific code analyzer using tree-sitter AST parsing."""

    LANGUAGE_NAME = "java"
    FILE_EXTENSIONS = [".java"]

    def __init__(self):
        """Initialize the Java analyzer."""
        self.parser = Parser(Language(tsjava.language()))

    def extract_changed_lines(self, patch: str) -> list[int]:
        """Extract changed line numbers from a diff patch.

        Args:
            patch: Unified diff patch string.

        Returns:
            List of changed line numbers (0-indexed).
        """
        lines = []
        current_line = 0

        for line in patch.split("\n"):
            if line.startswith("@@"):
                # Parse hunk header: @@ -old_start,old_count +new_start,new_count @@
                match = re.search(r"\+(\d+)", line)
                if match:
                    current_line = int(match.group(1)) - 1  # Convert to 0-indexed
            elif line.startswith("+"):
                lines.append(current_line)
                current_line += 1
            elif line.startswith("-"):
                # Deleted lines don't increment current_line
                pass
            else:
                current_line += 1

        return lines

    def find_function_at_line(self, tree, line: int) -> tuple[int, int, str]:
        """Find the method containing the given line.

        Args:
            tree: tree-sitter syntax tree.
            line: Line number (0-indexed).

        Returns:
            Tuple of (start_line, end_line, method_name) or (0, 0, "") if not found.
        """
        root = tree.root_node

        def find_method(node):
            """Recursively find method declaration containing the line."""
            if node.type == "method_declaration":
                start_row = node.start_point[0]
                end_row = node.end_point[0]

                if start_row <= line <= end_row:
                    # Extract method name
                    method_name = ""
                    for child in node.children:
                        if child.type == "identifier":
                            method_name = child.text.decode("utf-8")
                            break
                    return start_row, end_row, method_name

            # Check children
            for child in node.children:
                result = find_method(child)
                if result[2]:  # If method found
                    return result

            return 0, 0, ""

        return find_method(root)

    def slice_file(self, filename: str, content: str, patch: str) -> list[CodeSlice]:
        """Extract context slices for a Java file based on its changes.

        Args:
            filename: File name.
            content: Full file content.
            patch: diff patch.

        Returns:
            List of CodeSlice objects.
        """
        if not content or not patch:
            return []

        # Parse the file
        tree = self.parser.parse(bytes(content, "utf-8"))

        # Get changed lines
        changed_lines = self.extract_changed_lines(patch)
        if not changed_lines:
            return []

        # Find methods containing changed lines
        methods = {}  # (start, end) -> method_name
        for line in changed_lines:
            start, end, name = self.find_function_at_line(tree, line)
            if name:
                methods[(start, end)] = name

        # Extract method code
        lines = content.split("\n")
        slices = []
        total_tokens = 0

        for (start, end), method_name in methods.items():
            # Estimate token count (rough: 1 token ≈ 4 chars)
            method_code = "\n".join(lines[start:end + 1])
            token_count = len(method_code) // 4

            # Check token budget
            if total_tokens + token_count > self.MAX_TOKENS:
                break

            slices.append(CodeSlice(
                file=filename,
                function_name=method_name,
                function_code=method_code,
                start_line=start + 1,  # Convert to 1-indexed
                end_line=end + 1,
                token_count=token_count,
                language=self.LANGUAGE_NAME,
            ))
            total_tokens += token_count

        return slices
```

- [ ] **Step 2: 创建 Java 解析器测试**

```python
# tests/test_languages/test_java.py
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
    assert 2 in lines  # Line 2 was added (0-indexed)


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
    assert 12 in lines  # Second hunk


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
    assert len(slices) == 0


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
    patch = f"""@@ -3,1 +3,2 @@
         System.out.println("line 0");
+        // added comment"""
    
    slices = analyzer.slice_file("Main.java", code, patch)
    # Should be empty because the method is too large
    assert len(slices) == 0
```

- [ ] **Step 3: 运行测试**

Run: `pytest tests/test_languages/test_java.py -v`
Expected: 所有测试通过

- [ ] **Step 4: Commit**

```bash
git add src/languages/java.py tests/test_languages/test_java.py
git commit -m "feat: add Java language analyzer"
```

---

## Task 5: 创建 Python 语言解析器

**Files:**
- Create: `src/languages/python.py`
- Create: `tests/test_languages/test_python.py`

- [ ] **Step 1: 创建 Python 解析器**

```python
# src/languages/python.py
"""Python language analyzer using tree-sitter."""

import re

import tree_sitter_python as tspython
from tree_sitter import Language, Parser

from .base import LanguageAnalyzer, CodeSlice


class PythonAnalyzer(LanguageAnalyzer):
    """Python-specific code analyzer using tree-sitter AST parsing."""

    LANGUAGE_NAME = "python"
    FILE_EXTENSIONS = [".py", ".pyw"]

    def __init__(self):
        """Initialize the Python analyzer."""
        self.parser = Parser(Language(tspython.language()))

    def extract_changed_lines(self, patch: str) -> list[int]:
        """Extract changed line numbers from a diff patch.

        Args:
            patch: Unified diff patch string.

        Returns:
            List of changed line numbers (0-indexed).
        """
        lines = []
        current_line = 0

        for line in patch.split("\n"):
            if line.startswith("@@"):
                # Parse hunk header: @@ -old_start,old_count +new_start,new_count @@
                match = re.search(r"\+(\d+)", line)
                if match:
                    current_line = int(match.group(1)) - 1  # Convert to 0-indexed
            elif line.startswith("+"):
                lines.append(current_line)
                current_line += 1
            elif line.startswith("-"):
                # Deleted lines don't increment current_line
                pass
            else:
                current_line += 1

        return lines

    def find_function_at_line(self, tree, line: int) -> tuple[int, int, str]:
        """Find the function containing the given line.

        Args:
            tree: tree-sitter syntax tree.
            line: Line number (0-indexed).

        Returns:
            Tuple of (start_line, end_line, function_name) or (0, 0, "") if not found.
        """
        root = tree.root_node

        def find_function(node):
            """Recursively find function definition containing the line."""
            if node.type == "function_definition":
                start_row = node.start_point[0]
                end_row = node.end_point[0]

                if start_row <= line <= end_row:
                    # Extract function name
                    function_name = ""
                    for child in node.children:
                        if child.type == "identifier":
                            function_name = child.text.decode("utf-8")
                            break
                    return start_row, end_row, function_name

            # Check children
            for child in node.children:
                result = find_function(child)
                if result[2]:  # If function found
                    return result

            return 0, 0, ""

        return find_function(root)

    def slice_file(self, filename: str, content: str, patch: str) -> list[CodeSlice]:
        """Extract context slices for a Python file based on its changes.

        Args:
            filename: File name.
            content: Full file content.
            patch: diff patch.

        Returns:
            List of CodeSlice objects.
        """
        if not content or not patch:
            return []

        # Parse the file
        tree = self.parser.parse(bytes(content, "utf-8"))

        # Get changed lines
        changed_lines = self.extract_changed_lines(patch)
        if not changed_lines:
            return []

        # Find functions containing changed lines
        functions = {}  # (start, end) -> function_name
        for line in changed_lines:
            start, end, name = self.find_function_at_line(tree, line)
            if name:
                functions[(start, end)] = name

        # Extract function code
        lines = content.split("\n")
        slices = []
        total_tokens = 0

        for (start, end), function_name in functions.items():
            # Estimate token count (rough: 1 token ≈ 4 chars)
            function_code = "\n".join(lines[start:end + 1])
            token_count = len(function_code) // 4

            # Check token budget
            if total_tokens + token_count > self.MAX_TOKENS:
                break

            slices.append(CodeSlice(
                file=filename,
                function_name=function_name,
                function_code=function_code,
                start_line=start + 1,  # Convert to 1-indexed
                end_line=end + 1,
                token_count=token_count,
                language=self.LANGUAGE_NAME,
            ))
            total_tokens += token_count

        return slices
```

- [ ] **Step 2: 创建 Python 解析器测试**

```python
# tests/test_languages/test_python.py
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
    assert 2 in lines  # Line 2 was added (0-indexed)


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
    assert 12 in lines  # Second hunk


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
    """Test slicing when changes are not in functions."""
    code = """
# This is a comment

def function1():
    print("function1")
"""
    patch = """@@ -1,1 +1,2 @@
 # This is a comment
+# Another comment"""
    
    slices = analyzer.slice_file("main.py", code, patch)
    assert len(slices) == 0


def test_slice_file_token_budget(analyzer):
    """Test that token budget is respected."""
    # Create a large function
    large_function = "def large_function():\n"
    for i in range(1000):
        large_function += f"    print(\"line {i}\")\n"
    
    code = f"""
{large_function}
"""
    patch = f"""@@ -2,1 +2,2 @@
     print("line 0")
+    # added comment"""
    
    slices = analyzer.slice_file("main.py", code, patch)
    # Should be empty because the function is too large
    assert len(slices) == 0
```

- [ ] **Step 3: 运行测试**

Run: `pytest tests/test_languages/test_python.py -v`
Expected: 所有测试通过

- [ ] **Step 4: Commit**

```bash
git add src/languages/python.py tests/test_languages/test_python.py
git commit -m "feat: add Python language analyzer"
```

---

## Task 6: 创建 TypeScript/JavaScript 语言解析器

**Files:**
- Create: `src/languages/typescript.py`
- Create: `tests/test_languages/test_typescript.py`

- [ ] **Step 1: 创建 TypeScript/JavaScript 解析器**

```python
# src/languages/typescript.py
"""TypeScript/JavaScript language analyzer using tree-sitter."""

import re

import tree_sitter_typescript as tstypescript
import tree_sitter_javascript as tsjavascript
from tree_sitter import Language, Parser

from .base import LanguageAnalyzer, CodeSlice


class TypeScriptAnalyzer(LanguageAnalyzer):
    """TypeScript/JavaScript-specific code analyzer using tree-sitter AST parsing."""

    LANGUAGE_NAME = "typescript"
    FILE_EXTENSIONS = [".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"]

    def __init__(self):
        """Initialize the TypeScript/JavaScript analyzer."""
        # 使用 TypeScript 解析器，它也能处理 JavaScript
        self.parser = Parser(Language(tstypescript.language_typescript()))

    def extract_changed_lines(self, patch: str) -> list[int]:
        """Extract changed line numbers from a diff patch.

        Args:
            patch: Unified diff patch string.

        Returns:
            List of changed line numbers (0-indexed).
        """
        lines = []
        current_line = 0

        for line in patch.split("\n"):
            if line.startswith("@@"):
                # Parse hunk header: @@ -old_start,old_count +new_start,new_count @@
                match = re.search(r"\+(\d+)", line)
                if match:
                    current_line = int(match.group(1)) - 1  # Convert to 0-indexed
            elif line.startswith("+"):
                lines.append(current_line)
                current_line += 1
            elif line.startswith("-"):
                # Deleted lines don't increment current_line
                pass
            else:
                current_line += 1

        return lines

    def find_function_at_line(self, tree, line: int) -> tuple[int, int, str]:
        """Find the function containing the given line.

        Args:
            tree: tree-sitter syntax tree.
            line: Line number (0-indexed).

        Returns:
            Tuple of (start_line, end_line, function_name) or (0, 0, "") if not found.
        """
        root = tree.root_node

        def find_function(node):
            """Recursively find function declaration containing the line."""
            # TypeScript/JavaScript 有多种函数声明方式
            function_types = [
                "function_declaration",
                "method_definition",
                "arrow_function",
                "function",
            ]

            if node.type in function_types:
                start_row = node.start_point[0]
                end_row = node.end_point[0]

                if start_row <= line <= end_row:
                    # Extract function name
                    function_name = ""
                    for child in node.children:
                        if child.type == "identifier":
                            function_name = child.text.decode("utf-8")
                            break
                        # 对于箭头函数，可能需要从父节点获取名称
                        if child.type == "property_identifier":
                            function_name = child.text.decode("utf-8")
                            break
                    return start_row, end_row, function_name

            # Check children
            for child in node.children:
                result = find_function(child)
                if result[2]:  # If function found
                    return result

            return 0, 0, ""

        return find_function(root)

    def slice_file(self, filename: str, content: str, patch: str) -> list[CodeSlice]:
        """Extract context slices for a TypeScript/JavaScript file based on its changes.

        Args:
            filename: File name.
            content: Full file content.
            patch: diff patch.

        Returns:
            List of CodeSlice objects.
        """
        if not content or not patch:
            return []

        # Parse the file
        tree = self.parser.parse(bytes(content, "utf-8"))

        # Get changed lines
        changed_lines = self.extract_changed_lines(patch)
        if not changed_lines:
            return []

        # Find functions containing changed lines
        functions = {}  # (start, end) -> function_name
        for line in changed_lines:
            start, end, name = self.find_function_at_line(tree, line)
            if name:
                functions[(start, end)] = name

        # Extract function code
        lines = content.split("\n")
        slices = []
        total_tokens = 0

        for (start, end), function_name in functions.items():
            # Estimate token count (rough: 1 token ≈ 4 chars)
            function_code = "\n".join(lines[start:end + 1])
            token_count = len(function_code) // 4

            # Check token budget
            if total_tokens + token_count > self.MAX_TOKENS:
                break

            slices.append(CodeSlice(
                file=filename,
                function_name=function_name,
                function_code=function_code,
                start_line=start + 1,  # Convert to 1-indexed
                end_line=end + 1,
                token_count=token_count,
                language=self.LANGUAGE_NAME,
            ))
            total_tokens += token_count

        return slices


class JavaScriptAnalyzer(LanguageAnalyzer):
    """JavaScript-specific code analyzer using tree-sitter AST parsing."""

    LANGUAGE_NAME = "javascript"
    FILE_EXTENSIONS = [".js", ".jsx", ".mjs", ".cjs"]

    def __init__(self):
        """Initialize the JavaScript analyzer."""
        self.parser = Parser(Language(tsjavascript.language()))

    def extract_changed_lines(self, patch: str) -> list[int]:
        """Extract changed line numbers from a diff patch.

        Args:
            patch: Unified diff patch string.

        Returns:
            List of changed line numbers (0-indexed).
        """
        lines = []
        current_line = 0

        for line in patch.split("\n"):
            if line.startswith("@@"):
                # Parse hunk header: @@ -old_start,old_count +new_start,new_count @@
                match = re.search(r"\+(\d+)", line)
                if match:
                    current_line = int(match.group(1)) - 1  # Convert to 0-indexed
            elif line.startswith("+"):
                lines.append(current_line)
                current_line += 1
            elif line.startswith("-"):
                # Deleted lines don't increment current_line
                pass
            else:
                current_line += 1

        return lines

    def find_function_at_line(self, tree, line: int) -> tuple[int, int, str]:
        """Find the function containing the given line.

        Args:
            tree: tree-sitter syntax tree.
            line: Line number (0-indexed).

        Returns:
            Tuple of (start_line, end_line, function_name) or (0, 0, "") if not found.
        """
        root = tree.root_node

        def find_function(node):
            """Recursively find function declaration containing the line."""
            # JavaScript 有多种函数声明方式
            function_types = [
                "function_declaration",
                "method_definition",
                "arrow_function",
                "function",
            ]

            if node.type in function_types:
                start_row = node.start_point[0]
                end_row = node.end_point[0]

                if start_row <= line <= end_row:
                    # Extract function name
                    function_name = ""
                    for child in node.children:
                        if child.type == "identifier":
                            function_name = child.text.decode("utf-8")
                            break
                        # 对于箭头函数，可能需要从父节点获取名称
                        if child.type == "property_identifier":
                            function_name = child.text.decode("utf-8")
                            break
                    return start_row, end_row, function_name

            # Check children
            for child in node.children:
                result = find_function(child)
                if result[2]:  # If function found
                    return result

            return 0, 0, ""

        return find_function(root)

    def slice_file(self, filename: str, content: str, patch: str) -> list[CodeSlice]:
        """Extract context slices for a JavaScript file based on its changes.

        Args:
            filename: File name.
            content: Full file content.
            patch: diff patch.

        Returns:
            List of CodeSlice objects.
        """
        if not content or not patch:
            return []

        # Parse the file
        tree = self.parser.parse(bytes(content, "utf-8"))

        # Get changed lines
        changed_lines = self.extract_changed_lines(patch)
        if not changed_lines:
            return []

        # Find functions containing changed lines
        functions = {}  # (start, end) -> function_name
        for line in changed_lines:
            start, end, name = self.find_function_at_line(tree, line)
            if name:
                functions[(start, end)] = name

        # Extract function code
        lines = content.split("\n")
        slices = []
        total_tokens = 0

        for (start, end), function_name in functions.items():
            # Estimate token count (rough: 1 token ≈ 4 chars)
            function_code = "\n".join(lines[start:end + 1])
            token_count = len(function_code) // 4

            # Check token budget
            if total_tokens + token_count > self.MAX_TOKENS:
                break

            slices.append(CodeSlice(
                file=filename,
                function_name=function_name,
                function_code=function_code,
                start_line=start + 1,  # Convert to 1-indexed
                end_line=end + 1,
                token_count=token_count,
                language=self.LANGUAGE_NAME,
            ))
            total_tokens += token_count

        return slices
```

- [ ] **Step 2: 创建 TypeScript/JavaScript 解析器测试**

```python
# tests/test_languages/test_typescript.py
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


def test_typescript_language_name(ts_analyzer):
    """Test TypeScript language name."""
    assert ts_analyzer.LANGUAGE_NAME == "typescript"


def test_typescript_file_extensions(ts_analyzer):
    """Test TypeScript file extensions."""
    assert ".ts" in ts_analyzer.FILE_EXTENSIONS
    assert ".tsx" in ts_analyzer.FILE_EXTENSIONS
    assert ".js" in ts_analyzer.FILE_EXTENSIONS
    assert ".jsx" in ts_analyzer.FILE_EXTENSIONS


def test_typescript_supports_file(ts_analyzer):
    """Test TypeScript file support detection."""
    assert ts_analyzer.supports_file("main.ts") is True
    assert ts_analyzer.supports_file("main.tsx") is True
    assert ts_analyzer.supports_file("main.js") is True
    assert ts_analyzer.supports_file("main.jsx") is True
    assert ts_analyzer.supports_file("main.py") is False
    assert ts_analyzer.supports_file("main.java") is False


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


def test_typescript_extract_changed_lines(ts_analyzer):
    """Test extracting changed lines from TypeScript patch."""
    patch = """@@ -1,5 +1,6 @@
 import React from 'react';
+import { useState } from 'react';
 
 export function App() {
     return <div>Hello</div>"""
    
    lines = ts_analyzer.extract_changed_lines(patch)
    assert 2 in lines  # Line 2 was added (0-indexed)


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


def test_javascript_extract_changed_lines(js_analyzer):
    """Test extracting changed lines from JavaScript patch."""
    patch = """@@ -1,5 +1,6 @@
 const React = require('react');
+const { useState } = require('react');
 
 function App() {
     return <div>Hello</div>"""
    
    lines = js_analyzer.extract_changed_lines(patch)
    assert 2 in lines  # Line 2 was added (0-indexed)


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
```

- [ ] **Step 3: 运行测试**

Run: `pytest tests/test_languages/test_typescript.py -v`
Expected: 所有测试通过

- [ ] **Step 4: Commit**

```bash
git add src/languages/typescript.py tests/test_languages/test_typescript.py
git commit -m "feat: add TypeScript/JavaScript language analyzer"
```

---

## Task 7: 创建语言注册表

**Files:**
- Create: `src/languages/registry.py`
- Create: `tests/test_languages/test_registry.py`

- [ ] **Step 1: 创建语言注册表**

```python
# src/languages/registry.py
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
```

- [ ] **Step 2: 创建语言注册表测试**

```python
# tests/test_languages/test_registry.py
"""Tests for language registry."""

import pytest
from src.languages.registry import LanguageRegistry
from src.languages.java import JavaAnalyzer
from src.languages.python import PythonAnalyzer
from src.languages.typescript import TypeScriptAnalyzer, JavaScriptAnalyzer


@pytest.fixture
def registry():
    """Create LanguageRegistry instance."""
    return LanguageRegistry()


def test_registry_initialization(registry):
    """Test registry initialization with built-in analyzers."""
    assert len(registry._analyzers) == 4  # Java, Python, TypeScript, JavaScript


def test_registry_get_analyzer(registry):
    """Test getting analyzer by language name."""
    java_analyzer = registry.get_analyzer("java")
    assert java_analyzer is not None
    assert isinstance(java_analyzer, JavaAnalyzer)

    python_analyzer = registry.get_analyzer("python")
    assert python_analyzer is not None
    assert isinstance(python_analyzer, PythonAnalyzer)

    typescript_analyzer = registry.get_analyzer("typescript")
    assert typescript_analyzer is not None
    assert isinstance(typescript_analyzer, TypeScriptAnalyzer)

    javascript_analyzer = registry.get_analyzer("javascript")
    assert javascript_analyzer is not None
    assert isinstance(javascript_analyzer, JavaScriptAnalyzer)


def test_registry_get_analyzer_not_found(registry):
    """Test getting analyzer for unsupported language."""
    analyzer = registry.get_analyzer("go")
    assert analyzer is None


def test_registry_get_analyzer_for_file(registry):
    """Test getting analyzer for specific files."""
    # Java files
    assert registry.get_analyzer_for_file("Main.java") is not None
    assert isinstance(registry.get_analyzer_for_file("Main.java"), JavaAnalyzer)

    # Python files
    assert registry.get_analyzer_for_file("main.py") is not None
    assert isinstance(registry.get_analyzer_for_file("main.py"), PythonAnalyzer)
    assert registry.get_analyzer_for_file("main.pyw") is not None
    assert isinstance(registry.get_analyzer_for_file("main.pyw"), PythonAnalyzer)

    # TypeScript files
    assert registry.get_analyzer_for_file("main.ts") is not None
    assert isinstance(registry.get_analyzer_for_file("main.ts"), TypeScriptAnalyzer)
    assert registry.get_analyzer_for_file("main.tsx") is not None
    assert isinstance(registry.get_analyzer_for_file("main.tsx"), TypeScriptAnalyzer)

    # JavaScript files
    assert registry.get_analyzer_for_file("main.js") is not None
    assert isinstance(registry.get_analyzer_for_file("main.js"), JavaScriptAnalyzer)
    assert registry.get_analyzer_for_file("main.jsx") is not None
    assert isinstance(registry.get_analyzer_for_file("main.jsx"), JavaScriptAnalyzer)
    assert registry.get_analyzer_for_file("main.mjs") is not None
    assert isinstance(registry.get_analyzer_for_file("main.mjs"), JavaScriptAnalyzer)
    assert registry.get_analyzer_for_file("main.cjs") is not None
    assert isinstance(registry.get_analyzer_for_file("main.cjs"), JavaScriptAnalyzer)


def test_registry_get_analyzer_for_unsupported_file(registry):
    """Test getting analyzer for unsupported files."""
    assert registry.get_analyzer_for_file("main.go") is None
    assert registry.get_analyzer_for_file("main.rs") is None
    assert registry.get_analyzer_for_file("main.rb") is None


def test_registry_get_analyzer_for_file_no_extension(registry):
    """Test getting analyzer for file without extension."""
    assert registry.get_analyzer_for_file("Makefile") is None
    assert registry.get_analyzer_for_file("Dockerfile") is None


def test_registry_get_supported_languages(registry):
    """Test getting list of supported languages."""
    languages = registry.get_supported_languages()
    assert "java" in languages
    assert "python" in languages
    assert "typescript" in languages
    assert "javascript" in languages
    assert len(languages) == 4


def test_registry_get_supported_extensions(registry):
    """Test getting list of supported extensions."""
    extensions = registry.get_supported_extensions()
    assert ".java" in extensions
    assert ".py" in extensions
    assert ".pyw" in extensions
    assert ".ts" in extensions
    assert ".tsx" in extensions
    assert ".js" in extensions
    assert ".jsx" in extensions
    assert ".mjs" in extensions
    assert ".cjs" in extensions


def test_registry_is_supported_file(registry):
    """Test checking if file is supported."""
    assert registry.is_supported_file("Main.java") is True
    assert registry.is_supported_file("main.py") is True
    assert registry.is_supported_file("main.ts") is True
    assert registry.is_supported_file("main.js") is True
    assert registry.is_supported_file("main.go") is False
    assert registry.is_supported_file("Makefile") is False


def test_registry_register_custom_analyzer(registry):
    """Test registering a custom analyzer."""
    # Create a mock analyzer
    class MockAnalyzer(LanguageAnalyzer):
        LANGUAGE_NAME = "mock"
        FILE_EXTENSIONS = [".mock"]

        def extract_changed_lines(self, patch):
            return []

        def find_function_at_line(self, tree, line):
            return (0, 0, "")

        def slice_file(self, filename, content, patch):
            return []

    # Register the mock analyzer
    mock_analyzer = MockAnalyzer()
    registry.register(mock_analyzer)

    # Verify it's registered
    assert registry.get_analyzer("mock") is mock_analyzer
    assert registry.get_analyzer_for_file("test.mock") is mock_analyzer
    assert registry.is_supported_file("test.mock") is True
    assert "mock" in registry.get_supported_languages()
    assert ".mock" in registry.get_supported_extensions()
```

- [ ] **Step 3: 运行测试**

Run: `pytest tests/test_languages/test_registry.py -v`
Expected: 所有测试通过

- [ ] **Step 4: Commit**

```bash
git add src/languages/registry.py tests/test_languages/test_registry.py
git commit -m "feat: add language registry"
```

---

## Task 8: 重构 GitHubClient 移除硬编码过滤

**Files:**
- Modify: `src/github_client.py`
- Modify: `tests/test_github_client.py`

- [ ] **Step 1: 修改 GitHubClient 使用语言注册表**

```python
# src/github_client.py
"""GitHub API client for fetching PR data."""

import re
from typing import Optional

import requests

from .models import PRInfo, FileChange
from .languages.registry import LanguageRegistry


class GitHubClient:
    """Client for interacting with GitHub API."""

    BASE_URL = "https://api.github.com"

    def __init__(self, token: Optional[str] = None, language_registry: Optional[LanguageRegistry] = None):
        """Initialize GitHub client.

        Args:
            token: GitHub personal access token for authentication.
            language_registry: LanguageRegistry instance for file filtering.
        """
        self.session = requests.Session()
        if token:
            self.session.headers["Authorization"] = f"token {token}"
        self.session.headers["Accept"] = "application/vnd.github.v3+json"
        
        # 使用语言注册表进行文件过滤
        self.language_registry = language_registry or LanguageRegistry()

    def parse_pr_url(self, pr_url: str) -> tuple[str, str, int]:
        """Parse GitHub PR URL to extract owner, repo, and PR number.

        Args:
            pr_url: GitHub PR URL (e.g., https://github.com/owner/repo/pull/123)

        Returns:
            Tuple of (owner, repo, pr_number)

        Raises:
            ValueError: If URL format is invalid.
        """
        pattern = r"github\.com/([^/]+)/([^/]+)/pull/(\d+)"
        match = re.search(pattern, pr_url)
        if not match:
            raise ValueError(f"Invalid GitHub PR URL: {pr_url}")
        return match.group(1), match.group(2), int(match.group(3))

    def get_pr_info(self, owner: str, repo: str, pr_number: int) -> PRInfo:
        """Fetch PR metadata from GitHub.

        Args:
            owner: Repository owner.
            repo: Repository name.
            pr_number: Pull request number.

        Returns:
            PRInfo object with PR metadata.
        """
        url = f"{self.BASE_URL}/repos/{owner}/{repo}/pulls/{pr_number}"
        response = self.session.get(url)
        response.raise_for_status()
        data = response.json()

        return PRInfo(
            owner=owner,
            repo=repo,
            number=pr_number,
            title=data["title"],
            description=data.get("body", "") or "",
        )

    def get_pr_files(self, owner: str, repo: str, pr_number: int) -> list[FileChange]:
        """Fetch file changes for a PR.

        Args:
            owner: Repository owner.
            repo: Repository name.
            pr_number: Pull request number.

        Returns:
            List of FileChange objects for supported files.
        """
        url = f"{self.BASE_URL}/repos/{owner}/{repo}/pulls/{pr_number}/files"
        response = self.session.get(url)
        response.raise_for_status()
        files_data = response.json()

        changes = []
        for file_data in files_data:
            filename = file_data["filename"]
            
            # 使用语言注册表检查文件是否支持
            if not self.language_registry.is_supported_file(filename):
                continue

            # 获取语言类型
            analyzer = self.language_registry.get_analyzer_for_file(filename)
            language = analyzer.LANGUAGE_NAME if analyzer else None

            change = FileChange(
                filename=filename,
                status=file_data["status"],
                patch=file_data.get("patch", ""),
                content=None,
                language=language,
            )
            changes.append(change)

        return changes

    def get_file_content(self, owner: str, repo: str, path: str, ref: str) -> str:
        """Fetch file content from GitHub.

        Args:
            owner: Repository owner.
            repo: Repository name.
            path: File path in the repository.
            ref: Git reference (branch, commit SHA).

        Returns:
            File content as string.
        """
        url = f"{self.BASE_URL}/repos/{owner}/{repo}/contents/{path}"
        params = {"ref": ref}
        response = self.session.get(url, params=params)
        response.raise_for_status()
        data = response.json()

        import base64
        content = base64.b64decode(data["content"]).decode("utf-8")
        return content

    def get_pr_head_sha(self, owner: str, repo: str, pr_number: int) -> str:
        """Get the HEAD commit SHA of a PR.

        Args:
            owner: Repository owner.
            repo: Repository name.
            pr_number: Pull request number.

        Returns:
            HEAD commit SHA.
        """
        url = f"{self.BASE_URL}/repos/{owner}/{repo}/pulls/{pr_number}"
        response = self.session.get(url)
        response.raise_for_status()
        data = response.json()
        return data["head"]["sha"]
```

- [ ] **Step 2: 更新 GitHubClient 测试**

```python
# tests/test_github_client.py
"""Tests for GitHub client."""

import pytest
from unittest.mock import Mock, patch
from src.github_client import GitHubClient
from src.languages.registry import LanguageRegistry


@pytest.fixture
def mock_registry():
    """Create mock language registry."""
    registry = Mock(spec=LanguageRegistry)
    registry.is_supported_file.return_value = True
    registry.get_analyzer_for_file.return_value = Mock(LANGUAGE_NAME="python")
    return registry


@pytest.fixture
def client(mock_registry):
    """Create GitHubClient instance with mock registry."""
    return GitHubClient(token="test-token", language_registry=mock_registry)


def test_parse_pr_url(client):
    """Test parsing GitHub PR URL."""
    owner, repo, pr_number = client.parse_pr_url("https://github.com/owner/repo/pull/123")
    assert owner == "owner"
    assert repo == "repo"
    assert pr_number == 123


def test_parse_pr_url_invalid(client):
    """Test parsing invalid GitHub PR URL."""
    with pytest.raises(ValueError):
        client.parse_pr_url("https://github.com/invalid/url")


def test_get_pr_files_filters_by_language(client, mock_registry):
    """Test that get_pr_files filters files by language support."""
    # Mock the API response
    mock_response = Mock()
    mock_response.json.return_value = [
        {"filename": "main.py", "status": "modified", "patch": "@@ -1,1 +1,2 @@\n+new line"},
        {"filename": "main.java", "status": "modified", "patch": "@@ -1,1 +1,2 @@\n+new line"},
        {"filename": "README.md", "status": "modified", "patch": "@@ -1,1 +1,2 @@\n+new line"},
    ]
    mock_response.raise_for_status = Mock()
    
    with patch.object(client.session, 'get', return_value=mock_response):
        changes = client.get_pr_files("owner", "repo", 123)
    
    # 应该只返回支持的文件
    assert len(changes) == 2  # main.py 和 main.java
    assert all(change.language == "python" for change in changes)


def test_get_pr_files_sets_language(client, mock_registry):
    """Test that get_pr_files sets language field."""
    # Mock the API response
    mock_response = Mock()
    mock_response.json.return_value = [
        {"filename": "main.py", "status": "modified", "patch": "@@ -1,1 +1,2 @@\n+new line"},
    ]
    mock_response.raise_for_status = Mock()
    
    # 设置 mock 返回不同的语言
    mock_registry.get_analyzer_for_file.return_value = Mock(LANGUAGE_NAME="python")
    
    with patch.object(client.session, 'get', return_value=mock_response):
        changes = client.get_pr_files("owner", "repo", 123)
    
    assert len(changes) == 1
    assert changes[0].language == "python"


def test_get_pr_files_unsupported_file(client, mock_registry):
    """Test that unsupported files are filtered out."""
    # Mock the API response
    mock_response = Mock()
    mock_response.json.return_value = [
        {"filename": "main.py", "status": "modified", "patch": "@@ -1,1 +1,2 @@\n+new line"},
        {"filename": "main.go", "status": "modified", "patch": "@@ -1,1 +1,2 @@\n+new line"},
    ]
    mock_response.raise_for_status = Mock()
    
    # 设置 mock 表示 .go 文件不支持
    def mock_is_supported(filename):
        return filename.endswith(".py")
    
    mock_registry.is_supported_file.side_effect = mock_is_supported
    
    with patch.object(client.session, 'get', return_value=mock_response):
        changes = client.get_pr_files("owner", "repo", 123)
    
    assert len(changes) == 1
    assert changes[0].filename == "main.py"
```

- [ ] **Step 3: 运行测试**

Run: `pytest tests/test_github_client.py -v`
Expected: 所有测试通过

- [ ] **Step 4: Commit**

```bash
git add src/github_client.py tests/test_github_client.py
git commit -m "refactor: use language registry for file filtering"
```

---

## Task 9: 重构 context_slicer 使用语言注册表

**Files:**
- Modify: `src/context_slicer.py`
- Modify: `tests/test_context_slicer.py`

- [ ] **Step 1: 重构 context_slicer 使用语言注册表**

```python
# src/context_slicer.py
"""Context slicer using language-specific analyzers."""

from typing import Optional

from .models import FileChange
from .languages.base import CodeSlice
from .languages.registry import LanguageRegistry


class ContextSlicer:
    """Extract code context using language-specific analyzers."""

    def __init__(self, language_registry: Optional[LanguageRegistry] = None):
        """Initialize the context slicer.

        Args:
            language_registry: LanguageRegistry instance for language detection.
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

        # 获取文件对应的分析器
        analyzer = self.language_registry.get_analyzer_for_file(change.filename)
        if not analyzer:
            return []

        # 使用分析器提取代码切片
        return analyzer.slice_file(change.filename, change.content, change.patch)

    def slice_files(self, changes: list[FileChange]) -> list[CodeSlice]:
        """Extract context slices for multiple files.

        Args:
            changes: List of FileChange objects.

        Returns:
            List of CodeSlice objects from all files.
        """
        all_slices = []
        for change in changes:
            slices = self.slice_file(change)
            all_slices.extend(slices)
        return all_slices
```

- [ ] **Step 2: 更新 context_slicer 测试**

```python
# tests/test_context_slicer.py
"""Tests for context slicer."""

import pytest
from unittest.mock import Mock, patch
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
```

- [ ] **Step 3: 运行测试**

Run: `pytest tests/test_context_slicer.py -v`
Expected: 所有测试通过

- [ ] **Step 4: Commit**

```bash
git add src/context_slicer.py tests/test_context_slicer.py
git commit -m "refactor: use language registry in context slicer"
```

---

## Task 10: 更新集成测试

**Files:**
- Modify: `tests/test_integration.py`

- [ ] **Step 1: 更新集成测试**

```python
# tests/test_integration.py
"""Integration tests for multi-language support."""

import pytest
from unittest.mock import Mock, patch
from src.github_client import GitHubClient
from src.context_slicer import ContextSlicer
from src.languages.registry import LanguageRegistry
from src.models import FileChange


@pytest.fixture
def registry():
    """Create real language registry."""
    return LanguageRegistry()


@pytest.fixture
def github_client(registry):
    """Create GitHubClient with real registry."""
    return GitHubClient(token="test-token", language_registry=registry)


@pytest.fixture
def context_slicer(registry):
    """Create ContextSlicer with real registry."""
    return ContextSlicer(language_registry=registry)


def test_multi_language_pr_processing(github_client, context_slicer):
    """Test processing a PR with multiple languages."""
    # Mock API responses
    mock_files_response = Mock()
    mock_files_response.json.return_value = [
        {
            "filename": "src/main.py",
            "status": "modified",
            "patch": "@@ -5,3 +5,4 @@\n def function1():\n     print('hello')\n+    # added comment\n     return True",
        },
        {
            "filename": "src/Main.java",
            "status": "modified",
            "patch": "@@ -10,3 +10,4 @@\n     public void method1() {\n         System.out.println('hello');\n+        // added comment\n     }",
        },
        {
            "filename": "src/app.ts",
            "status": "modified",
            "patch": "@@ -3,3 +3,4 @@\n function function1() {\n     console.log('hello');\n+    // added comment\n }",
        },
        {
            "filename": "README.md",
            "status": "modified",
            "patch": "@@ -1,3 +1,4 @@\n # Project\n+Updated documentation\n Some content",
        },
    ]
    mock_files_response.raise_for_status = Mock()

    # Mock file content responses
    def mock_get_content(url, params=None):
        mock_response = Mock()
        mock_response.raise_for_status = Mock()
        
        if "main.py" in url:
            mock_response.json.return_value = {
                "content": "ZGVmIGZ1bmN0aW9uMSgpOgogICAgcHJpbnQoJ2hlbGxvJykKICAgIHJldHVybiBUcnVl"  # base64 encoded
            }
        elif "Main.java" in url:
            mock_response.json.return_value = {
                "content": "cHVibGljIGNsYXNzIE1haW4gewogICAgcHVibGljIHZvaWQgbWV0aG9kMSgpIHsKICAgICAgICBTeXN0ZW0ub3V0LnByaW50bG4oJ2hlbGxvJyk7CiAgICB9Cn0="  # base64 encoded
            }
        elif "app.ts" in url:
            mock_response.json.return_value = {
                "content": "ZnVuY3Rpb24gZnVuY3Rpb24xKCkgewogICAgY29uc29sZS5sb2coJ2hlbGxvJyk7Cn0="  # base64 encoded
            }
        
        return mock_response

    with patch.object(github_client.session, 'get') as mock_get:
        # Mock the files endpoint
        mock_get.return_value = mock_files_response
        
        # Get file changes
        changes = github_client.get_pr_files("owner", "repo", 123)
        
        # Verify only supported files are returned
        assert len(changes) == 3  # Python, Java, TypeScript (not README.md)
        
        # Verify language detection
        filenames = {change.filename: change.language for change in changes}
        assert filenames["src/main.py"] == "python"
        assert filenames["src/Main.java"] == "java"
        assert filenames["src/app.ts"] == "typescript"
        
        # Mock file content fetching
        mock_get.side_effect = mock_get_content
        
        # Fetch content for each file
        for change in changes:
            if change.filename == "src/main.py":
                change.content = "def function1():\n    print('hello')\n    return True"
            elif change.filename == "src/Main.java":
                change.content = "public class Main {\n    public void method1() {\n        System.out.println('hello');\n    }\n}"
            elif change.filename == "src/app.ts":
                change.content = "function function1() {\n    console.log('hello');\n}"
        
        # Slice all files
        slices = context_slicer.slice_files(changes)
        
        # Verify slices from all languages
        assert len(slices) == 3
        
        # Verify each language produced slices
        languages = {slice.language for slice in slices}
        assert "python" in languages
        assert "java" in languages
        assert "typescript" in languages
        
        # Verify slice content
        for slice in slices:
            assert slice.function_name != ""
            assert slice.function_code != ""
            assert slice.token_count > 0


def test_single_language_pr_processing(github_client, context_slicer):
    """Test processing a PR with only one language."""
    # Mock API response
    mock_files_response = Mock()
    mock_files_response.json.return_value = [
        {
            "filename": "src/utils.py",
            "status": "modified",
            "patch": "@@ -5,3 +5,4 @@\n def helper():\n     return None\n+    # added comment\n     pass",
        },
    ]
    mock_files_response.raise_for_status = Mock()

    with patch.object(github_client.session, 'get', return_value=mock_files_response):
        changes = github_client.get_pr_files("owner", "repo", 123)
        
        assert len(changes) == 1
        assert changes[0].language == "python"
        
        # Set content
        changes[0].content = "def helper():\n    return None\n    pass"
        
        slices = context_slicer.slice_files(changes)
        
        assert len(slices) == 1
        assert slices[0].language == "python"
        assert slices[0].function_name == "helper"


def test_unsupported_language_pr_processing(github_client, context_slicer):
    """Test processing a PR with unsupported language."""
    # Mock API response
    mock_files_response = Mock()
    mock_files_response.json.return_value = [
        {
            "filename": "src/main.go",
            "status": "modified",
            "patch": "@@ -5,3 +5,4 @@\n func main() {\n     fmt.Println('hello')\n+    // added comment\n }",
        },
    ]
    mock_files_response.raise_for_status = Mock()

    with patch.object(github_client.session, 'get', return_value=mock_files_response):
        changes = github_client.get_pr_files("owner", "repo", 123)
        
        # No changes should be returned for unsupported language
        assert len(changes) == 0


def test_empty_pr_processing(github_client, context_slicer):
    """Test processing an empty PR."""
    # Mock API response
    mock_files_response = Mock()
    mock_files_response.json.return_value = []
    mock_files_response.raise_for_status = Mock()

    with patch.object(github_client.session, 'get', return_value=mock_files_response):
        changes = github_client.get_pr_files("owner", "repo", 123)
        
        assert len(changes) == 0
        
        slices = context_slicer.slice_files(changes)
        assert len(slices) == 0
```

- [ ] **Step 2: 运行集成测试**

Run: `pytest tests/test_integration.py -v`
Expected: 所有测试通过

- [ ] **Step 3: Commit**

```bash
git add tests/test_integration.py
git commit -m "test: update integration tests for multi-language support"
```

---

## Task 11: 更新 LLM 分析器提示

**Files:**
- Modify: `src/llm_analyzer.py`

- [ ] **Step 1: 更新 LLM 分析器提示**

```python
# src/llm_analyzer.py
"""LLM analyzer for code review."""

from typing import Optional

from .models import ReviewResult, Issue, CodeLocation, Severity
from .languages.base import CodeSlice


class LLMAnalyzer:
    """Analyze code using LLM."""

    def __init__(self, api_key: Optional[str] = None):
        """Initialize LLM analyzer.

        Args:
            api_key: API key for LLM service.
        """
        self.api_key = api_key

    def build_prompt(self, slices: list[CodeSlice], pr_title: str, pr_description: str) -> str:
        """Build prompt for LLM analysis.

        Args:
            slices: List of CodeSlice objects to analyze.
            pr_title: PR title.
            pr_description: PR description.

        Returns:
            Formatted prompt string.
        """
        # Group slices by language
        slices_by_language: dict[str, list[CodeSlice]] = {}
        for slice in slices:
            if slice.language not in slices_by_language:
                slices_by_language[slice.language] = []
            slices_by_language[slice.language].append(slice)

        # Build code context section
        code_context_parts = []
        for language, language_slices in slices_by_language.items():
            code_context_parts.append(f"\n## {language.upper()} 代码变更\n")
            for slice in language_slices:
                code_context_parts.append(f"### 文件: {slice.file}")
                code_context_parts.append(f"函数: {slice.function_name}")
                code_context_parts.append(f"行号: {slice.start_line}-{slice.end_line}")
                code_context_parts.append(f"```{language}")
                code_context_parts.append(slice.function_code)
                code_context_parts.append("```\n")

        code_context = "\n".join(code_context_parts)

        prompt = f"""# 代码审查任务

## PR 信息
标题: {pr_title}
描述: {pr_description}

## 代码变更
{code_context}

## 审查要求
请分析以上代码变更，识别潜在的问题和改进建议。

对于每个问题，请提供：
1. 严重程度 (HIGH/MEDIUM/LOW/INFO)
2. 问题分类 (SECURITY/PERFORMANCE/BUG/STYLE/OTHER)
3. 问题标题
4. 详细描述
5. 修复建议
6. 问题位置（文件名和行号）
7. 置信度 (0.0-1.0)

请以 JSON 格式返回结果。

## JSON 格式
```json
{{
  "summary": "审查总结",
  "issues": [
    {{
      "id": "ISSUE-001",
      "severity": "HIGH",
      "category": "SECURITY",
      "title": "问题标题",
      "description": "问题描述",
      "suggestion": "修复建议",
      "location": {{
        "file": "文件名",
        "start_line": 10,
        "end_line": 20
      }},
      "confidence": 0.9
    }}
  ]
}}
```"""
        return prompt

    def analyze(self, slices: list[CodeSlice], pr_title: str, pr_description: str) -> ReviewResult:
        """Analyze code slices using LLM.

        Args:
            slices: List of CodeSlice objects to analyze.
            pr_title: PR title.
            pr_description: PR description.

        Returns:
            ReviewResult object with analysis results.
        """
        # This is a placeholder implementation
        # In a real implementation, this would call an LLM API
        
        prompt = self.build_prompt(slices, pr_title, pr_description)
        
        # For now, return a mock result
        return ReviewResult(
            summary=f"Analyzed {len(slices)} code slices",
            issues=[],
        )
```

- [ ] **Step 2: 运行现有测试**

Run: `pytest tests/test_llm_analyzer.py -v`
Expected: 所有测试通过

- [ ] **Step 3: Commit**

```bash
git add src/llm_analyzer.py
git commit -m "feat: update LLM analyzer prompt for multi-language support"
```

---

## Task 12: 运行完整测试套件

**Files:**
- None

- [ ] **Step 1: 运行所有测试**

Run: `pytest tests/ -v`
Expected: 所有测试通过

- [ ] **Step 2: 检查测试覆盖率**

Run: `pytest tests/ --cov=src --cov-report=term-missing`
Expected: 覆盖率 >= 80%

- [ ] **Step 3: 运行代码检查**

Run: `ruff check src/ tests/`
Expected: 没有错误

- [ ] **Step 4: 运行类型检查**

Run: `mypy src/`
Expected: 没有类型错误

- [ ] **Step 5: 最终 Commit**

```bash
git add .
git commit -m "feat: complete multi-language support implementation"
```

---

## 完成

实现计划已完成。现在 code-sentinel 支持：
1. Java、Python、TypeScript/JavaScript 多语言 PR 分析
2. 多语言 PR 统一处理，输出一份报告
3. 易于扩展新语言（只需添加新的 LanguageAnalyzer 实现）

**下一步：**
- 测试真实世界的多语言 PR
- 考虑添加更多语言支持（Go、Rust 等）
- 优化 LLM 提示以获得更好的分析结果
