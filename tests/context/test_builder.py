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
    p1 = Mock()
    p1.provide.return_value = [_make_piece(ContextKind.DIFF_SLICE, 8, 10, "slice1")]
    p2 = Mock()
    p2.provide.return_value = [_make_piece(ContextKind.CALL_CHAIN, 6, 10, "chain1")]
    builder = ContextBuilder(providers=[p1, p2], max_context_tokens=1000)
    result = builder.build([], repo_path="/tmp")
    assert "slice1" in result
    assert "chain1" in result


def test_builder_returns_empty_string_with_no_pieces():
    provider = Mock()
    provider.provide.return_value = []
    builder = ContextBuilder(providers=[provider], max_context_tokens=1000)
    assert builder.build([], repo_path="/tmp") == ""
