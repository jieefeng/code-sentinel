# Context Engineering Enhancement Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Enhance code-sentinel's review depth by adding call chain analysis, cross-file tracking, and PR intent context through a pluggable ContextBuilder architecture.

**Architecture:** New `src/context/` package with `ContextBuilder` orchestrating multiple `ContextProvider` implementations (SliceProvider, CallChainProvider, PRIntentProvider). Each provider produces `ContextPiece` objects that are assembled into the LLM prompt by priority. File content retrieval abstracted behind `FileContentResolver` for local/remote flexibility.

**Tech Stack:** Python 3.10+, tree-sitter (existing), httpx (existing), GitHub REST API

**Design Spec:** `docs/superpowers/specs/2026-06-01-context-engineering-design.md`

---

## File Structure

| File | Action | Responsibility |
|------|--------|---------------|
| `src/context/__init__.py` | Create | Package exports |
| `src/context/provider.py` | Create | `ContextKind`, `ContextPiece`, `ContextProvider` ABC |
| `src/context/resolver.py` | Create | `FileContentResolver` ABC |
| `src/context/resolvers/__init__.py` | Create | Resolver package |
| `src/context/resolvers/local.py` | Create | `LocalFSResolver` |
| `src/context/resolvers/github.py` | Create | `GitHubAPIResolver` |
| `src/context/providers/__init__.py` | Create | Provider package |
| `src/context/providers/slice_provider.py` | Create | `SliceProvider` wrapping `ContextSlicer` |
| `src/context/providers/call_chain.py` | Create | `CallChainProvider` with AST call analysis |
| `src/context/providers/pr_intent.py` | Create | `PRIntentProvider` via GitHub API |
| `src/context/builder.py` | Create | `ContextBuilder` orchestrator |
| `src/llm_analyzer.py` | Modify | Add `analyze_with_context()` method |
| `src/cli.py` | Modify | Add `--depth` option, wire `ContextBuilder` |
| `tests/context/__init__.py` | Create | Test package |
| `tests/context/test_provider.py` | Create | Tests for provider interface |
| `tests/context/test_builder.py` | Create | Tests for ContextBuilder |
| `tests/context/test_resolvers.py` | Create | Tests for resolvers |
| `tests/context/providers/test_slice_provider.py` | Create | Tests for SliceProvider |
| `tests/context/providers/test_call_chain.py` | Create | Tests for CallChainProvider |
| `tests/context/providers/test_pr_intent.py` | Create | Tests for PRIntentProvider |

---

## Task 1: Provider Interface and Data Model

**Files:**
- Create: `src/context/__init__.py`
- Create: `src/context/provider.py`
- Create: `tests/context/__init__.py`
- Create: `tests/context/test_provider.py`

- [ ] **Step 1: Write the failing test for ContextPiece**

```python
# tests/context/test_provider.py
"""Tests for context provider interface and data models."""

from src.context.provider import ContextKind, ContextPiece


def test_context_kind_values():
    """Test ContextKind enum has expected values."""
    assert ContextKind.DIFF_SLICE.value == "diff_slice"
    assert ContextKind.CALL_CHAIN.value == "call_chain"
    assert ContextKind.PR_INTENT.value == "pr_intent"


def test_context_piece_creation():
    """Test creating a ContextPiece with required fields."""
    piece = ContextPiece(
        kind=ContextKind.DIFF_SLICE,
        source="src/auth.py:login",
        content="def login(request):\n    pass",
        token_count=20,
    )
    assert piece.kind == ContextKind.DIFF_SLICE
    assert piece.source == "src/auth.py:login"
    assert piece.token_count == 20
    assert piece.priority == 0
    assert piece.metadata == {}


def test_context_piece_with_optional_fields():
    """Test creating a ContextPiece with optional fields."""
    piece = ContextPiece(
        kind=ContextKind.CALL_CHAIN,
        source="src/utils.py:bar",
        content="def bar(x):\n    return x * 2",
        token_count=15,
        priority=6,
        metadata={"direction": "callee", "depth": 1},
    )
    assert piece.priority == 6
    assert piece.metadata["direction"] == "callee"


def test_context_piece_default_metadata_is_empty_dict():
    """Test that metadata defaults to empty dict, not shared."""
    p1 = ContextPiece(kind=ContextKind.DIFF_SLICE, source="a", content="b", token_count=1)
    p2 = ContextPiece(kind=ContextKind.DIFF_SLICE, source="c", content="d", token_count=1)
    p1.metadata["key"] = "value"
    assert "key" not in p2.metadata
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd D:/AAComputerCourse/AACode/x-engineer/code-sentinel && python -m pytest tests/context/test_provider.py -v`
Expected: FAIL with "ModuleNotFoundError: No module named 'src.context'"

- [ ] **Step 3: Create the package and data models**

```python
# src/context/__init__.py
"""Context engineering package for code-sentinel."""
```

```python
# src/context/provider.py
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd D:/AAComputerCourse/AACode/x-engineer/code-sentinel && python -m pytest tests/context/test_provider.py -v`
Expected: 4 passed

- [ ] **Step 5: Commit**

```bash
git add src/context/__init__.py src/context/provider.py tests/context/__init__.py tests/context/test_provider.py
git commit -m "feat: add ContextProvider interface and data models"
```

---

## Task 2: FileContentResolver Interface and LocalFSResolver

