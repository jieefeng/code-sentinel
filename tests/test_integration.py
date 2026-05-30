"""Integration tests for multi-language support."""

import pytest
from unittest.mock import Mock, patch
from src.github_client import GitHubClient
from src.context_slicer import ContextSlicer
from src.languages.registry import LanguageRegistry
from src.models import FileChange


@pytest.fixture
def registry():
    """Create real language registry."""
    return LanguageRegistry()


@pytest.fixture
def github_client(registry):
    """Create GitHubClient with real registry."""
    return GitHubClient(token="test-token", language_registry=registry)


@pytest.fixture
def context_slicer(registry):
    """Create ContextSlicer with real registry."""
    return ContextSlicer(language_registry=registry)


def test_multi_language_pr_processing(github_client, context_slicer):
    """Test processing a PR with multiple languages."""
    # Mock API responses
    mock_files_response = Mock()
    mock_files_response.json.return_value = [
        {
            "filename": "src/main.py",
            "status": "modified",
            "patch": "@@ -1,3 +1,4 @@\n def function1():\n     print('hello')\n+    # added comment\n     return True",
        },
        {
            "filename": "src/Main.java",
            "status": "modified",
            "patch": "@@ -1,5 +1,6 @@\n public class Main {\n     public void method1() {\n         System.out.println('hello');\n+        // added comment\n     }\n }",
        },
        {
            "filename": "src/app.ts",
            "status": "modified",
            "patch": "@@ -1,3 +1,4 @@\n function function1() {\n     console.log('hello');\n+    // added comment\n }",
        },
        {
            "filename": "README.md",
            "status": "modified",
            "patch": "@@ -1,3 +1,4 @@\n # Project\n+Updated documentation\n Some content",
        },
    ]
    mock_files_response.raise_for_status = Mock()

    # Mock file content responses
    def mock_get_content(url, params=None):
        mock_response = Mock()
        mock_response.raise_for_status = Mock()

        if "main.py" in url:
            mock_response.json.return_value = {
                "content": "ZGVmIGZ1bmN0aW9uMSgpOgogICAgcHJpbnQoJ2hlbGxvJykKICAgIHJldHVybiBUcnVl"  # base64 encoded
            }
        elif "Main.java" in url:
            mock_response.json.return_value = {
                "content": "cHVibGljIGNsYXNzIE1haW4gewogICAgcHVibGljIHZvaWQgbWV0aG9kMSgpIHsKICAgICAgICBTeXN0ZW0ub3V0LnByaW50bG4oJ2hlbGxvJyk7CiAgICB9Cn0="  # base64 encoded
            }
        elif "app.ts" in url:
            mock_response.json.return_value = {
                "content": "ZnVuY3Rpb24gZnVuY3Rpb24xKCkgewogICAgY29uc29sZS5sb2coJ2hlbGxvJyk7Cn0="  # base64 encoded
            }

        return mock_response

    with patch.object(github_client.session, 'get') as mock_get:
        # Mock the files endpoint
        mock_get.return_value = mock_files_response

        # Get file changes
        changes = github_client.get_pr_files("owner", "repo", 123)

        # Verify only supported files are returned
        assert len(changes) == 3  # Python, Java, TypeScript (not README.md)

        # Verify language detection
        filenames = {change.filename: change.language for change in changes}
        assert filenames["src/main.py"] == "python"
        assert filenames["src/Main.java"] == "java"
        assert filenames["src/app.ts"] == "typescript"

        # Mock file content fetching
        mock_get.side_effect = mock_get_content

        # Fetch content for each file
        for change in changes:
            if change.filename == "src/main.py":
                change.content = "def function1():\n    print('hello')\n    return True"
            elif change.filename == "src/Main.java":
                change.content = "public class Main {\n    public void method1() {\n        System.out.println('hello');\n    }\n}"
            elif change.filename == "src/app.ts":
                change.content = "function function1() {\n    console.log('hello');\n}"

        # Slice all files
        slices = context_slicer.slice_files(changes)

        # Verify slices from all languages
        assert len(slices) == 3

        # Verify each language produced slices
        languages = {slice.language for slice in slices}
        assert "python" in languages
        assert "java" in languages
        assert "typescript" in languages

        # Verify slice content
        for slice in slices:
            assert slice.function_name != ""
            assert slice.function_code != ""
            assert slice.token_count > 0


def test_single_language_pr_processing(github_client, context_slicer):
    """Test processing a PR with only one language."""
    # Mock API response
    mock_files_response = Mock()
    mock_files_response.json.return_value = [
        {
            "filename": "src/utils.py",
            "status": "modified",
            "patch": "@@ -1,3 +1,4 @@\n def helper():\n     return None\n+    # added comment\n     pass",
        },
    ]
    mock_files_response.raise_for_status = Mock()

    with patch.object(github_client.session, 'get', return_value=mock_files_response):
        changes = github_client.get_pr_files("owner", "repo", 123)

        assert len(changes) == 1
        assert changes[0].language == "python"

        # Set content
        changes[0].content = "def helper():\n    return None\n    pass"

        slices = context_slicer.slice_files(changes)

        assert len(slices) == 1
        assert slices[0].language == "python"
        assert slices[0].function_name == "helper"


def test_unsupported_language_pr_processing(github_client, context_slicer):
    """Test processing a PR with unsupported language."""
    # Mock API response
    mock_files_response = Mock()
    mock_files_response.json.return_value = [
        {
            "filename": "src/main.go",
            "status": "modified",
            "patch": "@@ -5,3 +5,4 @@\n func main() {\n     fmt.Println('hello')\n+    // added comment\n }",
        },
    ]
    mock_files_response.raise_for_status = Mock()

    with patch.object(github_client.session, 'get', return_value=mock_files_response):
        changes = github_client.get_pr_files("owner", "repo", 123)

        # No changes should be returned for unsupported language
        assert len(changes) == 0


def test_empty_pr_processing(github_client, context_slicer):
    """Test processing an empty PR."""
    # Mock API response
    mock_files_response = Mock()
    mock_files_response.json.return_value = []
    mock_files_response.raise_for_status = Mock()

    with patch.object(github_client.session, 'get', return_value=mock_files_response):
        changes = github_client.get_pr_files("owner", "repo", 123)

        assert len(changes) == 0

        slices = context_slicer.slice_files(changes)
        assert len(slices) == 0
