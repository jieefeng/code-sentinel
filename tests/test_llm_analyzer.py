"""Tests for LLM analyzer."""

import json

from src.llm_analyzer import LLMAnalyzer
from src.languages.base import CodeSlice
from src.models import Severity


def test_build_prompt():
    """Test prompt building."""
    analyzer = LLMAnalyzer(api_key="test", api_url="http://test")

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


def test_parse_response_valid():
    """Test parsing valid LLM response."""
    analyzer = LLMAnalyzer(api_key="test", api_url="http://test")

    response = json.dumps({
        "summary": "测试总结",
        "issues": [
            {
                "id": "ISS-001",
                "severity": "HIGH",
                "category": "TRANSACTION",
                "title": "测试问题",
                "description": "测试描述",
                "suggestion": "测试建议",
                "location": {
                    "file": "Test.java",
                    "start_line": 10,
                    "end_line": 20,
                },
                "confidence": 0.95,
            }
        ],
    })

    result = analyzer.parse_response(response)
    assert result.summary == "测试总结"
    assert len(result.issues) == 1
    assert result.issues[0].severity == Severity.HIGH
    assert result.issues[0].category == "TRANSACTION"


def test_parse_response_with_markdown():
    """Test parsing LLM response with markdown code block."""
    analyzer = LLMAnalyzer(api_key="test", api_url="http://test")

    response = """```json
{
  "summary": "测试总结",
  "issues": []
}
```"""

    result = analyzer.parse_response(response)
    assert result.summary == "测试总结"
    assert len(result.issues) == 0


def test_parse_response_invalid_json():
    """Test parsing invalid JSON response."""
    analyzer = LLMAnalyzer(api_key="test", api_url="http://test")

    response = "This is not JSON"

    result = analyzer.parse_response(response)
    assert result.summary == "LLM 输出解析失败"
    assert len(result.issues) == 1
    assert result.issues[0].severity == Severity.INFO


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