**Files:**
- Create: `src/context/resolver.py`
- Create: `src/context/resolvers/__init__.py`
- Create: `src/context/resolvers/local.py`
- Create: `tests/context/test_resolvers.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/context/test_resolvers.py
"""Tests for file content resolvers."""

import os
import tempfile

from src.context.resolver import FileContentResolver
from src.context.resolvers.local import LocalFSResolver


def test_file_content_resolver_is_abstract():
    """Test that FileContentResolver cannot be instantiated."""
    import pytest
    with pytest.raises(TypeError):
        FileContentResolver()


def test_local_fs_resolver_reads_existing_file():
    """Test reading an existing file."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
        f.write("def hello():\n    return 'world'\n")
        f.flush()
        path = f.name

    try:
        resolver = LocalFSResolver(os.path.dirname(path))
        content = resolver.get_content(os.path.basename(path))
        assert content == "def hello():\n    return 'world'\n"
    finally:
        os.unlink(path)


def test_local_fs_resolver_returns_none_for_missing_file():
    """Test that missing file returns None."""
    resolver = LocalFSResolver("/tmp")
    content = resolver.get_content("nonexistent_file_xyz.py")
    assert content is None


def test_local_fs_resolver_with_relative_path():
    """Test resolver with relative path joining."""
    with tempfile.TemporaryDirectory() as tmpdir:
        filepath = os.path.join(tmpdir, "test.py")
        with open(filepath, "w") as f:
            f.write("x = 1")

        resolver = LocalFSResolver(tmpdir)
        content = resolver.get_content("test.py")
        assert content == "x = 1"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd D:/AAComputerCourse/AACode/x-engineer/code-sentinel && python -m pytest tests/context/test_resolvers.py -v`
Expected: FAIL with "ModuleNotFoundError: No module named 'src.context.resolver'"

- [ ] **Step 3: Create resolver interface and LocalFSResolver**

```python
# src/context/resolver.py
"""File content resolver interface."""

from abc import ABC, abstractmethod
from typing import Optional


class FileContentResolver(ABC):
    """Abstract interface for retrieving file content."""

    @abstractmethod
    def get_content(self, file_path: str) -> Optional[str]:
        """Get the content of a file.

        Args:
            file_path: Path to the file (relative to repo root).

        Returns:
            File content as string, or None if not found.
        """
        pass
```

```python
# src/context/resolvers/__init__.py
"""File content resolvers."""
```

```python
# src/context/resolvers/local.py
"""Local filesystem resolver."""

import logging
import os
from typing import Optional

from ..resolver import FileContentResolver

logger = logging.getLogger(__name__)


class LocalFSResolver(FileContentResolver):
    """Resolve file content from the local filesystem."""

    def __init__(self, repo_path: str):
        """Initialize with the repository root path.

        Args:
            repo_path: Absolute path to the repository root.
        """
        self.repo_path = repo_path

    def get_content(self, file_path: str) -> Optional[str]:
        """Read file content from the local filesystem.

        Args:
            file_path: Relative path from repo root.

        Returns:
            File content as string, or None if file not found.
        """
        full_path = os.path.join(self.repo_path, file_path)
        try:
            with open(full_path, "r", encoding="utf-8") as f:
                return f.read()
        except (FileNotFoundError, PermissionError, UnicodeDecodeError) as e:
            logger.debug(f"Could not read {full_path}: {e}")
            return None
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd D:/AAComputerCourse/AACode/x-engineer/code-sentinel && python -m pytest tests/context/test_resolvers.py -v`
Expected: 4 passed

- [ ] **Step 5: Commit**

```bash
git add src/context/resolver.py src/context/resolvers/__init__.py src/context/resolvers/local.py tests/context/test_resolvers.py
git commit -m "feat: add FileContentResolver interface and LocalFSResolver"
```

---

## Task 3: GitHubAPIResolver

**Files:**
- Create: `src/context/resolvers/github.py`
- Modify: `tests/context/test_resolvers.py`

- [ ] **Step 1: Write the failing tests**

Append to `tests/context/test_resolvers.py`:

```python
from unittest.mock import Mock
from src.context.resolvers.github import GitHubAPIResolver


def test_github_resolver_reads_file():
    """Test reading a file via GitHub API."""
    import base64

    mock_client = Mock()
    mock_response = Mock()
    content_b64 = base64.b64encode(b"def foo(): pass").decode()
    mock_response.json.return_value = {"content": content_b64}
    mock_response.raise_for_status = Mock()
    mock_client.session.get.return_value = mock_response

    resolver = GitHubAPIResolver(mock_client, "owner", "repo", "abc123")
    content = resolver.get_content("src/foo.py")

    assert content == "def foo(): pass"
    mock_client.session.get.assert_called_once()


def test_github_resolver_returns_none_on_error():
    """Test that API errors return None."""
    mock_client = Mock()
    mock_client.session.get.side_effect = Exception("Not Found")

    resolver = GitHubAPIResolver(mock_client, "owner", "repo", "abc123")
    content = resolver.get_content("missing.py")
    assert content is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd D:/AAComputerCourse/AACode/x-engineer/code-sentinel && python -m pytest tests/context/test_resolvers.py::test_github_resolver_reads_file -v`
Expected: FAIL with "ModuleNotFoundError: No module named 'src.context.resolvers.github'"

- [ ] **Step 3: Implement GitHubAPIResolver**

