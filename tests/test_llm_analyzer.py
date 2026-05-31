"""Tests for LLM analyzer."""

import json
from unittest.mock import Mock, patch

from src.llm_analyzer import LLMAnalyzer
from src.languages.base import CodeSlice


def test_build_prompt():
    """Test prompt building."""
    analyzer = LLMAnalyzer(api_key="test", api_url="https://api.example.com")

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
    analyzer = LLMAnalyzer(api_key="test", api_url="https://api.example.com")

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


def test_repair_json():
    """Test JSON repair functionality."""
    analyzer = LLMAnalyzer(api_key="test", api_url="https://api.example.com")

    # Test removing markdown code blocks
    json_str = '```json\n{"key": "value"}\n```'
    repaired = analyzer.repair_json(json_str)
    assert repaired == '{"key": "value"}'

    # Test removing trailing commas
    json_str = '{"key": "value",}'
    repaired = analyzer.repair_json(json_str)
    assert repaired == '{"key": "value"}'


def test_parse_response():
    """Test response parsing functionality."""
    analyzer = LLMAnalyzer(api_key="test", api_url="https://api.example.com")

    # Test valid JSON response
    response = json.dumps({
        "summary": "Test summary",
        "issues": [
            {
                "id": "ISSUE-001",
                "severity": "HIGH",
                "category": "SECURITY",
                "title": "Test issue",
                "description": "Test description",
                "suggestion": "Test suggestion",
                "location": {
                    "file": "Test.java",
                    "start_line": 10,
                    "end_line": 20
                },
                "confidence": 0.9
            }
        ]
    })

    result = analyzer.parse_response(response)
    assert result.summary == "Test summary"
    assert len(result.issues) == 1
    assert result.issues[0].id == "ISSUE-001"
    assert result.issues[0].severity == "HIGH"


@patch('src.llm_analyzer.httpx.post')
def test_analyze(mock_post):
    """Test analyzing code slices."""
    # Mock the API response
    mock_response = Mock()
    mock_response.json.return_value = {
        "choices": [
            {
                "message": {
                    "content": json.dumps({
                        "summary": "Test summary",
                        "issues": []
                    })
                }
            }
        ]
    }
    mock_response.raise_for_status = Mock()
    mock_post.return_value = mock_response

    analyzer = LLMAnalyzer(api_key="test", api_url="https://api.example.com")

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
    assert result.summary == "Test summary"
    assert len(result.issues) == 0


@patch('src.llm_analyzer.httpx.post')
def test_analyze_empty_slices(mock_post):
    """Test analyzing empty slices."""
    # Mock the API response
    mock_response = Mock()
    mock_response.json.return_value = {
        "choices": [
            {
                "message": {
                    "content": json.dumps({
                        "summary": "No code to analyze",
                        "issues": []
                    })
                }
            }
        ]
    }
    mock_response.raise_for_status = Mock()
    mock_post.return_value = mock_response

    analyzer = LLMAnalyzer(api_key="test", api_url="https://api.example.com")

    result = analyzer.analyze([], "Empty PR", "No changes")
    assert result.summary == "No code to analyze"
    assert len(result.issues) == 0
