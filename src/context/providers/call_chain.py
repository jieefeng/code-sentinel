"""CallChainProvider — finds callees and callers around changed functions."""
from __future__ import annotations

import logging
from pathlib import PurePosixPath
from typing import TYPE_CHECKING, Optional

from tree_sitter import Language, Node, Parser

from ..provider import ContextKind, ContextPiece, ContextProvider

if TYPE_CHECKING:
    from ...languages.base import LanguageAnalyzer
    from ...languages.registry import LanguageRegistry
    from ...models import FileChange
    from ...context.resolver import FileContentResolver

logger = logging.getLogger(__name__)

MAX_FUNCTION_TOKENS = 300
MAX_RELATED_FUNCTIONS = 10


class CallChainProvider(ContextProvider):
    """Provides context for functions called by or calling the changed functions."""

    def __init__(self, language_registry: "LanguageRegistry" = None):
        self.language_registry = language_registry

    def provide(self, changes: list["FileChange"], repo_path: str, **kwargs) -> list[ContextPiece]:
        resolver: Optional["FileContentResolver"] = kwargs.get("resolver")
        pieces: list[ContextPiece] = []

        for change in changes:
            if not change.content:
                continue
            pieces.extend(self._analyze_change(change, resolver))

        return pieces[:MAX_RELATED_FUNCTIONS]

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _analyze_change(self, change: "FileChange", resolver: Optional["FileContentResolver"]) -> list[ContextPiece]:
        analyzer = self._get_analyzer(change)
        if not analyzer or not hasattr(analyzer, "parser"):
            return []

        parser: Parser = analyzer.parser
        tree = parser.parse(change.content.encode("utf-8"))
        changed_slices = analyzer.slice_file(change.filename, change.content, change.patch or "")

        pieces: list[ContextPiece] = []
        seen: set[str] = set()

        for cs in changed_slices:
            call_targets = self._extract_call_targets(tree, cs.start_line, cs.end_line, change.content)
            for target_name in call_targets:
                if target_name in seen:
                    continue
                seen.add(target_name)

                # Try same file first
                func_info = self._find_function_by_name(tree, target_name, change.content)
                if func_info:
                    start_line, end_line, func_code = func_info
                    if len(func_code) // 4 > MAX_FUNCTION_TOKENS:
                        continue
                    pieces.append(ContextPiece(
                        kind=ContextKind.CALL_CHAIN,
                        source=f"{change.filename}:{target_name}",
                        content=func_code,
                        token_count=len(func_code) // 4,
                        priority=6,
                        metadata={"file": change.filename, "function": target_name,
                                  "start_line": start_line, "end_line": end_line,
                                  "direction": "callee"},
                    ))
                    continue

                # Try cross-file resolution
                if resolver:
                    cross = self._resolve_cross_file_call(
                        tree, target_name, change.filename, resolver, parser)
                    if cross:
                        file_path, func_code, start_line, end_line = cross
                        if len(func_code) // 4 > MAX_FUNCTION_TOKENS:
                            continue
                        pieces.append(ContextPiece(
                            kind=ContextKind.CALL_CHAIN,
                            source=f"{file_path}:{target_name}",
                            content=func_code,
                            token_count=len(func_code) // 4,
                            priority=6,
                            metadata={"file": file_path, "function": target_name,
                                      "start_line": start_line, "end_line": end_line,
                                      "direction": "callee"},
                        ))

        return pieces

    def _get_analyzer(self, change: "FileChange") -> Optional["LanguageAnalyzer"]:
        if not self.language_registry:
            return None
        return self.language_registry.get_analyzer_for_file(change.filename)

    # ------------------------------------------------------------------
    # AST helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_call_targets(tree: "Tree", func_start: int, func_end: int, content: str) -> list[str]:
        """Walk the AST for call nodes within the given line range."""
        targets: list[str] = []
        content_lines = content.split("\n")

        def _walk(node: Node) -> None:
            if node.type == "call":
                # Check if call is within function range (0-indexed)
                call_line = node.start_point[0]
                if func_start <= call_line <= func_end:
                    func_node = node.child_by_field_name("function")
                    if func_node:
                        name = _resolve_call_name(func_node, content_lines)
                        if name:
                            targets.append(name)
            for child in node.children:
                _walk(child)

        _walk(tree.root_node)
        return targets

    @staticmethod
    def _find_function_by_name(tree: "Tree", name: str, content: str) -> Optional[tuple[int, int, str]]:
        """Find a function definition by name in the AST. Returns (start_line, end_line, code)."""
        content_lines = content.split("\n")

        def _walk(node: Node) -> Optional[tuple[int, int, str]]:
            if node.type == "function_definition":
                name_node = node.child_by_field_name("name")
                if name_node and name_node.text.decode("utf-8") == name:
                    start_line = node.start_point[0]
                    end_line = node.end_point[0]
                    func_code = "\n".join(content_lines[start_line:end_line + 1])
                    return (start_line, end_line, func_code)
            for child in node.children:
                result = _walk(child)
                if result:
                    return result
            return None

        return _walk(tree.root_node)

    @staticmethod
    def _parse_imports(tree: "Tree") -> list[tuple[str, str]]:
        """Parse import statements. Returns list of (module_path, imported_name).

        Handles both `import foo` and `from foo import bar`.
        """
        imports: list[tuple[str, str]] = []

        def _walk(node: Node) -> None:
            if node.type == "import_from_statement":
                # from <module> import <name>
                module_node = node.child_by_field_name("module_name")
                module_name = module_node.text.decode("utf-8") if module_node else ""
                # Collect all imported names
                for child in node.children:
                    if child.type == "dotted_name" and child != module_node:
                        imports.append((module_name, child.text.decode("utf-8")))
                    elif child.type == "aliased_import":
                        name_node = child.child_by_field_name("name")
                        if name_node:
                            imports.append((module_name, name_node.text.decode("utf-8")))
            elif node.type == "import_statement":
                # import foo, import foo.bar
                for child in node.children:
                    if child.type == "dotted_name":
                        full_name = child.text.decode("utf-8")
                        imports.append((full_name, full_name))
            for child in node.children:
                _walk(child)

        _walk(tree.root_node)
        return imports

    @staticmethod
    def _resolve_cross_file_call(
        tree: "Tree",
        func_name: str,
        current_file: str,
        resolver: "FileContentResolver",
        parser: Parser,
    ) -> Optional[tuple[str, str, int, int]]:
        """Resolve a function call to another file via imports.

        Returns (file_path, func_code, start_line, end_line) or None.
        """
        imports = CallChainProvider._parse_imports(tree)

        for module_path, imported_name in imports:
            if imported_name != func_name:
                continue

            # Convert module path to file path
            file_path = _module_to_file_path(module_path, current_file)
            if not file_path or file_path == current_file:
                continue

            content = resolver.get_content(file_path)
            if not content:
                continue

            ext_tree = parser.parse(content.encode("utf-8"))
            func_info = CallChainProvider._find_function_by_name(ext_tree, func_name, content)
            if func_info:
                start_line, end_line, func_code = func_info
                return (file_path, func_code, start_line, end_line)

        return None


# ------------------------------------------------------------------
# Module-level helpers
# ------------------------------------------------------------------

def _resolve_call_name(node: Node, content_lines: list[str]) -> Optional[str]:
    """Extract the simple function name from a call node's function field."""
    if node.type == "identifier":
        return node.text.decode("utf-8")
    if node.type == "attribute":
        # obj.method — return the method part
        attr = node.child_by_field_name("attribute")
        if attr:
            return attr.text.decode("utf-8")
    return None


def _module_to_file_path(module_path: str, current_file: str) -> Optional[str]:
    """Convert a Python module import path to a .py file path."""
    if not module_path:
        return None
    # foo.bar -> foo/bar.py
    parts = module_path.replace(".", "/").split("/")
    file_path = "/".join(parts) + ".py"

    # If current_file has a directory prefix, make the path relative
    current_dir = str(PurePosixPath(current_file).parent)
    if current_dir and current_dir != ".":
        return f"{current_dir}/{file_path}"
    return file_path