```python
# src/context/resolvers/github.py
"""GitHub API file content resolver."""

import base64
import logging
from typing import Optional

from ..resolver import FileContentResolver

logger = logging.getLogger(__name__)


class GitHubAPIResolver(FileContentResolver):
    """Resolve file content from GitHub API."""

    def __init__(self, github_client, owner: str, repo: str, ref: str):
        """Initialize with GitHub client and repo info.

        Args:
            github_client: GitHubClient instance with session.
            owner: Repository owner.
            repo: Repository name.
            ref: Git reference (branch, SHA).
        """
        self.github_client = github_client
        self.owner = owner
        self.repo = repo
        self.ref = ref

    def get_content(self, file_path: str) -> Optional[str]:
        """Fetch file content from GitHub API.

        Args:
            file_path: Path relative to repo root.

        Returns:
            File content as string, or None if not found.
        """
        url = f"{self.github_client.BASE_URL}/repos/{self.owner}/{self.repo}/contents/{file_path}"
        params = {"ref": self.ref}
        try:
            response = self.github_client.session.get(url, params=params)
            response.raise_for_status()
            data = response.json()
            return base64.b64decode(data["content"]).decode("utf-8")
        except Exception as e:
            logger.debug(f"Could not fetch {file_path} from GitHub: {e}")
            return None
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd D:/AAComputerCourse/AACode/x-engineer/code-sentinel && python -m pytest tests/context/test_resolvers.py -v`
Expected: 6 passed

- [ ] **Step 5: Commit**

```bash
git add src/context/resolvers/github.py tests/context/test_resolvers.py
git commit -m "feat: add GitHubAPIResolver for remote file content"
```

---

## Task 4: SliceProvider

**Files:**
- Create: `src/context/providers/__init__.py`
- Create: `src/context/providers/slice_provider.py`
- Create: `tests/context/providers/__init__.py`
- Create: `tests/context/providers/test_slice_provider.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/context/providers/__init__.py
```

```python
# tests/context/providers/test_slice_provider.py
"""Tests for SliceProvider."""

from unittest.mock import Mock

from src.context.provider import ContextKind
from src.context.providers.slice_provider import SliceProvider
from src.languages.base import CodeSlice
from src.models import FileChange


def test_slice_provider_converts_code_slices_to_context_pieces():
    """Test that SliceProvider wraps ContextSlicer output."""
    mock_slicer = Mock()
    mock_slicer.slice_files.return_value = [
        CodeSlice(
            file="src/auth.py",
            function_name="login",
            function_code="def login(request):\n    pass",
            start_line=10,
            end_line=15,
            token_count=20,
            language="python",
            diff_hunks=["@@ -10,3 +10,5 @@\n+new line"],
        )
    ]

    provider = SliceProvider(slicer=mock_slicer)
    changes = [
        FileChange(filename="src/auth.py", status="modified", patch="@@ -10,3 +10,5 @@", content="full", language="python")
    ]

    pieces = provider.provide(changes, repo_path="/tmp/repo")

    assert len(pieces) == 1
    assert pieces[0].kind == ContextKind.DIFF_SLICE
    assert pieces[0].source == "src/auth.py:login"
    assert pieces[0].priority == 8
    assert "def login" in pieces[0].content
    assert pieces[0].metadata["language"] == "python"


def test_slice_provider_returns_empty_when_no_slices():
    """Test empty output when slicer returns nothing."""
    mock_slicer = Mock()
    mock_slicer.slice_files.return_value = []

    provider = SliceProvider(slicer=mock_slicer)
    pieces = provider.provide([], repo_path="/tmp/repo")

    assert pieces == []
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd D:/AAComputerCourse/AACode/x-engineer/code-sentinel && python -m pytest tests/context/providers/test_slice_provider.py -v`
Expected: FAIL with "ModuleNotFoundError"

- [ ] **Step 3: Implement SliceProvider**

```python
# src/context/providers/__init__.py
"""Context providers."""
```

```python
# src/context/providers/slice_provider.py
"""SliceProvider wrapping existing ContextSlicer."""

from ..provider import ContextKind, ContextPiece, ContextProvider
from ...context_slicer import ContextSlicer


class SliceProvider(ContextProvider):
    """Provides function-level code slices around diff changes.

    Wraps the existing ContextSlicer + LanguageAnalyzer pipeline.
    """

    def __init__(self, slicer: ContextSlicer = None):
        """Initialize with an optional ContextSlicer.

        Args:
            slicer: ContextSlicer instance. If None, creates a default one.
        """
        self.slicer = slicer or ContextSlicer()

    def provide(self, changes, repo_path: str, **kwargs) -> list[ContextPiece]:
        """Extract code slices from changed files.

        Args:
            changes: List of FileChange objects.
            repo_path: Repository root path (unused, slices come from change.content).

        Returns:
            List of ContextPiece objects for function-level code.
        """
        code_slices = self.slicer.slice_files(changes)

        pieces = []
        for cs in code_slices:
            pieces.append(ContextPiece(
                kind=ContextKind.DIFF_SLICE,
                source=f"{cs.file}:{cs.function_name}",
                content=cs.function_code,
                token_count=cs.token_count,
                priority=8,
                metadata={
                    "file": cs.file,
                    "function": cs.function_name,
                    "start_line": cs.start_line,
                    "end_line": cs.end_line,
                    "language": cs.language,
                    "diff_hunks": cs.diff_hunks,
                },
            ))

        return pieces
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd D:/AAComputerCourse/AACode/x-engineer/code-sentinel && python -m pytest tests/context/providers/test_slice_provider.py -v`
Expected: 2 passed

