"""ContextBuilder — orchestrates context providers and assembles the prompt."""

from .provider import ContextKind, ContextPiece, ContextProvider


class ContextBuilder:
    """Orchestrates context providers and assembles a prioritized prompt string."""

    DEFAULT_MAX_TOKENS = 6000

    _SECTION_HEADERS = {
        ContextKind.PR_INTENT: "## PR 意图",
        ContextKind.DIFF_SLICE: "## 代码变更",
        ContextKind.CALL_CHAIN: "## 调用链上下文",
    }

    def __init__(self, providers: list[ContextProvider], max_context_tokens: int = DEFAULT_MAX_TOKENS):
        self.providers = providers
        self.max_context_tokens = max_context_tokens

    def build(self, changes, repo_path: str, **kwargs) -> str:
        """Build context string from all providers, respecting token budget.

        Args:
            changes: List of FileChange objects.
            repo_path: Repository path or identifier.
            **kwargs: Extra args forwarded to providers (e.g. resolver, pr_info).

        Returns:
            Assembled context string, highest-priority pieces first.
        """
        all_pieces: list[ContextPiece] = []
        for provider in self.providers:
            all_pieces.extend(provider.provide(changes, repo_path, **kwargs))

        if not all_pieces:
            return ""

        all_pieces.sort(key=lambda p: p.priority, reverse=True)

        selected: list[ContextPiece] = []
        remaining = self.max_context_tokens
        for piece in all_pieces:
            if piece.token_count <= remaining:
                selected.append(piece)
                remaining -= piece.token_count

        return self._assemble(selected)

    def _assemble(self, pieces: list[ContextPiece]) -> str:
        """Assemble selected pieces into a formatted prompt string."""
        seen_kinds: set[ContextKind] = set()
        sections: list[str] = []

        for piece in pieces:
            if piece.kind not in seen_kinds:
                seen_kinds.add(piece.kind)
                header = self._SECTION_HEADERS.get(piece.kind, f"## {piece.kind.value}")
                sections.append(header)
                sections.append("")
            sections.append(self._render_piece(piece))
            sections.append("")

        return "\n".join(sections).strip()

    def _render_piece(self, piece: ContextPiece) -> str:
        """Render a single ContextPiece into formatted text."""
        parts: list[str] = []

        if piece.kind == ContextKind.PR_INTENT:
            parts.append(piece.content)

        elif piece.kind == ContextKind.DIFF_SLICE:
            meta = piece.metadata
            parts.append(f"### 文件: {meta.get('file', piece.source)}")
            parts.append(f"函数: {meta.get('function', '')}")
            parts.append(f"行号: {meta.get('start_line', '')}-{meta.get('end_line', '')}")
            diff_hunks = meta.get("diff_hunks", [])
            if diff_hunks:
                parts.append("\n**代码变更 (diff):**")
                parts.append("```diff")
                parts.extend(diff_hunks)
                parts.append("```")
            language = meta.get("language", "")
            parts.append(f"\n**完整函数代码:**")
            parts.append(f"```{language}")
            parts.append(piece.content)
            parts.append("```")

        elif piece.kind == ContextKind.CALL_CHAIN:
            meta = piece.metadata
            direction = meta.get("direction", "unknown")
            label = "被调用" if direction == "callee" else "调用了"
            parts.append(f"### {label}: {meta.get('function', piece.source)}")
            parts.append(f"文件: {meta.get('file', '')}")
            file_path = meta.get("file", "")
            lang = ""
            if file_path.endswith(".py"):
                lang = "python"
            elif file_path.endswith((".ts", ".tsx")):
                lang = "typescript"
            elif file_path.endswith((".js", ".jsx")):
                lang = "javascript"
            elif file_path.endswith(".java"):
                lang = "java"
            parts.append(f"```{lang}")
            parts.append(piece.content)
            parts.append("```")

        return "\n".join(parts)
