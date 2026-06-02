"""Tests for CallChainProvider."""
from unittest.mock import Mock
from src.context.provider import ContextKind
from src.context.providers.call_chain import CallChainProvider
from src.models import FileChange


def _make_change(filename, content, patch=""):
    return FileChange(filename=filename, status="modified", patch=patch, content=content, language="python")


def test_finds_callee_in_same_file():
    code = "def bar(x):\n    return x * 2\n\ndef foo():\n    result = bar(10)\n    return result\n"
    patch = "@@ -5,1 +5,1 @@\n-    result = bar(10)\n+    result = bar(20)"
    change = _make_change("main.py", code, patch)

    mock_registry = Mock()
    mock_analyzer = Mock()
    mock_analyzer.slice_file.return_value = [
        Mock(file="main.py", function_name="foo",
             function_code="def foo():\n    result = bar(10)\n    return result",
             start_line=4, end_line=6)
    ]

    import tree_sitter_python as tspython
    from tree_sitter import Language, Parser
    mock_analyzer.parser = Parser(Language(tspython.language()))
    mock_registry.get_analyzer_for_file.return_value = mock_analyzer

    provider = CallChainProvider(language_registry=mock_registry)
    pieces = provider.provide([change], repo_path="/tmp")

    callee_pieces = [p for p in pieces if p.metadata.get("direction") == "callee"]
    assert len(callee_pieces) >= 1
    assert callee_pieces[0].metadata["function"] == "bar"
    assert callee_pieces[0].kind == ContextKind.CALL_CHAIN
    assert callee_pieces[0].priority == 6


def test_returns_empty_when_no_changes():
    provider = CallChainProvider()
    assert provider.provide([], repo_path="/tmp") == []


def test_returns_empty_when_content_missing():
    change = FileChange(filename="main.py", status="modified", patch="@@ -1,1 +1,2 @@", content=None)
    provider = CallChainProvider()
    assert provider.provide([change], repo_path="/tmp") == []


def test_finds_callee_in_another_file():
    main_code = "from utils import bar\n\ndef foo():\n    result = bar(10)\n    return result\n"
    utils_code = "def bar(x):\n    return x * 2\n"
    patch = "@@ -4,1 +4,1 @@\n-    result = bar(10)\n+    result = bar(20)"
    change = _make_change("main.py", main_code, patch)

    mock_resolver = Mock()
    mock_resolver.get_content.side_effect = lambda path: utils_code if path == "utils.py" else None

    mock_registry = Mock()
    mock_analyzer = Mock()
    mock_analyzer.slice_file.return_value = [
        Mock(file="main.py", function_name="foo",
             function_code="def foo():\n    result = bar(10)\n    return result",
             start_line=3, end_line=5)
    ]

    import tree_sitter_python as tspython
    from tree_sitter import Language, Parser
    mock_analyzer.parser = Parser(Language(tspython.language()))
    mock_registry.get_analyzer_for_file.return_value = mock_analyzer

    provider = CallChainProvider(language_registry=mock_registry)
    pieces = provider.provide([change], repo_path="/tmp", resolver=mock_resolver)

    callee_pieces = [p for p in pieces if p.metadata.get("direction") == "callee"]
    bar_pieces = [p for p in callee_pieces if p.metadata.get("function") == "bar"]
    assert len(bar_pieces) >= 1
    assert bar_pieces[0].metadata["file"] == "utils.py"