- [ ] **Step 5: Commit**

```bash
git add src/context/providers/__init__.py src/context/providers/slice_provider.py tests/context/providers/__init__.py tests/context/providers/test_slice_provider.py
git commit -m "feat: add SliceProvider wrapping existing ContextSlicer"
```

---

## Task 5: CallChainProvider — Same-File Call Analysis

**Files:**
- Create: `src/context/providers/call_chain.py`
- Create: `tests/context/providers/test_call_chain.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/context/providers/test_call_chain.py
"""Tests for CallChainProvider."""

from unittest.mock import Mock

from src.context.provider import ContextKind
from src.context.providers.call_chain import CallChainProvider
from src.models import FileChange


def _make_change(filename: str, content: str, patch: str = "") -> FileChange:
    """Helper to create a FileChange."""
    return FileChange(filename=filename, status="modified", patch=patch, content=content, language="python")


def test_finds_callee_in_same_file():
    """Test finding a function called by a changed function."""
    code = """\
def bar(x):
    return x * 2

def foo():
    result = bar(10)
    return result
"""
    # patch marks line 5 (result = bar(10)) as changed
    patch = "@@ -5,1 +5,1 @@\n-    result = bar(10)\n+    result = bar(20)"
    change = _make_change("main.py", code, patch)

    mock_registry = Mock()
    mock_analyzer = Mock()
    # Return a slice for foo() at lines 4-6
    mock_analyzer.slice_file.return_value = [
        Mock(
            file="main.py",
            function_name="foo",
            function_code="def foo():\n    result = bar(10)\n    return result",
            start_line=4,
            end_line=6,
        )
    ]
    mock_registry.get_analyzer_for_file.return_value = mock_analyzer

    provider = CallChainProvider(language_registry=mock_registry)
    pieces = provider.provide([change], repo_path="/tmp")

    # Should find bar() as a callee
    callee_pieces = [p for p in pieces if p.metadata.get("direction") == "callee"]
    assert len(callee_pieces) >= 1
    assert callee_pieces[0].metadata["function"] == "bar"
    assert callee_pieces[0].kind == ContextKind.CALL_CHAIN
    assert callee_pieces[0].priority == 6


def test_returns_empty_when_no_changes():
    """Test empty output with no changes."""
    provider = CallChainProvider()
    pieces = provider.provide([], repo_path="/tmp")
    assert pieces == []


def test_returns_empty_when_content_missing():
    """Test empty output when file content is None."""
    change = FileChange(filename="main.py", status="modified", patch="@@ -1,1 +1,2 @@", content=None)
    provider = CallChainProvider()
    pieces = provider.provide([change], repo_path="/tmp")
    assert pieces == []
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd D:/AAComputerCourse/AACode/x-engineer/code-sentinel && python -m pytest tests/context/providers/test_call_chain.py -v`
Expected: FAIL with "ModuleNotFoundError"

- [ ] **Step 3: Implement CallChainProvider**

