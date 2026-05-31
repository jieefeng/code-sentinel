"""Tests for LLM analyzer."""

from src.llm_analyzer import LLMAnalyzer
from src.languages.base import CodeSlice


def test_build_prompt():
    """Test prompt building."""
    analyzer = LLMAnalyzer(api_key="test")

    slices = [
        CodeSlice(
            file="Test.java",
            function_name="testMethod",
            function_code="public void test() { }",
            start_line=1,
            end_line=1,
            token_count=10,
            language="java",
        )
    ]

    prompt = analyzer.build_prompt(slices, "Test PR", "Test description")
    assert "Test.java" in prompt
    assert "testMethod" in prompt
    assert "public void test()" in prompt
    assert "Test PR" in prompt
    assert "Test description" in prompt


def test_build_prompt_multi_language():
    """Test prompt building with multiple languages."""
    analyzer = LLMAnalyzer(api_key="test")

    slices = [
        CodeSlice(
            file="Test.java",
            function_name="testMethod",
            function_code="public void test() { }",
            start_line=1,
            end_line=1,
            token_count=10,
            language="java",
        ),
        CodeSlice(
            file="test.py",
            function_name="test_function",
            function_code="def test(): pass",
            start_line=1,
            end_line=1,
            token_count=5,
            language="python",
        ),
    ]

    prompt = analyzer.build_prompt(slices, "Multi-lang PR", "Multi-language changes")
    assert "JAVA" in prompt
    assert "PYTHON" in prompt
    assert "Test.java" in prompt
    assert "test.py" in prompt


def test_analyze():
    """Test analyzing code slices."""
    analyzer = LLMAnalyzer(api_key="test")

    slices = [
        CodeSlice(
            file="Test.java",
            function_name="testMethod",
            function_code="public void test() { }",
            start_line=1,
            end_line=1,
            token_count=10,
            language="java",
        )
    ]

    result = analyzer.analyze(slices, "Test PR", "Test description")
    assert result.summary == "Analyzed 1 code slices"
    assert len(result.issues) == 0


def test_analyze_empty_slices():
    """Test analyzing empty slices."""
    analyzer = LLMAnalyzer(api_key="test")

    result = analyzer.analyze([], "Empty PR", "No changes")
    assert result.summary == "Analyzed 0 code slices"
    assert len(result.issues) == 0
