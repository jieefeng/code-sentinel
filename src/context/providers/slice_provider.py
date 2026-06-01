"""SliceProvider wrapping existing ContextSlicer."""
from ..provider import ContextKind, ContextPiece, ContextProvider
from ...context_slicer import ContextSlicer


class SliceProvider(ContextProvider):
    """Provides function-level code slices around diff changes."""

    def __init__(self, slicer: ContextSlicer = None):
        self.slicer = slicer or ContextSlicer()

    def provide(self, changes, repo_path: str, **kwargs) -> list[ContextPiece]:
        code_slices = self.slicer.slice_files(changes)
        pieces = []
        for cs in code_slices:
            pieces.append(ContextPiece(
                kind=ContextKind.DIFF_SLICE,
                source=f"{cs.file}:{cs.function_name}",
                content=cs.function_code,
                token_count=cs.token_count,
                priority=8,
                metadata={"file": cs.file, "function": cs.function_name,
                          "start_line": cs.start_line, "end_line": cs.end_line,
                          "language": cs.language, "diff_hunks": cs.diff_hunks},
            ))
        return pieces
