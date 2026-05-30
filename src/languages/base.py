"""Base class for language-specific code analyzers."""

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass

from tree_sitter import Tree

# Note: CodeSlice will replace ContextSlice from context_slicer.py when
# JavaContextSlicer is refactored to extend LanguageAnalyzer in a future task.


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

    @classmethod
    def supports_file(cls, filename: str) -> bool:
        """检查是否支持该文件。

        Args:
            filename: 文件名。

        Returns:
            如果支持该文件返回 True。
        """
        return any(filename.endswith(ext) for ext in cls.FILE_EXTENSIONS)
