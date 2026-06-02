"""LLM analyzer for code review."""

import json
import re
from typing import Optional

import httpx
from pydantic import BaseModel, ValidationError

from .models import ReviewResult, Issue, Severity, CodeLocation, ConfidenceThreshold
from .languages.base import CodeSlice

# MiniMax API default configuration
MINIMAX_API_URL = "https://api.minimax.chat/v1/text/chatcompletion_v2"
MINIMAX_DEFAULT_MODEL = "MiniMax-Text-01"

SYSTEM_PROMPT = "你是一位资深代码审查专家，擅长识别代码中的安全漏洞、性能问题和质量问题。你的任务是分析代码变更，识别潜在的问题，并提供具体的改进建议。你必须返回有效的 JSON 格式。"


class LLMAnalyzer:
    """Analyze code using LLM."""

    def __init__(self, api_key: Optional[str] = None, api_url: Optional[str] = None, model: Optional[str] = None):
        """Initialize LLM analyzer.

        Args:
            api_key: API key for LLM service.
            api_url: API endpoint URL.
            model: Model name.
        """
        self.api_key = api_key
        self.api_url = api_url
        self.model = model or "qwen3.6-35b-a3b"

    def call_llm_api(self, prompt: str) -> str:
        """Call LLM API.

        Args:
            prompt: Prompt to send to LLM.

        Returns:
            LLM response.

        Raises:
            httpx.HTTPStatusError: If API call fails.
        """
        response = httpx.post(
            self.api_url,
            json={
                "model": self.model,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.1,
                "max_tokens": 4000
            },
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            },
            timeout=120.0
        )
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"]

    def repair_json(self, json_str: str) -> str:
        """Repair common JSON errors.

        Args:
            json_str: JSON string to repair.

        Returns:
            Repaired JSON string.
        """
        # Remove markdown code blocks
        json_str = re.sub(r'```json\s*', '', json_str)
        json_str = re.sub(r'```\s*$', '', json_str)

        json_str = json_str.strip()

        # Extract JSON object from surrounding text
        first_brace = json_str.find("{")
        last_brace = json_str.rfind("}")
        if first_brace != -1 and last_brace > first_brace:
            json_str = json_str[first_brace:last_brace + 1]


        # Remove trailing commas
        json_str = re.sub(r',\s*}', '}', json_str)
        json_str = re.sub(r',\s*]', ']', json_str)

        # First try: parse as-is
        try:
            json.loads(json_str)
            return json_str
        except json.JSONDecodeError:
            pass

        # Second try: convert single quotes to double quotes
        if "'" in json_str:
            if '"' not in json_str:
                json_str = json_str.replace("'", '"')
            else:
                json_str = re.sub(r"(?<=\{|,)\s*'([^']*?)'\s*:", ' "\\1":', json_str)
                json_str = re.sub(r":\s*'([^']*?)'(?=\s*[,}\]])", ': "\\1"', json_str)
            # Re-remove trailing commas after quote conversion
            json_str = re.sub(r',\s*}', '}', json_str)
            json_str = re.sub(r',\s*]', ']', json_str)

        return json_str

    def parse_response(self, response: str) -> ReviewResult:
        """Parse LLM response.

        Args:
            response: LLM response.

        Returns:
            ReviewResult object.

        Raises:
            ValueError: If JSON parsing or validation fails.
        """
        # Repair JSON
        json_str = self.repair_json(response)

        # Parse JSON
        try:
            data = json.loads(json_str)
        except json.JSONDecodeError as e:
            return ReviewResult(
                summary="LLM 输出解析失败",
                issues=[
                    Issue(
                        id="ISS-000",
                        severity=Severity.INFO,
                        category="OTHER",
                        title="LLM 输出解析失败",
                        description=f"无法解析 LLM 输出: {str(e)}",
                        suggestion="请检查 LLM API 配置",
                        location=CodeLocation(file="", start_line=0, end_line=0),
                        confidence=0.0,
                    )
                ],
            )

        # Validate schema
        try:
            # Convert issues
            issues = []
            if "issues" in data:
                for issue_data in data["issues"]:
                    # Convert location dict to CodeLocation
                    if "location" in issue_data and isinstance(issue_data["location"], dict):
                        issue_data["location"] = CodeLocation(**issue_data["location"])
                    # Convert issue dict to Issue object
                    if isinstance(issue_data, dict):
                        issue = Issue(**issue_data)
                        issues.append(issue)

            result = ReviewResult(summary=data["summary"], issues=issues)
        except (ValidationError, TypeError, KeyError) as e:
            raise ValueError(f"Failed to validate schema: {e}")

        return result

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

                # Add diff hunks if available
                if slice.diff_hunks:
                    code_context_parts.append(f"\n**代码变更 (diff):**")
                    code_context_parts.append("```diff")
                    code_context_parts.extend(slice.diff_hunks)
                    code_context_parts.append("```")

                # Add full function code
                code_context_parts.append(f"\n**完整函数代码:**")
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

**重要**: 请仔细对比 diff 信息：
- 以 `+` 开头的行是本次 PR 新增的代码
- 以 `-` 开头的行是本次 PR 删除的代码
- 以空格开头的行是上下文代码（未修改）

请基于 diff 信息判断：
1. 新增的代码是否正确实现了预期功能
2. 是否存在遗漏的修改（例如只修改了部分实例）
3. 修复是否真正生效