```python
# src/context/providers/call_chain.py
"""CallChainProvider — analyze function call relationships."""

import logging
from typing import Optional

from tree_sitter import Tree

from ..provider import ContextKind, ContextPiece, ContextProvider
from ...languages.registry import LanguageRegistry
from ..resolver import FileContentResolver

logger = logging.getLogger(__name__)

MAX_FUNCTION_TOKENS = 300
MAX_RELATED_FUNCTIONS = 10


class CallChainProvider(ContextProvider):
    """Provides context from function call relationships.

    For each changed function, finds:
    - Functions it calls (callees) in the same file
    - Cross-file callees resolved via import + FileContentResolver
    """

    def __init__(self, language_registry: LanguageRegistry = None):
        self.language_registry = language_registry or LanguageRegistry()

    def provide(self, changes, repo_path: str, **kwargs) -> list[ContextPiece]:
        resolver: Optional[FileContentResolver] = kwargs.get("resolver")
        pieces: list[ContextPiece] = []
        seen_functions: set[str] = set()

        for change in changes:
            if not change.content or not change.patch:
                continue

            analyzer = self.language_registry.get_analyzer_for_file(change.filename)
            if not analyzer:
                continue

            code_slices = analyzer.slice_file(change.filename, change.content, change.patch)
            if not code_slices:
                continue

            parser = analyzer.parser
            tree = parser.parse(bytes(change.content, "utf-8"))

            for cs in code_slices:
                func_key = f"{change.filename}:{cs.function_name}"
                if func_key in seen_functions:
                    continue
                seen_functions.add(func_key)

                call_targets = self._extract_call_targets(tree, cs.start_line - 1, cs.end_line - 1)

                for target_name in call_targets:
                    if len(pieces) >= MAX_RELATED_FUNCTIONS:
                        break

                    # Same-file lookup
                    target_info = self._find_function_by_name(tree, target_name, change.content)
                    if target_info:
                        t_start, t_end, t_code = target_info
                        key = f"{change.filename}:{target_name}"
                        if key not in seen_functions:
                            seen_functions.add(key)
                            token_count = len(t_code) // 4
                            if token_count <= MAX_FUNCTION_TOKENS:
                                pieces.append(ContextPiece(
                                    kind=ContextKind.CALL_CHAIN,
                                    source=f"{change.filename}:{target_name}",
                                    content=t_code,
                                    token_count=token_count,
                                    priority=6,
                                    metadata={
                                        "direction": "callee",
                                        "depth": 1,
                                        "file": change.filename,
                                        "function": target_name,
                                        "start_line": t_start + 1,
                                        "end_line": t_end + 1,
                                    },
                                ))
                    elif resolver:
                        # Cross-file resolution via imports
                        cross_file_info = self._resolve_cross_file_call(
                            tree, target_name, change.filename, resolver
                        )
                        if cross_file_info:
                            ext_file, ext_code = cross_file_info
                            key = f"{ext_file}:{target_name}"
                            if key not in seen_functions:
                                seen_functions.add(key)
                                token_count = len(ext_code) // 4
                                if token_count <= MAX_FUNCTION_TOKENS:
                                    pieces.append(ContextPiece(
                                        kind=ContextKind.CALL_CHAIN,
                                        source=f"{ext_file}:{target_name}",
                                        content=ext_code,
                                        token_count=token_count,
                                        priority=6,
                                        metadata={
                                            "direction": "callee",
                                            "depth": 1,
                                            "file": ext_file,
                                            "function": target_name,
                                        },
                                    ))

        return pieces

    def _extract_call_targets(self, tree: Tree, func_start: int, func_end: int) -> list[str]:
        targets = []

        def visit(node):
            node_line = node.start_point[0]
            if node_line < func_start or node_line > func_end:
                if node.end_point[0] < func_start:
                    return
                for child in node.children:
                    visit(child)
                return

            if node.type == "call":
                func_node = node.children[0] if node.children else None
                if func_node:
                    if func_node.type == "identifier":
                        targets.append(func_node.text.decode("utf-8"))
                    elif func_node.type == "attribute":
                        for child in func_node.children:
                            if child.type == "identifier":
                                targets.append(child.text.decode("utf-8"))
                                break

            for child in node.children:
                visit(child)

        visit(tree.root_node)
        return targets

    def _find_function_by_name(self, tree: Tree, name: str, content: str) -> Optional[tuple[int, int, str]]:
        lines = content.split("\n")

        def visit(node) -> Optional[tuple[int, int, str]]:
            if node.type == "function_definition":
                func_name = ""
                for child in node.children:
                    if child.type == "identifier":
                        func_name = child.text.decode("utf-8")
                        break
                if func_name == name:
                    start = node.start_point[0]
                    end = node.end_point[0]
                    code = "\n".join(lines[start:end + 1])
                    return (start, end, code)

            for child in node.children:
                result = visit(child)
                if result:
                    return result
            return None

        return visit(tree.root_node)

    def _resolve_cross_file_call(
        self, tree: Tree, func_name: str, current_file: str, resolver: FileContentResolver
    ) -> Optional[tuple[str, str]]:
        imports = self._parse_imports(tree)

        for import_info in imports:
            if func_name in import_info.get("names", []):
                module_path = import_info["module_path"]
                if module_path:
                    content = resolver.get_content(module_path)
                    if content:
                        analyzer = self.language_registry.get_analyzer_for_file(module_path)
                        if analyzer:
                            target_parser = analyzer.parser
                            target_tree = target_parser.parse(bytes(content, "utf-8"))
                            result = self._find_function_by_name(target_tree, func_name, content)
                            if result:
                                _, _, code = result
                                return (module_path, code)
        return None

    def _parse_imports(self, tree: Tree) -> list[dict]:
        imports = []

        def visit(node):
            if node.type == "import_from_statement":
                module_name = ""
                names = []
                for child in node.children:
                    if child.type == "dotted_name" and not module_name:
                        module_name = child.text.decode("utf-8")
                    elif child.type == "import_list":
                        for sub in child.children:
                            if sub.type == "dotted_name":
                                names.append(sub.text.decode("utf-8").split(".")[-1])
                            elif sub.type == "identifier":
                                names.append(sub.text.decode("utf-8"))
                if module_name:
                    module_path = module_name.replace(".", "/") + ".py"
                    imports.append({"module_path": module_path, "names": names})

            elif node.type == "import_statement":
                for child in node.children:
                    if child.type == "dotted_name":
                        module_name = child.text.decode("utf-8")
                        module_path = module_name.replace(".", "/") + ".py"
                        imports.append({"module_path": module_path, "names": []})

            for child in node.children:
                visit(child)

        visit(tree.root_node)
        return imports
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd D:/AAComputerCourse/AACode/x-engineer/code-sentinel && python -m pytest tests/context/providers/test_call_chain.py -v`
Expected: 3 passed

- [ ] **Step 5: Commit**

```bash
git add src/context/providers/call_chain.py tests/context/providers/test_call_chain.py
git commit -m "feat: add CallChainProvider with same-file and cross-file call analysis"
```

---

## Task 6: PRIntentProvider

