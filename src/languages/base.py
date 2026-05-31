"""Base class for language-specific code analyzers."""

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass

from tree_sitter import Tree

# Note: CodeSlice replaces ContextSlice from context_slicer.py.
# JavaContextSlicer now wraps JavaAnalyzer for backward compatibility.


@dataclass
class CodeSlice:
    """A slice of code context around a change."""
    file: str
    function_name: str
    function_code: str
    start_line: int
    end_line: int
    token_count: int
    language: str


class LanguageAnalyzer(ABC):
    """Abstract base class for language-specific code analyzers."""

    # 子类必须定义这些属性
    LANGUAGE_NAME: str = ""  # 语言名称，如 "python", "java"
    FILE_EXTENSIONS: list[str] = []  # 支持的文件扩展名，如 [".py", ".pyw"]

    MAX_TOKENS: int = 4000  # 每个文件的 token 预算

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

    @abstractmethod
    def find_function_at_line(self, tree: Tree, line: int) -> tuple[int, int, str]:
        """查找包含指定行的函数/方法。

        Args:
            tree: tree-sitter 语法树。
            line: 行号（0-indexed）。

        Returns:
            元组 (start_line, end_line, function_name)，未找到返回 (0, 0, "")。
        """
        pass

    @abstractmethod
    def slice_file(self, filename: str, content: str, patch: str) -> list[CodeSlice]:
        """从文件中提取代码切片。

        Args:
            filename: 文件名。
            content: 文件内容。
            patch: diff patch。

        Returns:
            CodeSlice 对象列表。
        """
        pass

    def _module_level_slices(
        self,
        changed_lines: list[int],
        filename: str,
        lines: list[str],
    ) -> list[CodeSlice]:
        """Extract module-level context slices for lines not inside any function.

        Groups contiguous changed lines into ranges and creates a CodeSlice
        for each range.  Used as a fallback when find_function_at_line returns
        nothing (e.g. import statements, decorators, module-level constants).

        Args:
            changed_lines: 0-indexed line numbers that were modified.
            filename: File path (used in CodeSlice.file).
            lines: Full file content split by newline.

        Returns:
            List of CodeSlice objects for module-level changes.
        """
        if not changed_lines:
            return []

        # Group contiguous lines into ranges
        sorted_lines = sorted(changed_lines)
        ranges: list[tuple[int, int]] = []
        range_start = sorted_lines[0]
        range_end = sorted_lines[0]

        for line in sorted_lines[1:]:
            if line <= range_end + 2:  # Allow 1-line gap
                range_end = line
            else:
                ranges.append((range_start, range_end))
                range_start = line
                range_end = line
        ranges.append((range_start, range_end))

        slices: list[CodeSlice] = []
        total_tokens = 0

        for start, end in ranges:
            # Expand range to include some surrounding context
            ctx_start = max(0, start - 2)
            ctx_end = min(len(lines) - 1, end + 2)

            module_code = "\n".join(lines[ctx_start:ctx_end + 1])
            token_count = len(module_code) // 4

            if total_tokens + token_count > self.MAX_TOKENS:
                break

            slices.append(CodeSlice(
                file=filename,
                function_name="<module>",
                function_code=module_code,
                start_line=ctx_start + 1,  # Convert to 1-indexed
                end_line=ctx_end + 1,
                token_count=token_count,
                language=self.LANGUAGE_NAME,
            ))
            total_tokens += token_count

        return slices

    @classmethod
    def supports_file(cls, filename: str) -> bool:
        """检查是否支持该文件。

        Args:
            filename: 文件名。

        Returns:
            如果支持该文件返回 True。
        """
        return any(filename.endswith(ext) for ext in cls.FILE_EXTENSIONS)
