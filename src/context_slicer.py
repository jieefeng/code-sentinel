"""Context slicer using tree-sitter for Java code analysis."""

from dataclasses import dataclass

import tree_sitter_java as tsjava
from tree_sitter import Language, Parser

from .models import FileChange


@dataclass
class ContextSlice:
    """A slice of code context around a change."""
    file: str
    method_name: str
    method_code: str
    start_line: int
    end_line: int
    token_count: int


class JavaContextSlicer:
    """Extract Java method context using tree-sitter AST parsing."""

    MAX_TOKENS = 4000  # Token budget per file

    def __init__(self):
        """Initialize the Java context slicer."""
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
                import re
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

    def find_method_at_line(self, tree, line: int) -> tuple[int, int, str]:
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

    def slice_file(self, change: FileChange, content: str) -> list[ContextSlice]:
        """Extract context slices for a file based on its changes.

        Args:
            change: FileChange object with patch information.
            content: Full file content.

        Returns:
            List of ContextSlice objects.
        """
        if not content or not change.patch:
            return []

        # Parse the file
        tree = self.parser.parse(bytes(content, "utf-8"))

        # Get changed lines
        changed_lines = self.extract_changed_lines(change.patch)
        if not changed_lines:
            return []

        # Find methods containing changed lines
        methods = {}  # (start, end) -> method_name
        for line in changed_lines:
            start, end, name = self.find_method_at_line(tree, line)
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

            slices.append(ContextSlice(
                file=change.filename,
                method_name=method_name,
                method_code=method_code,
                start_line=start + 1,  # Convert to 1-indexed
                end_line=end + 1,
                token_count=token_count,
            ))
            total_tokens += token_count

        return slices
