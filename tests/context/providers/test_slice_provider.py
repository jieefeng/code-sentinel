"""Tests for SliceProvider."""
from unittest.mock import Mock
from src.context.provider import ContextKind
from src.context.providers.slice_provider import SliceProvider
from src.languages.base import CodeSlice
from src.models import FileChange


def test_slice_provider_converts_code_slices_to_context_pieces():
    mock_slicer = Mock()
    mock_slicer.slice_files.return_value = [
        CodeSlice(file="src/auth.py", function_name="login",
                  function_code="def login(request):\n    pass",
                  start_line=10, end_line=15, token_count=20, language="python",
                  diff_hunks=["@@ -10,3 +10,5 @@\n+new line"])
    ]
    provider = SliceProvider(slicer=mock_slicer)
    changes = [FileChange(filename="src/auth.py", status="modified", patch="@@ -10,3 +10,5 @@", content="full", language="python")]
    pieces = provider.provide(changes, repo_path="/tmp/repo")
    assert len(pieces) == 1
    assert pieces[0].kind == ContextKind.DIFF_SLICE
    assert pieces[0].source == "src/auth.py:login"
    assert pieces[0].priority == 8
    assert "def login" in pieces[0].content
    assert pieces[0].metadata["language"] == "python"


def test_slice_provider_returns_empty_when_no_slices():
    mock_slicer = Mock()
    mock_slicer.slice_files.return_value = []
    provider = SliceProvider(slicer=mock_slicer)
    assert provider.provide([], repo_path="/tmp/repo") == []