**Files:**
- Create: `src/context/providers/pr_intent.py`
- Create: `tests/context/providers/test_pr_intent.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/context/providers/test_pr_intent.py
"""Tests for PRIntentProvider."""

from src.context.provider import ContextKind
from src.context.providers.pr_intent import PRIntentProvider
from src.models import FileChange, PRInfo


def test_pr_intent_provider_with_pr_info():
    pr_info = PRInfo(
        owner="testowner", repo="testrepo", number=42,
        title="feat: add user authentication",
        description="Implement JWT auth with login and token refresh.\n\nCloses #38",
    )
    provider = PRIntentProvider()
    pieces = provider.provide(
        [FileChange(filename="a.py", status="modified", patch="@@ -1,1 +1,2 @@\n+x")],
        repo_path="/tmp", pr_info=pr_info,
    )
    assert len(pieces) == 1
    assert pieces[0].kind == ContextKind.PR_INTENT
    assert pieces[0].priority == 10
    assert "feat: add user authentication" in pieces[0].content
    assert pieces[0].source == "PR #42"


def test_pr_intent_provider_returns_empty_without_pr_info():
    provider = PRIntentProvider()
    pieces = provider.provide([], repo_path="/tmp")
    assert pieces == []


def test_pr_intent_provider_with_linked_issues():
    pr_info = PRInfo(owner="o", repo="r", number=1, title="fix: bug", description="Fixes #10\nRelates to #20")
    provider = PRIntentProvider()
    pieces = provider.provide([], repo_path="/tmp", pr_info=pr_info)
    assert len(pieces) == 1
    assert "#10" in pieces[0].content
    assert pieces[0].metadata["linked_issues"] == [10, 20]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd D:/AAComputerCourse/AACode/x-engineer/code-sentinel && python -m pytest tests/context/providers/test_pr_intent.py -v`
Expected: FAIL with "ModuleNotFoundError"

- [ ] **Step 3: Implement PRIntentProvider**

```python
# src/context/providers/pr_intent.py
"""PRIntentProvider — provides PR description and linked issue context."""

import re
from ..provider import ContextKind, ContextPiece, ContextProvider


class PRIntentProvider(ContextProvider):
    """Provides PR intent context from PR metadata."""

    def provide(self, changes, repo_path: str, **kwargs) -> list[ContextPiece]:
        pr_info = kwargs.get("pr_info")
        if not pr_info:
            return []

        linked_issues = self._extract_linked_issues(pr_info.description)

        content_parts = [
            f"## PR #{pr_info.number}: {pr_info.title}",
            "",
            pr_info.description,
        ]
        if linked_issues:
            content_parts.append("")
            content_parts.append(f"关联 Issue: {', '.join(f'#{i}' for i in linked_issues)}")

        content = "\n".join(content_parts)
        token_count = len(content) // 4

        return [ContextPiece(
            kind=ContextKind.PR_INTENT,
            source=f"PR #{pr_info.number}",
            content=content,
            token_count=token_count,
            priority=10,
            metadata={"pr_number": pr_info.number, "pr_title": pr_info.title, "linked_issues": linked_issues},
        )]

    def _extract_linked_issues(self, description: str) -> list[int]:
        if not description:
            return []
        pattern = r"(?:#|fixes|closes|resolves)\s*#(\d+)"
        matches = re.findall(pattern, description, re.IGNORECASE)
        plain_refs = re.findall(r"#(\d+)", description)
        all_refs = set(matches) | set(plain_refs)
        return sorted(int(n) for n in all_refs)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd D:/AAComputerCourse/AACode/x-engineer/code-sentinel && python -m pytest tests/context/providers/test_pr_intent.py -v`
Expected: 3 passed

- [ ] **Step 5: Commit**

```bash
git add src/context/providers/pr_intent.py tests/context/providers/test_pr_intent.py
git commit -m "feat: add PRIntentProvider for PR description context"
```

---

## Task 7: ContextBuilder

**Files:**
- Create: `src/context/builder.py`
- Create: `tests/context/test_builder.py`

- [ ] **Step 1: Write the failing tests**

```python
# tests/context/test_builder.py
"""Tests for ContextBuilder."""

from unittest.mock import Mock
from src.context.builder import ContextBuilder
from src.context.provider import ContextKind, ContextPiece


def _make_piece(kind, priority, tokens, content="code"):
    return ContextPiece(kind=kind, source="test", content=content, token_count=tokens, priority=priority)


def test_builder_assembles_pieces_by_priority():
    provider = Mock()
    provider.provide.return_value = [
        _make_piece(ContextKind.CALL_CHAIN, 6, 10, "callee_code"),
        _make_piece(ContextKind.DIFF_SLICE, 8, 10, "slice_code"),
        _make_piece(ContextKind.PR_INTENT, 10, 10, "pr_intent"),
    ]
    builder = ContextBuilder(providers=[provider], max_context_tokens=1000)
    result = builder.build([], repo_path="/tmp")
    assert result.index("pr_intent") < result.index("slice_code")
    assert result.index("slice_code") < result.index("callee_code")


def test_builder_respects_token_budget():
    provider = Mock()
    provider.provide.return_value = [
        _make_piece(ContextKind.PR_INTENT, 10, 100, "intent"),
        _make_piece(ContextKind.DIFF_SLICE, 8, 200, "slice"),
        _make_piece(ContextKind.CALL_CHAIN, 6, 800, "chain"),
    ]
    builder = ContextBuilder(providers=[provider], max_context_tokens=350)
    result = builder.build([], repo_path="/tmp")
    assert "intent" in result
    assert "slice" in result
    assert "chain" not in result


def test_builder_combines_multiple_providers():
    p1 = Mock(); p1.provide.return_value = [_make_piece(ContextKind.DIFF_SLICE, 8, 10, "slice1")]
    p2 = Mock(); p2.provide.return_value = [_make_piece(ContextKind.CALL_CHAIN, 6, 10, "chain1")]
    builder = ContextBuilder(providers=[p1, p2], max_context_tokens=1000)
    result = builder.build([], repo_path="/tmp")
    assert "slice1" in result
    assert "chain1" in result


def test_builder_returns_empty_string_with_no_pieces():
    provider = Mock(); provider.provide.return_value = []
    builder = ContextBuilder(providers=[provider], max_context_tokens=1000)
    assert builder.build([], repo_path="/tmp") == ""
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd D:/AAComputerCourse/AACode/x-engineer/code-sentinel && python -m pytest tests/context/test_builder.py -v`
Expected: FAIL with "ModuleNotFoundError"

