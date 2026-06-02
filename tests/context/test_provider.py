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
