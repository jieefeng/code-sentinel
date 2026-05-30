"""TypeScript/JavaScript language analyzer using tree-sitter."""

import tree_sitter_typescript as tstypescript
import tree_sitter_javascript as tsjavascript
from tree_sitter import Language, Parser, Tree

from .base import LanguageAnalyzer, CodeSlice

# Node types that represent function/method definitions in TS/JS AST
_FUNCTION_NODE_TYPES = frozenset([
    "function_declaration",
    "method_definition",
    "arrow_function",
    "function",
])


def _extract_function_name(node) -> str:
    """Extract function name from a function AST node.

    Handles:
    - function_declaration: name is an 'identifier' child
    - method_definition: name is a 'property_identifier' child
    - arrow_function in variable declarator: name is sibling 'identifier'
    - arrow_function in public field definition: name is sibling 'property_identifier'

    Args:
        node: tree-sitter node of a function type.

    Returns:
        Function name, or empty string if not found.
    """
    # Check direct children first (function_declaration, method_definition)
    for child in node.children:
        if child.type == "identifier":
            return child.text.decode("utf-8")
        if child.type == "property_identifier":
            return child.text.decode("utf-8")

    # For arrow functions, check parent for variable/field name
    parent = node.parent
    if parent is not None:
        for child in parent.children:
            if child.type == "identifier":
                return child.text.decode("utf-8")
            if child.type == "property_identifier":
                return child.text.decode("utf-8")

    return ""


class TypeScriptAnalyzer(LanguageAnalyzer):
    """TypeScript/JavaScript-specific code analyzer using tree-sitter AST parsing."""

    LANGUAGE_NAME = "typescript"
    FILE_EXTENSIONS = [".ts", ".tsx"]

    def __init__(self):
        """Initialize the TypeScript analyzer."""
        self.parser = Parser(Language(tstypescript.language_typescript()))

    def find_function_at_line(self, tree: Tree, line: int) -> tuple[int, int, str]:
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
            if node.type in _FUNCTION_NODE_TYPES:
                start_row = node.start_point[0]
                end_row = node.end_point[0]

                if start_row <= line <= end_row:
                    function_name = _extract_function_name(node)

                    # Check children for a more specific match (nested functions)
                    for child in node.children:
                        result = find_function(child)
                        if result[2]:  # If a deeper function found
                            return result

                    return start_row, end_row, function_name

            # Check children
            for child in node.children:
                result = find_function(child)
                if result[2]:  # If function found
                    return result

            return 0, 0, ""

        return find_function(root)

    def slice_file(self, filename: str, content: str, patch: str) -> list[CodeSlice]:
        """Extract context slices for a TypeScript file based on its changes.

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
            # Estimate token count (rough: 1 token ~ 4 chars)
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

    def find_function_at_line(self, tree: Tree, line: int) -> tuple[int, int, str]:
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
            if node.type in _FUNCTION_NODE_TYPES:
                start_row = node.start_point[0]
                end_row = node.end_point[0]

                if start_row <= line <= end_row:
                    function_name = _extract_function_name(node)

                    # Check children for a more specific match (nested functions)
                    for child in node.children:
                        result = find_function(child)
                        if result[2]:  # If a deeper function found
                            return result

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
            # Estimate token count (rough: 1 token ~ 4 chars)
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
