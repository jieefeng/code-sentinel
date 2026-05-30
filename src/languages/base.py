"""Base class for language-specific code analyzers."""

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

    @abstractmethod
    def extract_changed_lines(self, patch: str) -> list[int]:
        """从 diff patch 中提取变更的行号。

        Args:
            patch: Unified diff patch 字符串。

        Returns:
            变更行号列表（0-indexed）。
        """
        pass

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
