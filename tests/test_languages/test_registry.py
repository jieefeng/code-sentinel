"""Tests for language registry."""

import pytest
from src.languages.registry import LanguageRegistry
from src.languages.base import LanguageAnalyzer
from src.languages.java import JavaAnalyzer
from src.languages.python import PythonAnalyzer
from src.languages.typescript import TypeScriptAnalyzer, JavaScriptAnalyzer


@pytest.fixture
def registry():
    """Create LanguageRegistry instance."""
    return LanguageRegistry()


def test_registry_initialization(registry):
    """Test registry initialization with built-in analyzers."""
    assert len(registry._analyzers) == 4  # Java, Python, TypeScript, JavaScript


def test_registry_get_analyzer(registry):
    """Test getting analyzer by language name."""
    java_analyzer = registry.get_analyzer("java")
    assert java_analyzer is not None
    assert isinstance(java_analyzer, JavaAnalyzer)

    python_analyzer = registry.get_analyzer("python")
    assert python_analyzer is not None
    assert isinstance(python_analyzer, PythonAnalyzer)

    typescript_analyzer = registry.get_analyzer("typescript")
    assert typescript_analyzer is not None
    assert isinstance(typescript_analyzer, TypeScriptAnalyzer)

    javascript_analyzer = registry.get_analyzer("javascript")
    assert javascript_analyzer is not None
    assert isinstance(javascript_analyzer, JavaScriptAnalyzer)


def test_registry_get_analyzer_not_found(registry):
    """Test getting analyzer for unsupported language."""
    analyzer = registry.get_analyzer("go")
    assert analyzer is None


def test_registry_get_analyzer_for_file(registry):
    """Test getting analyzer for specific files."""
    # Java files
    assert registry.get_analyzer_for_file("Main.java") is not None
    assert isinstance(registry.get_analyzer_for_file("Main.java"), JavaAnalyzer)

    # Python files
    assert registry.get_analyzer_for_file("main.py") is not None
    assert isinstance(registry.get_analyzer_for_file("main.py"), PythonAnalyzer)
    assert registry.get_analyzer_for_file("main.pyw") is not None
    assert isinstance(registry.get_analyzer_for_file("main.pyw"), PythonAnalyzer)

    # TypeScript files (.ts, .tsx)
    assert registry.get_analyzer_for_file("main.ts") is not None
    assert isinstance(registry.get_analyzer_for_file("main.ts"), TypeScriptAnalyzer)
    assert registry.get_analyzer_for_file("main.tsx") is not None
    assert isinstance(registry.get_analyzer_for_file("main.tsx"), TypeScriptAnalyzer)

    # JavaScript files (.js, .jsx, .mjs, .cjs) - resolved to JavaScriptAnalyzer
    # because JavaScriptAnalyzer is registered after TypeScriptAnalyzer
    assert registry.get_analyzer_for_file("main.js") is not None
    assert isinstance(registry.get_analyzer_for_file("main.js"), JavaScriptAnalyzer)
    assert registry.get_analyzer_for_file("main.jsx") is not None
    assert isinstance(registry.get_analyzer_for_file("main.jsx"), JavaScriptAnalyzer)
    assert registry.get_analyzer_for_file("main.mjs") is not None
    assert isinstance(registry.get_analyzer_for_file("main.mjs"), JavaScriptAnalyzer)
    assert registry.get_analyzer_for_file("main.cjs") is not None
    assert isinstance(registry.get_analyzer_for_file("main.cjs"), JavaScriptAnalyzer)


def test_registry_get_analyzer_for_unsupported_file(registry):
    """Test getting analyzer for unsupported files."""
    assert registry.get_analyzer_for_file("main.go") is None
    assert registry.get_analyzer_for_file("main.rs") is None
    assert registry.get_analyzer_for_file("main.rb") is None


def test_registry_get_analyzer_for_file_no_extension(registry):
    """Test getting analyzer for file without extension."""
    assert registry.get_analyzer_for_file("Makefile") is None
    assert registry.get_analyzer_for_file("Dockerfile") is None


def test_registry_get_supported_languages(registry):
    """Test getting list of supported languages."""
    languages = registry.get_supported_languages()
    assert "java" in languages
    assert "python" in languages
    assert "typescript" in languages
    assert "javascript" in languages
    assert len(languages) == 4


def test_registry_get_supported_extensions(registry):
    """Test getting list of supported extensions."""
    extensions = registry.get_supported_extensions()
    assert ".java" in extensions
    assert ".py" in extensions
    assert ".pyw" in extensions
    assert ".ts" in extensions
    assert ".tsx" in extensions
    assert ".js" in extensions
    assert ".jsx" in extensions
    assert ".mjs" in extensions
    assert ".cjs" in extensions


def test_registry_is_supported_file(registry):
    """Test checking if file is supported."""
    assert registry.is_supported_file("Main.java") is True
    assert registry.is_supported_file("main.py") is True
    assert registry.is_supported_file("main.ts") is True
    assert registry.is_supported_file("main.js") is True
    assert registry.is_supported_file("main.go") is False
    assert registry.is_supported_file("Makefile") is False


def test_registry_register_custom_analyzer(registry):
    """Test registering a custom analyzer."""
    # Create a mock analyzer
    class MockAnalyzer(LanguageAnalyzer):
        LANGUAGE_NAME = "mock"
        FILE_EXTENSIONS = [".mock"]

        def find_function_at_line(self, tree, line):
            return (0, 0, "")

        def slice_file(self, filename, content, patch):
            return []

    # Register the mock analyzer
    mock_analyzer = MockAnalyzer()
    registry.register(mock_analyzer)

    # Verify it's registered
    assert registry.get_analyzer("mock") is mock_analyzer
    assert registry.get_analyzer_for_file("test.mock") is mock_analyzer
    assert registry.is_supported_file("test.mock") is True
    assert "mock" in registry.get_supported_languages()
    assert ".mock" in registry.get_supported_extensions()
