"""Tests for LLM analyzer."""

import json
from unittest.mock import Mock, patch

from src.llm_analyzer import LLMAnalyzer
from src.languages.base import CodeSlice
from src.models import Severity, ConfidenceThreshold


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


def test_build_prompt_includes_traceability_fields():
    """Test that prompt asks LLM for traceability fields."""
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
    assert "code_snippet" in prompt
    assert "function_name" in prompt
    assert "diff_hunk" in prompt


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


def test_filter_issues():
    """Test issue filtering functionality."""
    analyzer = LLMAnalyzer(api_key="test", api_url="https://api.example.com")
    confidence_threshold = ConfidenceThreshold(high=0.8, medium=0.6, low=0.4, info=0.2)

    issues = [
        Mock(severity="HIGH", confidence=0.9),  # Should pass (0.9 >= 0.8)
        Mock(severity="HIGH", confidence=0.7),  # Should fail (0.7 < 0.8)
        Mock(severity="MEDIUM", confidence=0.7),  # Should pass (0.7 >= 0.6)
        Mock(severity="LOW", confidence=0.3),  # Should fail (0.3 < 0.4)
    ]

    filtered = analyzer.filter_issues(issues, confidence_threshold)
    assert len(filtered) == 2
    assert filtered[0].confidence == 0.9
    assert filtered[1].confidence == 0.7


@patch('src.llm_analyzer.httpx.post')
def test_analyze_with_confidence_threshold(mock_post):
    """Test analyzing code slices with confidence threshold."""
    # Mock the API response
    mock_response = Mock()
    mock_response.json.return_value = {
        "choices": [
            {
                "message": {
                    "content": json.dumps({
                        "summary": "Test summary",
                        "issues": [
                            {
                                "id": "ISSUE-001",
                                "severity": "HIGH",
                                "category": "SECURITY",
                                "title": "High confidence issue",
                                "description": "Test description",
                                "suggestion": "Test suggestion",
                                "location": {
                                    "file": "Test.java",
                                    "start_line": 10,
                                    "end_line": 20
                                },
                                "confidence": 0.9
                            },
                            {
                                "id": "ISSUE-002",
                                "severity": "HIGH",
                                "category": "SECURITY",
                                "title": "Low confidence issue",
                                "description": "Test description",
                                "suggestion": "Test suggestion",
                                "location": {
                                    "file": "Test.java",
                                    "start_line": 30,
                                    "end_line": 40
                                },
                                "confidence": 0.5
                            }
                        ]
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

    # Test without confidence threshold
    result = analyzer.analyze(slices, "Test PR", "Test description")
    assert len(result.issues) == 2

    # Test with confidence threshold
    confidence_threshold = ConfidenceThreshold(high=0.8)
    result = analyzer.analyze(slices, "Test PR", "Test description", confidence_threshold)
    assert len(result.issues) == 1
    assert result.issues[0].confidence == 0.9


def test_parse_response_single_quotes():
    """Test parsing LLM response with single quotes."""
    analyzer = LLMAnalyzer(api_key="test", api_url="http://test")

    response = "{'summary': '测试总结', 'issues': []}"

    result = analyzer.parse_response(response)
    assert result.summary == "测试总结"
    assert len(result.issues) == 0


def test_parse_response_json_with_surrounding_text():
    """Test parsing JSON embedded in surrounding text."""
    analyzer = LLMAnalyzer(api_key="test", api_url="http://test")

    response = 'Here is the result:\n{"summary": "测试总结", "issues": []}\nDone.'

    result = analyzer.parse_response(response)
    assert result.summary == "测试总结"
    assert len(result.issues) == 0


def test_analyze_empty_slices():
    """Test analyzing empty slices."""
    analyzer = LLMAnalyzer(api_key="test", api_url="http://test")

    result = analyzer.analyze([], "Test PR", "Test description")
    assert result.summary == "没有需要分析的代码变更"
    assert len(result.issues) == 0


def test_parse_response_with_traceability():
    """Test response parsing with traceability fields."""
    analyzer = LLMAnalyzer(api_key="test", api_url="https://api.example.com")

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
                "code_snippet": "10  @Transactional\n11  public void test() {",
                "function_name": "TestClass.testMethod",
                "diff_hunk": "@@ -8,6 +8,8 @@\n+    @Transactional\n     public void test() {",
                "confidence": 0.9
            }
        ]
    })

    result = analyzer.parse_response(response)
    assert result.issues[0].code_snippet == "10  @Transactional\n11  public void test() {"
    assert result.issues[0].function_name == "TestClass.testMethod"
    assert "@Transactional" in result.issues[0].diff_hunk


def test_parse_response_backward_compatible():
    """Test response parsing without traceability fields (backward compatibility)."""
    analyzer = LLMAnalyzer(api_key="test", api_url="https://api.example.com")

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
    assert result.issues[0].code_snippet == ""
    assert result.issues[0].function_name == ""
    assert result.issues[0].diff_hunk == ""
