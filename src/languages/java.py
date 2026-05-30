"""Java language analyzer using tree-sitter."""

import re

import tree_sitter_java as tsjava
from tree_sitter import Language, Parser, Tree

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

    def find_function_at_line(self, tree: Tree, line: int) -> tuple[int, int, str]:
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
