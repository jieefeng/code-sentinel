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
    diff_hunks: list[str] = None  # diff 片段，显示哪些行被修改

    def __post_init__(self):
        if self.diff_hunks is None:
            self.diff_hunks = []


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

    def extract_function_diff(self, patch: str, func_start: int, func_end: int) -> list[str]:
        """提取指定函数范围内的 diff 片段。

        Args:
            patch: 完整的 diff patch
            func_start: 函数起始行 (0-indexed)
            func_end: 函数结束行 (0-indexed)

        Returns:
            该函数范围内的 diff 行列表（包含 hunk header）
        """
        if not patch:
            return []

        result = []
        current_line = 0
        in_hunk = False
        hunk_header = ""
        hunk_lines = []
        hunk_start_line = 0

        for line in patch.split("\n"):
            if line.startswith("@@"):
                # 保存之前的 hunk（如果在函数范围内）
                if in_hunk and hunk_lines:
                    # 检查 hunk 是否与函数范围重叠
                    hunk_end = hunk_start_line + len([l for l in hunk_lines if not l.startswith("-")]) - 1
                    if hunk_start_line <= func_end + 1 and hunk_end >= func_start + 1:
                        result.append(hunk_header)
                        result.extend(hunk_lines)

                # 解析新 hunk header
                match = re.search(r"\+(\d+)", line)
                if match:
                    hunk_start_line = int(match.group(1))
                    current_line = hunk_start_line - 1  # Convert to 0-indexed
                    hunk_header = line
                    hunk_lines = []
                    in_hunk = True
            elif in_hunk:
                hunk_lines.append(line)
                if line.startswith("+") or line.startswith(" "):
                    current_line += 1
                # "-" 行不增加 current_line

        # 处理最后一个 hunk
        if in_hunk and hunk_lines:
            hunk_end = hunk_start_line + len([l for l in hunk_lines if not l.startswith("-")]) - 1
            if hunk_start_line <= func_end + 1 and hunk_end >= func_start + 1:
                result.append(hunk_header)
                result.extend(hunk_lines)

        return result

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