对于每个问题，请提供：
1. 严重程度 (HIGH/MEDIUM/LOW/INFO)
2. 问题分类 (SECURITY/PERFORMANCE/BUG/STYLE/OTHER)
3. 问题标题
4. 详细描述
5. 修复建议
6. 问题位置（文件名和行号）
7. 触发问题的代码片段（location 范围内的精确代码，每行格式为 `行号  代码内容`）
8. 所在函数或方法名（如 `ClassName.methodName`）
9. 该函数对应的 diff 变更片段（包含 @@ hunk header）
10. 置信度 (0.0-1.0)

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
      "code_snippet": "10  代码内容第一行\\n11  代码内容第二行",
      "function_name": "ClassName.methodName",
      "diff_hunk": "@@ -10,6 +10,8 @@\\n context\\n+added line",
      "confidence": 0.9
    }}
  ]
}}
```"""
        return prompt

    def filter_issues(self, issues: list[Issue], confidence_threshold: ConfidenceThreshold) -> list[Issue]:
        """Filter issues by confidence threshold.

        Args:
            issues: List of issues.
            confidence_threshold: Confidence threshold configuration.

        Returns:
            Filtered list of issues.
        """
        filtered_issues = []
        for issue in issues:
            threshold = getattr(confidence_threshold, issue.severity.lower(), 0.2)
            if issue.confidence >= threshold:
                filtered_issues.append(issue)
        return filtered_issues

    def analyze(self, slices: list[CodeSlice], pr_title: str, pr_description: str, confidence_threshold: Optional[ConfidenceThreshold] = None) -> ReviewResult:
        """Analyze code slices using LLM.

        Args:
            slices: List of CodeSlice objects to analyze.
            pr_title: PR title.
            pr_description: PR description.
            confidence_threshold: Confidence threshold configuration. If None, no filtering is applied.

        Returns:
            ReviewResult object with analysis results.
        """
        # Build prompt
        prompt = self.build_prompt(slices, pr_title, pr_description)

        # Call LLM API
        response = self.call_llm_api(prompt)

        # Parse response
        result = self.parse_response(response)

        # Filter issues by confidence threshold
        if confidence_threshold is not None:
            filtered_issues = self.filter_issues(result.issues, confidence_threshold)
            result = ReviewResult(summary=result.summary, issues=filtered_issues)

        return result

    def analyze_with_context(
        self,
        context: str,
        confidence_threshold: Optional[ConfidenceThreshold] = None,
    ) -> ReviewResult:
        """Analyze using pre-built context string from ContextBuilder."""
        prompt = self._build_enriched_prompt(context)
        response = self.call_llm_api(prompt)
        result = self.parse_response(response)
        if confidence_threshold is not None:
            filtered_issues = self.filter_issues(result.issues, confidence_threshold)
            result = ReviewResult(summary=result.summary, issues=filtered_issues)
        return result

    def _build_enriched_prompt(self, context: str) -> str:
        return f"""# 代码审查任务

{context}

## 审查要求
请分析以上代码变更，识别潜在的问题和改进建议。

**重要**: 请仔细对比 diff 信息：
- 以 `+` 开头的行是本次 PR 新增的代码
- 以 `-` 开头的行是本次 PR 删除的代码
- 以空格开头的行是上下文代码（未修改）

请基于 diff 信息判断：
1. 新增的代码是否正确实现了预期功能
2. 是否存在遗漏的修改
3. 修复是否真正生效

**调用链上下文**: 如果提供了调用链信息，请分析：
1. 变更函数的调用者是否需要同步修改
2. 被调用函数的行为变更是否会影响调用者
3. 跨文件的影响范围

对于每个问题，请提供：
1. 严重程度 (HIGH/MEDIUM/LOW/INFO)
2. 问题分类 (SECURITY/PERFORMANCE/BUG/STYLE/OTHER)
3. 问题标题
4. 详细描述
5. 修复建议
6. 问题位置（文件名和行号）
7. 触发问题的代码片段
8. 所在函数或方法名
9. 该函数对应的 diff 变更片段
10. 置信度 (0.0-1.0)

请以 JSON 格式返回结果。

## JSON 格式
```json
{{{{
  "summary": "审查总结",
  "issues": [
    {{{{
      "id": "ISSUE-001",
      "severity": "HIGH",
      "category": "SECURITY",
      "title": "问题标题",
      "description": "问题描述",
      "suggestion": "修复建议",
      "location": {{{{"file": "文件名", "start_line": 10, "end_line": 20}}}},
      "code_snippet": "10  代码内容",
      "function_name": "ClassName.methodName",
      "diff_hunk": "@@ -10,6 +10,8 @@",
      "confidence": 0.9
    }}}}
  ]
}}}}
```"""


class MiniMaxLLMAnalyzer(LLMAnalyzer):
    """Analyze code using MiniMax LLM API."""

    def __init__(self, api_key: str, model: Optional[str] = None, api_url: Optional[str] = None):
        super().__init__(api_key=api_key, api_url=api_url or MINIMAX_API_URL, model=model or MINIMAX_DEFAULT_MODEL)

    def call_llm_api(self, prompt: str) -> str:
        response = httpx.post(
            self.api_url,
            json={
                "model": self.model,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.1,
                "max_tokens": 4000
            },
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            },
            timeout=120.0
        )
        response.raise_for_status()
        data = response.json()
        if "choices" not in data:
            raise ValueError(f"API response missing 'choices' field. Response: {data}")
        return data["choices"][0]["message"]["content"]
