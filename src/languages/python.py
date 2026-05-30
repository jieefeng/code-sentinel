"""Python language analyzer using tree-sitter."""

import re

import tree_sitter_python as tspython
from tree_sitter import Language, Parser, Tree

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
