"""LLM analyzer for code review."""

from typing import Optional

from .models import ReviewResult, Issue, CodeLocation, Severity
from .languages.base import CodeSlice


class LLMAnalyzer:
    """Analyze code using LLM."""

    def __init__(self, api_key: Optional[str] = None):
        """Initialize LLM analyzer.

        Args:
            api_key: API key for LLM service.
        """
        self.api_key = api_key

    def build_prompt(self, slices: list[CodeSlice], pr_title: str, pr_description: str) -> str:
        """Build prompt for LLM analysis.

        Args:
            slices: List of CodeSlice objects to analyze.
            pr_title: PR title.
            pr_description: PR description.

        Returns:
            Formatted prompt string.
        """
        # Group slices by language
        slices_by_language: dict[str, list[CodeSlice]] = {}
        for slice in slices:
            if slice.language not in slices_by_language:
                slices_by_language[slice.language] = []
            slices_by_language[slice.language].append(slice)

        # Build code context section
        code_context_parts = []
        for language, language_slices in slices_by_language.items():
            code_context_parts.append(f"\n## {language.upper()} 代码变更\n")
            for slice in language_slices:
                code_context_parts.append(f"### 文件: {slice.file}")
                code_context_parts.append(f"函数: {slice.function_name}")
                code_context_parts.append(f"行号: {slice.start_line}-{slice.end_line}")
                code_context_parts.append(f"```{language}")
                code_context_parts.append(slice.function_code)
                code_context_parts.append("```\n")

        code_context = "\n".join(code_context_parts)

        prompt = f"""# 代码审查任务

## PR 信息
标题: {pr_title}
描述: {pr_description}

## 代码变更
{code_context}

## 审查要求
请分析以上代码变更，识别潜在的问题和改进建议。

对于每个问题，请提供：
1. 严重程度 (HIGH/MEDIUM/LOW/INFO)
2. 问题分类 (SECURITY/PERFORMANCE/BUG/STYLE/OTHER)
3. 问题标题
4. 详细描述
5. 修复建议
6. 问题位置（文件名和行号）
7. 置信度 (0.0-1.0)

请以 JSON 格式返回结果。

## JSON 格式
```json
{{
  "summary": "审查总结",
  "issues": [
    {{
      "id": "ISSUE-001",
      "severity": "HIGH",
      "category": "SECURITY",
      "title": "问题标题",
      "description": "问题描述",
      "suggestion": "修复建议",
      "location": {{
        "file": "文件名",
        "start_line": 10,
        "end_line": 20
      }},
      "confidence": 0.9
    }}
  ]
}}
```"""
        return prompt

    def analyze(self, slices: list[CodeSlice], pr_title: str, pr_description: str) -> ReviewResult:
        """Analyze code slices using LLM.

        Args:
            slices: List of CodeSlice objects to analyze.
            pr_title: PR title.
            pr_description: PR description.

        Returns:
            ReviewResult object with analysis results.
        """
        # This is a placeholder implementation
        # In a real implementation, this would call an LLM API

        prompt = self.build_prompt(slices, pr_title, pr_description)

        # For now, return a mock result
        return ReviewResult(
            summary=f"Analyzed {len(slices)} code slices",
            issues=[],
        )