- [ ] **Step 3: Implement ContextBuilder**

```python
# src/context/builder.py
"""ContextBuilder — orchestrates context providers and assembles the prompt."""

from .provider import ContextKind, ContextPiece, ContextProvider


class ContextBuilder:
    """Orchestrates multiple ContextProviders and assembles a context string."""

    DEFAULT_MAX_TOKENS = 6000

    _SECTION_HEADERS = {
        ContextKind.PR_INTENT: "## PR 意图",
        ContextKind.DIFF_SLICE: "## 代码变更",
        ContextKind.CALL_CHAIN: "## 调用链上下文",
    }

    def __init__(self, providers: list[ContextProvider], max_context_tokens: int = DEFAULT_MAX_TOKENS):
        self.providers = providers
        self.max_context_tokens = max_context_tokens

    def build(self, changes, repo_path: str, **kwargs) -> str:
        all_pieces: list[ContextPiece] = []
        for provider in self.providers:
            all_pieces.extend(provider.provide(changes, repo_path, **kwargs))

        if not all_pieces:
            return ""

        all_pieces.sort(key=lambda p: p.priority, reverse=True)

        selected: list[ContextPiece] = []
        remaining = self.max_context_tokens
        for piece in all_pieces:
            if piece.token_count <= remaining:
                selected.append(piece)
                remaining -= piece.token_count

        return self._assemble(selected)

    def _assemble(self, pieces: list[ContextPiece]) -> str:
        seen_kinds: set[ContextKind] = set()
        sections: list[str] = []

        for piece in pieces:
            if piece.kind not in seen_kinds:
                seen_kinds.add(piece.kind)
                header = self._SECTION_HEADERS.get(piece.kind, f"## {piece.kind.value}")
                sections.append(header)
                sections.append("")

            sections.append(self._render_piece(piece))
            sections.append("")

        return "\n".join(sections).strip()

    def _render_piece(self, piece: ContextPiece) -> str:
        parts = []

        if piece.kind == ContextKind.PR_INTENT:
            parts.append(piece.content)

        elif piece.kind == ContextKind.DIFF_SLICE:
            meta = piece.metadata
            parts.append(f"### 文件: {meta.get('file', piece.source)}")
            parts.append(f"函数: {meta.get('function', '')}")
            parts.append(f"行号: {meta.get('start_line', '')}-{meta.get('end_line', '')}")
            diff_hunks = meta.get("diff_hunks", [])
            if diff_hunks:
                parts.append("\n**代码变更 (diff):**")
                parts.append("```diff")
                parts.extend(diff_hunks)
                parts.append("```")
            language = meta.get("language", "")
            parts.append(f"\n**完整函数代码:**")
            parts.append(f"```{language}")
            parts.append(piece.content)
            parts.append("```")

        elif piece.kind == ContextKind.CALL_CHAIN:
            meta = piece.metadata
            direction = meta.get("direction", "unknown")
            label = "被调用" if direction == "callee" else "调用了"
            parts.append(f"### {label}: {meta.get('function', piece.source)}")
            parts.append(f"文件: {meta.get('file', '')}")
            file_path = meta.get("file", "")
            lang = ""
            if file_path.endswith(".py"): lang = "python"
            elif file_path.endswith((".ts", ".tsx")): lang = "typescript"
            elif file_path.endswith((".js", ".jsx")): lang = "javascript"
            elif file_path.endswith(".java"): lang = "java"
            parts.append(f"```{lang}")
            parts.append(piece.content)
            parts.append("```")

        return "\n".join(parts)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd D:/AAComputerCourse/AACode/x-engineer/code-sentinel && python -m pytest tests/context/test_builder.py -v`
Expected: 4 passed

- [ ] **Step 5: Commit**

```bash
git add src/context/builder.py tests/context/test_builder.py
git commit -m "feat: add ContextBuilder with priority-based assembly"
```

---

## Task 8: Integrate ContextBuilder into LLMAnalyzer and CLI

**Files:**
- Modify: `src/llm_analyzer.py`
- Modify: `src/cli.py`

- [ ] **Step 1: Add `analyze_with_context` method to LLMAnalyzer**

Add after the existing `analyze` method in `src/llm_analyzer.py`:

```python
    def analyze_with_context(
        self,
        context: str,
        confidence_threshold: Optional[ConfidenceThreshold] = None,
    ) -> ReviewResult:
        """Analyze using pre-built context string from ContextBuilder."""
        prompt = self._build_enriched_prompt(context)
        response = self.call_llm_api(prompt)
        result = self.parse_response(response)
        if confidence_threshold is not None:
            filtered_issues = self.filter_issues(result.issues, confidence_threshold)
            result = ReviewResult(summary=result.summary, issues=filtered_issues)
        return result

    def _build_enriched_prompt(self, context: str) -> str:
        return f"""# 代码审查任务

{context}

## 审查要求
请分析以上代码变更，识别潜在的问题和改进建议。

**重要**: 请仔细对比 diff 信息：
- 以 `+` 开头的行是本次 PR 新增的代码
- 以 `-` 开头的行是本次 PR 删除的代码
- 以空格开头的行是上下文代码（未修改）

请基于 diff 信息判断：
1. 新增的代码是否正确实现了预期功能
2. 是否存在遗漏的修改
3. 修复是否真正生效

**调用链上下文**: 如果提供了调用链信息，请分析：
1. 变更函数的调用者是否需要同步修改
2. 被调用函数的行为变更是否会影响调用者
3. 跨文件的影响范围

对于每个问题，请提供：
1. 严重程度 (HIGH/MEDIUM/LOW/INFO)
2. 问题分类 (SECURITY/PERFORMANCE/BUG/STYLE/OTHER)
3. 问题标题
4. 详细描述
5. 修复建议
6. 问题位置（文件名和行号）
7. 触发问题的代码片段
8. 所在函数或方法名
9. 该函数对应的 diff 变更片段
10. 置信度 (0.0-1.0)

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
      "location": {{"file": "文件名", "start_line": 10, "end_line": 20}},
      "code_snippet": "10  代码内容",
      "function_name": "ClassName.methodName",
      "diff_hunk": "@@ -10,6 +10,8 @@",
      "confidence": 0.9
    }}
  ]
}}
```"""
```

- [ ] **Step 2: Wire ContextBuilder into CLI**

Add `--depth` option to the `review` command in `src/cli.py`:

```python
@click.option("--depth", default="basic", type=click.Choice(["basic", "full"]),
              help="Analysis depth: basic=existing slices only, full=call chain + PR intent")
