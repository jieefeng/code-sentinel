"""Tests for GitHub client."""

import pytest
from unittest.mock import Mock, patch

from src.github_client import GitHubClient
from src.languages.registry import LanguageRegistry


@pytest.fixture
def mock_registry():
    """Create mock language registry."""
    registry = Mock(spec=LanguageRegistry)
    registry.is_supported_file.return_value = True
    registry.get_analyzer_for_file.return_value = Mock(LANGUAGE_NAME="python")
    return registry


@pytest.fixture
def client(mock_registry):
    """Create GitHubClient instance with mock registry."""
    return GitHubClient(token="test-token", language_registry=mock_registry)


def test_parse_pr_url(client):
    """Test parsing GitHub PR URL."""
    owner, repo, pr_number = client.parse_pr_url("https://github.com/owner/repo/pull/123")
    assert owner == "owner"
    assert repo == "repo"
    assert pr_number == 123


def test_parse_pr_url_invalid(client):
    """Test parsing invalid GitHub PR URL."""
    with pytest.raises(ValueError):
        client.parse_pr_url("https://github.com/invalid/url")


def test_github_client_initialization():
    """Test GitHub client initialization."""
    # Without token
    client = GitHubClient()
    assert "Authorization" not in client.session.headers

    # With token
    client = GitHubClient(token="test-token")
    assert client.session.headers["Authorization"] == "token test-token"


def test_github_client_default_registry():
    """Test that GitHubClient creates a default registry when none provided."""
    client = GitHubClient()
    assert client.language_registry is not None
    assert isinstance(client.language_registry, LanguageRegistry)


def test_get_pr_files_filters_by_language(client, mock_registry):
    """Test that get_pr_files filters files by language support."""
    mock_response = Mock()
    mock_response.json.return_value = [
        {"filename": "main.py", "status": "modified", "patch": "@@ -1,1 +1,2 @@\n+new line"},
        {"filename": "main.java", "status": "modified", "patch": "@@ -1,1 +1,2 @@\n+new line"},
        {"filename": "README.md", "status": "modified", "patch": "@@ -1,1 +1,2 @@\n+new line"},
    ]
    mock_response.raise_for_status = Mock()

    with patch.object(client.session, "get", return_value=mock_response):
        changes = client.get_pr_files("owner", "repo", 123)

    # All files are "supported" by the default mock, so all 3 are returned
    assert len(changes) == 3
    assert all(change.language == "python" for change in changes)


def test_get_pr_files_sets_language(client, mock_registry):
    """Test that get_pr_files sets language field from analyzer."""
    mock_response = Mock()
    mock_response.json.return_value = [
        {"filename": "main.py", "status": "modified", "patch": "@@ -1,1 +1,2 @@\n+new line"},
    ]
    mock_response.raise_for_status = Mock()

    mock_registry.get_analyzer_for_file.return_value = Mock(LANGUAGE_NAME="python")

    with patch.object(client.session, "get", return_value=mock_response):
        changes = client.get_pr_files("owner", "repo", 123)

    assert len(changes) == 1
    assert changes[0].language == "python"


def test_get_pr_files_unsupported_file(client, mock_registry):
    """Test that unsupported files are filtered out."""
    mock_response = Mock()
    mock_response.json.return_value = [
        {"filename": "main.py", "status": "modified", "patch": "@@ -1,1 +1,2 @@\n+new line"},
        {"filename": "main.go", "status": "modified", "patch": "@@ -1,1 +1,2 @@\n+new line"},
    ]
    mock_response.raise_for_status = Mock()

    def mock_get_analyzer(filename):
        if filename.endswith(".py"):
            return Mock(LANGUAGE_NAME="python")
        return None

    mock_registry.get_analyzer_for_file.side_effect = mock_get_analyzer

    with patch.object(client.session, "get", return_value=mock_response):
        changes = client.get_pr_files("owner", "repo", 123)

    assert len(changes) == 1
    assert changes[0].filename == "main.py"
