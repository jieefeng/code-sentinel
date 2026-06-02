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
    """Mock resolver returning predefined content."""

    def __init__(self, files: dict[str, str]):
        self.files = files

    def get_content(self, file_path: str):
        return self.files.get(file_path)


def test_full_pipeline_with_all_providers():
    """Test the full pipeline: PR intent + slices + call chain."""
    main_code = "from utils import calculate\n\ndef process_order(order_id):\n    total = calculate(order_id)\n    return total\n"
    utils_code = "def calculate(order_id):\n    return order_id * 100\n"

    change = FileChange(
        filename="main.py",
        status="modified",
        patch="@@ -4,1 +4,1 @@\n-    total = calculate(order_id)\n+    total = calculate(order_id + 1)",
        content=main_code,
        language="python",
    )

    pr_info = PRInfo(
        owner="test", repo="app", number=7,
        title="fix: correct order calculation",
        description="Fixes order ID off-by-one error.\nCloses #5",
    )

    # Mock slicer
    mock_slicer = Mock()
    mock_slicer.slice_files.return_value = [
        CodeSlice(
            file="main.py",
            function_name="process_order",
            function_code="def process_order(order_id):\n    total = calculate(order_id)\n    return total",
            start_line=3,
            end_line=5,
            token_count=30,
            language="python",
            diff_hunks=["@@ -4,1 +4,1 @@\n-    total = calculate(order_id)\n+    total = calculate(order_id + 1)"],
        )
    ]

    # Mock registry for CallChainProvider
    mock_registry = Mock()
    mock_analyzer = Mock()
    mock_analyzer.slice_file.return_value = mock_slicer.slice_files.return_value
    mock_analyzer.parser = Parser(Language(tspython.language()))
    mock_registry.get_analyzer_for_file.return_value = mock_analyzer

    resolver = MockResolver({"utils.py": utils_code})

    # Build context
    builder = ContextBuilder(
        providers=[
            PRIntentProvider(),
            SliceProvider(slicer=mock_slicer),
            CallChainProvider(language_registry=mock_registry),
        ],
        max_context_tokens=6000,
    )

    context = builder.build(
        [change],
        repo_path="test/app",
        resolver=resolver,
        pr_info=pr_info,
    )

    # Verify PR intent is present
    assert "PR #7" in context
    assert "correct order calculation" in context

    # Verify code slices are present
    assert "process_order" in context
    assert "def process_order" in context

    # Verify call chain context is present (calculate from utils.py)
    assert "calculate" in context

    # Verify ordering: PR intent first, then slices, then call chain
    pr_pos = context.index("PR #7")
    slice_pos = context.index("process_order")
    assert pr_pos < slice_pos
