"""Tests for GitHub client."""

import pytest

from src.github_client import GitHubClient


def test_parse_pr_url():
    """Test PR URL parsing."""
    client = GitHubClient()

    # Valid URL
    owner, repo, pr_number = client.parse_pr_url(
        "https://github.com/owner/repo/pull/123"
    )
    assert owner == "owner"
    assert repo == "repo"
    assert pr_number == 123

    # Invalid URL
    with pytest.raises(ValueError):
        client.parse_pr_url("https://github.com/invalid-url")


def test_github_client_initialization():
    """Test GitHub client initialization."""
    # Without token
    client = GitHubClient()
    assert "Authorization" not in client.session.headers

    # With token
    client = GitHubClient(token="test-token")
    assert client.session.headers["Authorization"] == "token test-token"
