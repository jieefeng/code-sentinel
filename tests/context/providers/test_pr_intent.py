"""Tests for PRIntentProvider."""
from src.context.provider import ContextKind
from src.context.providers.pr_intent import PRIntentProvider
from src.models import FileChange, PRInfo


def test_pr_intent_provider_with_pr_info():
    pr_info = PRInfo(owner="o", repo="r", number=42,
                     title="feat: add user authentication",
                     description="Implement JWT auth.\n\nCloses #38")
    provider = PRIntentProvider()
    pieces = provider.provide(
        [FileChange(filename="a.py", status="modified", patch="@@ -1,1 +1,2 @@\n+x")],
        repo_path="/tmp", pr_info=pr_info)
    assert len(pieces) == 1
    assert pieces[0].kind == ContextKind.PR_INTENT
    assert pieces[0].priority == 10
    assert "feat: add user authentication" in pieces[0].content
    assert pieces[0].source == "PR #42"


def test_pr_intent_provider_returns_empty_without_pr_info():
    assert PRIntentProvider().provide([], repo_path="/tmp") == []


def test_pr_intent_provider_with_linked_issues():
    pr_info = PRInfo(owner="o", repo="r", number=1, title="fix: bug", description="Fixes #10\nRelates to #20")
    pieces = PRIntentProvider().provide([], repo_path="/tmp", pr_info=pr_info)
    assert len(pieces) == 1
    assert "#10" in pieces[0].content
    assert pieces[0].metadata["linked_issues"] == [10, 20]