```

Replace the context-building and analysis sections with depth-aware logic (see design spec for full integration code).

- [ ] **Step 3: Run all tests to verify no regression**

Run: `cd D:/AAComputerCourse/AACode/x-engineer/code-sentinel && python -m pytest tests/ -v --timeout=30`
Expected: All tests pass

- [ ] **Step 4: Commit**

```bash
git add src/llm_analyzer.py src/cli.py
git commit -m "feat: integrate ContextBuilder into LLMAnalyzer and CLI"
```

---

## Task 9: Integration Test

**Files:**
- Create: `tests/context/test_integration.py`

- [ ] **Step 1: Write integration test**

```python
# tests/context/test_integration.py
"""Integration test for the full context engineering pipeline."""

from unittest.mock import Mock
from src.context.builder import ContextBuilder
from src.context.providers.slice_provider import SliceProvider
from src.context.providers.call_chain import CallChainProvider
from src.context.providers.pr_intent import PRIntentProvider
from src.context.resolver import FileContentResolver
from src.languages.base import CodeSlice
from src.models import FileChange, PRInfo

import tree_sitter_python as tspython
from tree_sitter import Language, Parser


class MockResolver(FileContentResolver):
    def __init__(self, files: dict[str, str]):
        self.files = files
    def get_content(self, file_path: str):
        return self.files.get(file_path)


def test_full_pipeline_with_all_providers():
    main_code = "from utils import calculate\n\ndef process_order(order_id):\n    total = calculate(order_id)\n    return total\n"
    utils_code = "def calculate(order_id):\n    return order_id * 100\n"

    change = FileChange(
        filename="main.py", status="modified",
        patch="@@ -4,1 +4,1 @@\n-    total = calculate(order_id)\n+    total = calculate(order_id + 1)",
        content=main_code, language="python",
    )

    pr_info = PRInfo(owner="test", repo="app", number=7,
                     title="fix: correct order calculation",
                     description="Fixes order ID off-by-one error.\nCloses #5")

    mock_slicer = Mock()
    mock_slicer.slice_files.return_value = [
        CodeSlice(file="main.py", function_name="process_order",
                  function_code="def process_order(order_id):\n    total = calculate(order_id)\n    return total",
                  start_line=3, end_line=5, token_count=30, language="python",
                  diff_hunks=["@@ -4,1 +4,1 @@\n-    total = calculate(order_id)\n+    total = calculate(order_id + 1)"])
    ]

    mock_registry = Mock()
    mock_analyzer = Mock()
    mock_analyzer.slice_file.return_value = mock_slicer.slice_files.return_value
    mock_analyzer.parser = Parser(Language(tspython.language()))
    mock_registry.get_analyzer_for_file.return_value = mock_analyzer

    resolver = MockResolver({"utils.py": utils_code})

    builder = ContextBuilder(
        providers=[PRIntentProvider(), SliceProvider(slicer=mock_slicer), CallChainProvider(language_registry=mock_registry)],
        max_context_tokens=6000,
    )

    context = builder.build([change], repo_path="test/app", resolver=resolver, pr_info=pr_info)

    assert "PR #7" in context
    assert "process_order" in context
    assert "calculate" in context
    assert context.index("PR #7") < context.index("process_order")
```

- [ ] **Step 2: Run all tests**

Run: `cd D:/AAComputerCourse/AACode/x-engineer/code-sentinel && python -m pytest tests/ -v --timeout=30`
Expected: All tests pass

- [ ] **Step 3: Commit**

```bash
git add tests/context/test_integration.py
git commit -m "test: add integration test for context engineering pipeline"
```
