"""PRIntentProvider — provides PR description and linked issue context."""
import re
from ..provider import ContextKind, ContextPiece, ContextProvider


class PRIntentProvider(ContextProvider):
    def provide(self, changes, repo_path: str, **kwargs) -> list[ContextPiece]:
        pr_info = kwargs.get("pr_info")
        if not pr_info:
            return []
        linked_issues = self._extract_linked_issues(pr_info.description)
        content_parts = [f"## PR #{pr_info.number}: {pr_info.title}", "", pr_info.description]
        if linked_issues:
            content_parts.extend(["", f"关联 Issue: {', '.join(f'#{i}' for i in linked_issues)}"])
        content = "\n".join(content_parts)
        return [ContextPiece(kind=ContextKind.PR_INTENT, source=f"PR #{pr_info.number}",
                            content=content, token_count=len(content) // 4, priority=10,
                            metadata={"pr_number": pr_info.number, "pr_title": pr_info.title,
                                      "linked_issues": linked_issues})]

    def _extract_linked_issues(self, description: str) -> list[int]:
        if not description:
            return []
        plain_refs = re.findall(r"#(\d+)", description)
        return sorted(int(n) for n in set(plain_refs))
