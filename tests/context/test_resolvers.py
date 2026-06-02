"""Tests for file content resolvers."""

import os
import tempfile
from unittest.mock import Mock

from src.context.resolver import FileContentResolver
from src.context.resolvers.github import GitHubAPIResolver
from src.context.resolvers.local import LocalFSResolver


def test_file_content_resolver_is_abstract():
    """Test that FileContentResolver cannot be instantiated."""
    import pytest
    with pytest.raises(TypeError):
        FileContentResolver()


def test_local_fs_resolver_reads_existing_file():
    """Test reading an existing file."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
        f.write("def hello():\n    return 'world'\n")
        f.flush()
        path = f.name

    try:
        resolver = LocalFSResolver(os.path.dirname(path))
        content = resolver.get_content(os.path.basename(path))
        assert content == "def hello():\n    return 'world'\n"
    finally:
        os.unlink(path)


def test_local_fs_resolver_returns_none_for_missing_file():
    """Test that missing file returns None."""
    resolver = LocalFSResolver("/tmp")
    content = resolver.get_content("nonexistent_file_xyz.py")
    assert content is None


def test_local_fs_resolver_with_relative_path():
    """Test resolver with relative path joining."""
    with tempfile.TemporaryDirectory() as tmpdir:
        filepath = os.path.join(tmpdir, "test.py")
        with open(filepath, "w") as f:
            f.write("x = 1")

        resolver = LocalFSResolver(tmpdir)
        content = resolver.get_content("test.py")
        assert content == "x = 1"


def test_github_resolver_reads_file():
    """Test reading a file via GitHub API."""
    import base64

    mock_client = Mock()
    mock_response = Mock()
    content_b64 = base64.b64encode(b"def foo(): pass").decode()
    mock_response.json.return_value = {"content": content_b64}
    mock_response.raise_for_status = Mock()
    mock_client.session.get.return_value = mock_response

    resolver = GitHubAPIResolver(mock_client, "owner", "repo", "abc123")
    content = resolver.get_content("src/foo.py")

    assert content == "def foo(): pass"
    mock_client.session.get.assert_called_once()


def test_github_resolver_returns_none_on_error():
    """Test that API errors return None."""
    mock_client = Mock()
    mock_client.session.get.side_effect = Exception("Not Found")

    resolver = GitHubAPIResolver(mock_client, "owner", "repo", "abc123")
    content = resolver.get_content("missing.py")
    assert content is None
