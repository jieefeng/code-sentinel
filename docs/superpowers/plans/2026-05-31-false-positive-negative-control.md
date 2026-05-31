# 误报与漏报控制实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 建立完整的误报/漏报控制体系，分两阶段实施：Phase 1（Prompt 优化 + 轻量验证）和 Phase 2（反馈闭环 + 历史学习）。

**Architecture:** 在现有 LLM 分析流程中添加二次验证环节，使用怀疑者视角复核每个 issue。Phase 2 增加反馈收集和 SQLite 存储，实现阈值自适应。

**Tech Stack:** Python 3.10+, httpx, pydantic, Jinja2, SQLite

---

## 文件结构

### 新增文件

| 文件 | 用途 |
|------|------|
| `src/verifier.py` | 二次验证逻辑 |
| `src/feedback.py` | 反馈收集与存储 |
| `src/stats.py` | 统计分析与阈值自适应 |
| `tests/test_verifier.py` | 验证器测试 |
| `tests/test_feedback.py` | 反馈系统测试 |
| `tests/test_stats.py` | 统计分析测试 |

### 修改文件

| 文件 | 修改内容 |
|------|----------|
| `src/models.py` | 添加 `verification_status`、`IssueFeedback` 等模型 |
| `src/llm_analyzer.py` | 优化 `build_prompt`、添加 `verify_issues` 方法 |
| `src/report_generator.py` | 展示验证统计、添加反馈按钮 |
| `src/cli.py` | 添加 `--no-verify` 选项、反馈相关命令 |

---

## Phase 1：Prompt 优化 + 轻量验证

### Task 1: 更新数据模型

**Files:**
- Modify: `src/models.py`
- Test: `tests/test_models.py`

- [ ] **Step 1: 写失败的测试**

```python
# tests/test_models.py

def test_issue_verification_defaults():
    """Test Issue verification fields have correct defaults."""
    from src.models import Issue, CodeLocation
    location = CodeLocation(file="test.py", start_line=10, end_line=20)
    issue = Issue(
        id="TEST-001",
        severity="HIGH",
        category="SECURITY",
        title="Test Issue",
        description="Test description",
        suggestion="Fix it",
        location=location,
        confidence=0.9,
    )
    assert issue.verification_status == "pending"
    assert issue.verification_reason == ""


def test_review_result_verification_stats():
    """Test ReviewResult with verification stats."""
    from src.models import ReviewResult
    result = ReviewResult(summary="Test", issues=[], verification_stats=None)
    assert result.verification_stats is None

    result_with_stats = ReviewResult(
        summary="Test",
        issues=[],
        verification_stats={"total": 5, "confirmed": 3, "rejected": 2}
    )
    assert result_with_stats.verification_stats["total"] == 5
    assert result_with_stats.verification_stats["confirmed"] == 3
    assert result_with_stats.verification_stats["rejected"] == 2
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/test_models.py::test_issue_verification_defaults tests/test_models.py::test_review_result_verification_stats -v`
Expected: FAIL (字段不存在)

- [ ] **Step 3: 写最小实现**

```python
# src/models.py - 在 Issue 类中添加字段

@dataclass
class Issue:
    """A single code review issue."""
    id: str
    severity: str  # use string instead of Severity enum
    category: str  # use string instead of Category enum
    title: str
    description: str
    suggestion: str
    location: CodeLocation
    confidence: float
    code_snippet: str = ""      # LLM 返回的触发 issue 的代码片段
    function_name: str = ""     # 所属函数/方法名
    diff_hunk: str = ""         # 整个函数的 diff hunk
    verification_status: str = "pending"  # pending / confirmed / rejected
    verification_reason: str = ""  # 验证器的判断理由


@dataclass
class ReviewResult:
    """Complete review result for a PR."""
    summary: str
    issues: list[Issue]
    verification_stats: dict = None  # {"total": N, "confirmed": M, "rejected": K}
```

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/test_models.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add src/models.py tests/test_models.py
git commit -m "feat: add verification fields to Issue and ReviewResult models"
```

---

### Task 2: 优化 Prompt 增强误报控制

**Files:**
- Modify: `src/llm_analyzer.py`
- Test: `tests/test_llm_analyzer.py`

- [ ] **Step 1: 写失败的测试**

```python
# tests/test_llm_analyzer.py

def test_build_prompt_includes_false_positive_guidelines():
    """Test that prompt includes false positive control guidelines."""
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
    # 检查是否包含误报控制指南
    assert "误报控制指南" in prompt
    assert "已有代码问题" in prompt
    assert "风格偏好" in prompt
    assert "假设性问题" in prompt
    assert "上下文缺失" in prompt
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/test_llm_analyzer.py::test_build_prompt_includes_false_positive_guidelines -v`
Expected: FAIL

- [ ] **Step 3: 修改 build_prompt 方法**

```python
# src/llm_analyzer.py - build_prompt 方法末尾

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

## 误报控制指南

请避免以下常见误报：
1. **已有代码问题** — 只报告本次变更引入的问题，不要报告变更前就存在的问题
2. **风格偏好** — 如果代码能正常工作且不影响可读性，不要报告为 HIGH/MEDIUM
3. **假设性问题** — 不要基于"如果将来..."的假设报告问题，只报告确定存在的风险
4. **上下文缺失** — 如果你不确定某个模式是否是项目惯例，降低置信度到 0.5 以下

对于每个 issue，必须在 description 中说明：
- 为什么这是本次变更引入的问题（而非已有问题）
- 你的判断依据是什么（具体的代码行）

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
```

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/test_llm_analyzer.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add src/llm_analyzer.py tests/test_llm_analyzer.py
git commit -m "feat: add false positive control guidelines to LLM prompt"
```

---

### Task 3: 创建验证器模块

**Files:**
- Create: `src/verifier.py`
- Test: `tests/test_verifier.py`

- [ ] **Step 1: 写失败的测试**

```python
# tests/test_verifier.py

"""Tests for issue verifier."""

import json
from unittest.mock import Mock, patch

from src.verifier import IssueVerifier
from src.models import Issue, CodeLocation


def test_build_verification_prompt():
    """Test verification prompt building."""
    verifier = IssueVerifier(api_key="test", api_url="https://api.example.com")

    issue = Issue(
        id="ISSUE-001",
        severity="HIGH",
        category="SECURITY",
        title="SQL Injection",
        description="User input not sanitized",
        suggestion="Use parameterized queries",
        location=CodeLocation(file="test.py", start_line=10, end_line=20),
        confidence=0.9,
    )

    prompt = verifier._build_verification_prompt(issue, "def test(): pass")
    assert "SQL Injection" in prompt
    assert "User input not sanitized" in prompt
    assert "怀疑者视角" in prompt


def test_parse_verification_response_keep():
    """Test parsing verification response that keeps the issue."""
    verifier = IssueVerifier(api_key="test", api_url="https://api.example.com")

    response = json.dumps({
        "keep": True,
        "reason": "This is a real security issue"
    })

    result = verifier._parse_verification_response(response)
    assert result.keep is True
    assert result.reason == "This is a real security issue"


def test_parse_verification_response_discard():
    """Test parsing verification response that discards the issue."""
    verifier = IssueVerifier(api_key="test", api_url="https://api.example.com")

    response = json.dumps({
        "keep": False,
        "reason": "This is an existing code issue, not introduced by this PR"
    })

    result = verifier._parse_verification_response(response)
    assert result.keep is False
    assert "existing code issue" in result.reason


def test_parse_verification_response_invalid_json():
    """Test parsing invalid verification response."""
    verifier = IssueVerifier(api_key="test", api_url="https://api.example.com")

    response = "invalid json"
    result = verifier._parse_verification_response(response)
    # 默认保留 issue
    assert result.keep is True
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/test_verifier.py -v`
Expected: FAIL (模块不存在)

- [ ] **Step 3: 创建验证器模块**

```python
# src/verifier.py

"""Issue verifier for false positive detection."""

import json
from dataclasses import dataclass
from typing import Optional

import httpx

from .models import Issue


@dataclass
class VerificationResult:
    """Result of issue verification."""
    keep: bool
    reason: str


class IssueVerifier:
    """Verify issues using a skeptic perspective."""

    def __init__(self, api_key: Optional[str] = None, api_url: Optional[str] = None, model: Optional[str] = None):
        """Initialize verifier.

        Args:
            api_key: API key for LLM service.
            api_url: API endpoint URL.
            model: Model name.
        """
        self.api_key = api_key
        self.api_url = api_url
        self.model = model or "qwen3.6-35b-a3b"

    def _build_verification_prompt(self, issue: Issue, code_context: str) -> str:
        """Build verification prompt.

        Args:
            issue: Issue to verify.
            code_context: Related code context.

        Returns:
            Formatted prompt string.
        """
        return f"""# 任务：验证代码审查 issue

## 原始 Issue
标题: {issue.title}
描述: {issue.description}
位置: {issue.location.file}:{issue.location.start_line}-{issue.location.end_line}
严重程度: {issue.severity}
分类: {issue.category}
置信度: {issue.confidence}

## 相关代码
```python
{code_context}
```

## 验证要求
请以怀疑者视角回答：
1. 这个 issue 是否确实是本次变更引入的？（不是已有代码的问题）
2. 这个 issue 的严重程度是否合理？（不应过度严重化）
3. 这个 issue 是否有足够的证据支持？（不是基于假设）

请以 JSON 格式返回：
{{
  "keep": true/false,
  "reason": "保留或过滤的原因"
}}"""

    def _parse_verification_response(self, response: str) -> VerificationResult:
        """Parse verification response.

        Args:
            response: LLM response.

        Returns:
            VerificationResult object.
        """
        try:
            # 修复 JSON
            json_str = response.strip()
            if json_str.startswith("```json"):
                json_str = json_str[7:]
            if json_str.endswith("```"):
                json_str = json_str[:-3]
            json_str = json_str.strip()

            data = json.loads(json_str)
            return VerificationResult(
                keep=data.get("keep", True),
                reason=data.get("reason", "")
            )
        except (json.JSONDecodeError, KeyError):
            # 解析失败时默认保留 issue
            return VerificationResult(keep=True, reason="Failed to parse verification response")

    def _call_llm_api(self, prompt: str) -> str:
        """Call LLM API.

        Args:
            prompt: Prompt to send to LLM.

        Returns:
            LLM response.
        """
        response = httpx.post(
            self.api_url,
            json={
                "model": self.model,
                "messages": [
                    {"role": "system", "content": "你是一位代码审查验证专家，你的任务是以怀疑者视角验证代码审查 issue 是否合理。你必须返回有效的 JSON 格式。"},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.1,
                "max_tokens": 1000
            },
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            },
            timeout=60.0
        )
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"]

    def verify_issue(self, issue: Issue, code_context: str) -> VerificationResult:
        """Verify a single issue.

        Args:
            issue: Issue to verify.
            code_context: Related code context.

        Returns:
            VerificationResult object.
        """
        prompt = self._build_verification_prompt(issue, code_context)
        response = self._call_llm_api(prompt)
        return self._parse_verification_response(response)

    def verify_issues(self, issues: list[Issue], code_contexts: dict[str, str]) -> tuple[list[Issue], list[Issue]]:
        """Verify multiple issues.

        Args:
            issues: List of issues to verify.
            code_contexts: Dict mapping file path to code context.

        Returns:
            Tuple of (confirmed_issues, rejected_issues).
        """
        confirmed = []
        rejected = []

        for issue in issues:
            # 获取相关代码上下文
            context = code_contexts.get(issue.location.file, "")

            # 验证 issue
            result = self.verify_issue(issue, context)

            # 更新 issue 状态
            issue.verification_reason = result.reason

            if result.keep:
                issue.verification_status = "confirmed"
                confirmed.append(issue)
            else:
                issue.verification_status = "rejected"
                rejected.append(issue)

        return confirmed, rejected
```

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/test_verifier.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add src/verifier.py tests/test_verifier.py
git commit -m "feat: add issue verifier for false positive detection"
```

---

### Task 4: 集成验证器到分析流程

**Files:**
- Modify: `src/llm_analyzer.py`
- Test: `tests/test_llm_analyzer.py`

- [ ] **Step 1: 写失败的测试**

```python
# tests/test_llm_analyzer.py

@patch('src.llm_analyzer.httpx.post')
def test_analyze_with_verification(mock_post):
    """Test analyzing code slices with verification."""
    # Mock 第一次调用（分析）
    analysis_response = Mock()
    analysis_response.json.return_value = {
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
                                "title": "Real issue",
                                "description": "This is a real issue",
                                "suggestion": "Fix it",
                                "location": {"file": "Test.java", "start_line": 10, "end_line": 20},
                                "confidence": 0.9
                            },
                            {
                                "id": "ISSUE-002",
                                "severity": "HIGH",
                                "category": "SECURITY",
                                "title": "False positive",
                                "description": "This is a false positive",
                                "suggestion": "Ignore it",
                                "location": {"file": "Test.java", "start_line": 30, "end_line": 40},
                                "confidence": 0.7
                            }
                        ]
                    })
                }
            }
        ]
    }
    analysis_response.raise_for_status = Mock()

    # Mock 第二次调用（验证 - 保留）
    verify_response_keep = Mock()
    verify_response_keep.json.return_value = {
        "choices": [
            {
                "message": {
                    "content": json.dumps({
                        "keep": True,
                        "reason": "This is a real security issue"
                    })
                }
            }
        ]
    }
    verify_response_keep.raise_for_status = Mock()

    # Mock 第三次调用（验证 - 过滤）
    verify_response_discard = Mock()
    verify_response_discard.json.return_value = {
        "choices": [
            {
                "message": {
                    "content": json.dumps({
                        "keep": False,
                        "reason": "This is an existing code issue"
                    })
                }
            }
        ]
    }
    verify_response_discard.raise_for_status = Mock()

    # 设置 mock 返回值顺序
    mock_post.side_effect = [analysis_response, verify_response_keep, verify_response_discard]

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

    # 测试带验证的分析
    result = analyzer.analyze(slices, "Test PR", "Test description", verify=True)
    assert len(result.issues) == 1  # 只保留验证通过的 issue
    assert result.issues[0].id == "ISSUE-001"
    assert result.issues[0].verification_status == "confirmed"
    assert result.verification_stats["total"] == 2
    assert result.verification_stats["confirmed"] == 1
    assert result.verification_stats["rejected"] == 1
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/test_llm_analyzer.py::test_analyze_with_verification -v`
Expected: FAIL (verify 参数不存在)

- [ ] **Step 3: 修改 LLMAnalyzer**

```python
# src/llm_analyzer.py

from .verifier import IssueVerifier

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
        self.verifier = IssueVerifier(api_key=api_key, api_url=api_url, model=model)

    # ... 其他方法保持不变 ...

    def analyze(self, slices: list[CodeSlice], pr_title: str, pr_description: str,
                confidence_threshold: Optional[ConfidenceThreshold] = None,
                verify: bool = False) -> ReviewResult:
        """Analyze code slices using LLM.

        Args:
            slices: List of CodeSlice objects to analyze.
            pr_title: PR title.
            pr_description: PR description.
            confidence_threshold: Confidence threshold configuration. If None, no filtering is applied.
            verify: Whether to verify issues using skeptic perspective.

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

        # Verify issues if requested
        if verify and result.issues:
            # 构建代码上下文字典
            code_contexts = {}
            for slice in slices:
                if slice.file not in code_contexts:
                    code_contexts[slice.file] = slice.function_code

            # 验证 issues
            confirmed, rejected = self.verifier.verify_issues(result.issues, code_contexts)

            # 更新结果
            result = ReviewResult(
                summary=result.summary,
                issues=confirmed,
                verification_stats={
                    "total": len(result.issues),
                    "confirmed": len(confirmed),
                    "rejected": len(rejected)
                }
            )

        return result
```

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/test_llm_analyzer.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add src/llm_analyzer.py tests/test_llm_analyzer.py
git commit -m "feat: integrate issue verifier into analysis flow"
```

---

### Task 5: 更新 CLI 支持验证选项

**Files:**
- Modify: `src/cli.py`

- [ ] **Step 1: 添加 --no-verify 选项**

```python
# src/cli.py

@cli.command()
@click.argument("pr_url")
@click.option("--token", envvar="GITHUB_TOKEN", help="GitHub personal access token")
@click.option("--api-key", envvar="LLM_API_KEY", help="LLM API key")
@click.option("--api-url", envvar="LLM_API_URL", help="LLM API endpoint URL")
@click.option("--model", envvar="LLM_MODEL", default="qwen3.6-35b-a3b", help="LLM model name")
@click.option("--output", default="report.html", help="Output HTML file path")
@click.option("--open-browser/--no-open-browser", default=True, help="Open report in browser")
@click.option("--confidence-high", default=0.8, help="Confidence threshold for HIGH severity issues")
@click.option("--confidence-medium", default=0.6, help="Confidence threshold for MEDIUM severity issues")
@click.option("--confidence-low", default=0.4, help="Confidence threshold for LOW severity issues")
@click.option("--confidence-info", default=0.2, help="Confidence threshold for INFO severity issues")
@click.option("--verify/--no-verify", default=True, help="Enable/disable issue verification")
def review(pr_url: str, token: str, api_key: str, api_url: str, model: str, output: str,
           open_browser: bool, confidence_high: float, confidence_medium: float,
           confidence_low: float, confidence_info: float, verify: bool):
    """Review a GitHub Pull Request.

    PR_URL: GitHub PR URL (e.g., https://github.com/owner/repo/pull/123)
    """
    # ... 现有代码 ...

    # Analyze with LLM
    click.echo("Analyzing code with LLM...")
    llm_analyzer = LLMAnalyzer(api_key=api_key, api_url=api_url, model=model)

    # Create confidence threshold
    confidence_threshold = ConfidenceThreshold(
        high=confidence_high,
        medium=confidence_medium,
        low=confidence_low,
        info=confidence_info
    )

    # 显示验证状态
    if verify:
        click.echo("Issue verification enabled (skeptic perspective)")

    result = llm_analyzer.analyze(all_slices, pr_info.title, pr_info.description,
                                  confidence_threshold, verify=verify)

    # 显示验证统计
    if result.verification_stats:
        stats = result.verification_stats
        click.echo(f"Verification: {stats['confirmed']} confirmed, {stats['rejected']} filtered out of {stats['total']} issues")

    click.echo(f"Found {len(result.issues)} issues")

    # ... 其余代码保持不变 ...
```

- [ ] **Step 2: 运行测试确认通过**

Run: `pytest tests/ -v`
Expected: PASS

- [ ] **Step 3: 提交**

```bash
git add src/cli.py
git commit -m "feat: add --verify/--no-verify option to CLI"
```

---

### Task 6: 更新报告展示验证统计

**Files:**
- Modify: `src/report_generator.py`

- [ ] **Step 1: 更新 HTML 模板**

```python
# src/report_generator.py - HTML_TEMPLATE 中添加验证统计展示

# 在问题统计部分后添加
{% if verification_stats %}
<div class="bg-green-50 border border-green-200 rounded-lg p-4 mb-8">
    <div class="flex items-center gap-2">
        <svg class="w-5 h-5 text-green-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"></path>
        </svg>
        <div>
            <h3 class="text-sm font-semibold text-green-800">二次验证结果</h3>
            <p class="text-sm text-green-700">
                经过二次验证，从 {{ verification_stats.total }} 个原始 issue 中过滤了 {{ verification_stats.rejected }} 个疑似误报，
                保留 {{ verification_stats.confirmed }} 个确认 issue。
            </p>
        </div>
    </div>
</div>
{% endif %}

# 在 issue 卡片中添加验证状态标签
<div class="flex space-x-2">
    <span class="px-2.5 py-0.5 rounded-full text-xs font-medium severity-{{ issue.severity|lower }}">
        {{ issue.severity }}
    </span>
    <span class="px-2.5 py-0.5 rounded-full text-xs font-medium bg-gray-100 text-gray-700 border border-gray-200">
        {{ issue.category }}
    </span>
    {% if issue.verification_status == "confirmed" %}
    <span class="px-2.5 py-0.5 rounded-full text-xs font-medium bg-green-100 text-green-700 border border-green-200">
        已验证
    </span>
    {% endif %}
</div>
```

- [ ] **Step 2: 更新 generate_html 方法**

```python
# src/report_generator.py

def generate_html(self, result: ReviewResult) -> str:
    """Generate HTML report from review result.

    Args:
        result: ReviewResult object.

    Returns:
        HTML string.
    """
    # Count issues by severity
    high_count = sum(1 for i in result.issues if i.severity == Severity.HIGH)
    medium_count = sum(1 for i in result.issues if i.severity == Severity.MEDIUM)
    low_count = sum(1 for i in result.issues if i.severity == Severity.LOW)
    info_count = sum(1 for i in result.issues if i.severity == Severity.INFO)

    # Parse diff hunks for each issue
    issues_with_diff = []
    for issue in result.issues:
        # Create a copy of issue attributes
        issue_data = {
            'id': issue.id,
            'severity': issue.severity,
            'category': issue.category,
            'title': issue.title,
            'description': issue.description,
            'suggestion': issue.suggestion,
            'location': issue.location,
            'confidence': issue.confidence,
            'code_snippet': issue.code_snippet,
            'function_name': issue.function_name,
            'diff_hunk': issue.diff_hunk,
            'diff_lines': parse_diff_hunk(issue.diff_hunk) if issue.diff_hunk else [],
            'verification_status': issue.verification_status,
            'verification_reason': issue.verification_reason,
        }
        issues_with_diff.append(issue_data)

    return self.template.render(
        summary=result.summary,
        issues=issues_with_diff,
        high_count=high_count,
        medium_count=medium_count,
        low_count=low_count,
        info_count=info_count,
        verification_stats=result.verification_stats,
    )
```

- [ ] **Step 3: 运行测试确认通过**

Run: `pytest tests/test_report_generator.py -v`
Expected: PASS

- [ ] **Step 4: 提交**

```bash
git add src/report_generator.py
git commit -m "feat: display verification stats in HTML report"
```

---

## Phase 2：反馈闭环 + 历史学习

### Task 7: 创建反馈数据模型

**Files:**
- Modify: `src/models.py`
- Test: `tests/test_models.py`

- [ ] **Step 1: 写失败的测试**

```python
# tests/test_models.py

def test_issue_feedback_creation():
    """Test IssueFeedback creation."""
    from src.models import IssueFeedback
    feedback = IssueFeedback(
        issue_id="ISSUE-001",
        pr_url="https://github.com/owner/repo/pull/123",
        feedback_type="confirmed",
        user_comment="This is a real issue",
        timestamp="2026-05-31T10:00:00"
    )
    assert feedback.issue_id == "ISSUE-001"
    assert feedback.feedback_type == "confirmed"
    assert feedback.user_comment == "This is a real issue"
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/test_models.py::test_issue_feedback_creation -v`
Expected: FAIL (类不存在)

- [ ] **Step 3: 添加 IssueFeedback 模型**

```python
# src/models.py

@dataclass
class IssueFeedback:
    """User feedback on an issue."""
    issue_id: str
    pr_url: str
    feedback_type: str  # "confirmed" / "false_positive" / "false_negative"
    user_comment: str = ""
    timestamp: str = ""
```

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/test_models.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add src/models.py tests/test_models.py
git commit -m "feat: add IssueFeedback model for user feedback"
```

---

### Task 8: 创建反馈存储模块

**Files:**
- Create: `src/feedback.py`
- Test: `tests/test_feedback.py`

- [ ] **Step 1: 写失败的测试**

```python
# tests/test_feedback.py

"""Tests for feedback storage."""

import tempfile
import os

from src.feedback import FeedbackStore
from src.models import IssueFeedback


def test_save_feedback():
    """Test saving feedback to database."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
        db_path = tmp.name

    try:
        store = FeedbackStore(db_path)

        feedback = IssueFeedback(
            issue_id="ISSUE-001",
            pr_url="https://github.com/owner/repo/pull/123",
            feedback_type="confirmed",
            user_comment="This is a real issue",
            timestamp="2026-05-31T10:00:00"
        )

        store.save_feedback(feedback, issue_title="SQL Injection",
                           issue_category="SECURITY", issue_severity="HIGH",
                           issue_confidence=0.9)

        # 验证数据已保存
        stats = store.get_stats()
        assert stats["total_feedback"] == 1
        assert stats["confirmed"] == 1
        assert stats["false_positives"] == 0
    finally:
        os.unlink(db_path)


def test_get_stats_by_category():
    """Test getting stats grouped by category."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
        db_path = tmp.name

    try:
        store = FeedbackStore(db_path)

        # 保存多个反馈
        for i in range(5):
            feedback = IssueFeedback(
                issue_id=f"ISSUE-{i:03d}",
                pr_url="https://github.com/owner/repo/pull/123",
                feedback_type="confirmed" if i < 3 else "false_positive",
                timestamp="2026-05-31T10:00:00"
            )
            store.save_feedback(feedback, issue_title=f"Issue {i}",
                               issue_category="SECURITY" if i < 3 else "STYLE",
                               issue_severity="HIGH", issue_confidence=0.8)

        stats = store.get_stats_by_category()
        assert stats["SECURITY"]["confirmed"] == 3
        assert stats["STYLE"]["false_positives"] == 2
    finally:
        os.unlink(db_path)
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/test_feedback.py -v`
Expected: FAIL (模块不存在)

- [ ] **Step 3: 创建反馈存储模块**

```python
# src/feedback.py

"""Feedback storage for issue verification."""

import sqlite3
from pathlib import Path
from typing import Optional

from .models import IssueFeedback


class FeedbackStore:
    """Store and retrieve issue feedback."""

    def __init__(self, db_path: str = "feedback.db"):
        """Initialize feedback store.

        Args:
            db_path: Path to SQLite database file.
        """
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        """Initialize database tables."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS issue_feedback (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    issue_id TEXT NOT NULL,
                    pr_url TEXT NOT NULL,
                    issue_title TEXT,
                    issue_category TEXT,
                    issue_severity TEXT,
                    issue_confidence REAL,
                    feedback_type TEXT NOT NULL,
                    user_comment TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            conn.execute("""
                CREATE TABLE IF NOT EXISTS review_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    pr_url TEXT NOT NULL,
                    total_issues INTEGER,
                    confirmed_issues INTEGER,
                    false_positives INTEGER,
                    model_used TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

    def save_feedback(self, feedback: IssueFeedback,
                      issue_title: str = "",
                      issue_category: str = "",
                      issue_severity: str = "",
                      issue_confidence: float = 0.0):
        """Save feedback to database.

        Args:
            feedback: IssueFeedback object.
            issue_title: Issue title.
            issue_category: Issue category.
            issue_severity: Issue severity.
            issue_confidence: Issue confidence score.
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT INTO issue_feedback
                (issue_id, pr_url, issue_title, issue_category, issue_severity,
                 issue_confidence, feedback_type, user_comment, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                feedback.issue_id,
                feedback.pr_url,
                issue_title,
                issue_category,
                issue_severity,
                issue_confidence,
                feedback.feedback_type,
                feedback.user_comment,
                feedback.timestamp
            ))

    def get_stats(self) -> dict:
        """Get overall feedback statistics.

        Returns:
            Dict with statistics.
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("""
                SELECT
                    COUNT(*) as total,
                    SUM(CASE WHEN feedback_type = 'confirmed' THEN 1 ELSE 0 END) as confirmed,
                    SUM(CASE WHEN feedback_type = 'false_positive' THEN 1 ELSE 0 END) as false_positives,
                    SUM(CASE WHEN feedback_type = 'false_negative' THEN 1 ELSE 0 END) as false_negatives
                FROM issue_feedback
            """)
            row = cursor.fetchone()
            return {
                "total_feedback": row[0],
                "confirmed": row[1],
                "false_positives": row[2],
                "false_negatives": row[3]
            }

    def get_stats_by_category(self) -> dict:
        """Get feedback statistics grouped by category.

        Returns:
            Dict mapping category to statistics.
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("""
                SELECT
                    issue_category,
                    SUM(CASE WHEN feedback_type = 'confirmed' THEN 1 ELSE 0 END) as confirmed,
                    SUM(CASE WHEN feedback_type = 'false_positive' THEN 1 ELSE 0 END) as false_positives,
                    SUM(CASE WHEN feedback_type = 'false_negative' THEN 1 ELSE 0 END) as false_negatives
                FROM issue_feedback
                GROUP BY issue_category
            """)

            stats = {}
            for row in cursor.fetchall():
                stats[row[0]] = {
                    "confirmed": row[1],
                    "false_positives": row[2],
                    "false_negatives": row[3]
                }
            return stats

    def get_stats_by_severity(self) -> dict:
        """Get feedback statistics grouped by severity.

        Returns:
            Dict mapping severity to statistics.
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("""
                SELECT
                    issue_severity,
                    SUM(CASE WHEN feedback_type = 'confirmed' THEN 1 ELSE 0 END) as confirmed,
                    SUM(CASE WHEN feedback_type = 'false_positive' THEN 1 ELSE 0 END) as false_positives,
                    SUM(CASE WHEN feedback_type = 'false_negative' THEN 1 ELSE 0 END) as false_negatives
                FROM issue_feedback
                GROUP BY issue_severity
            """)

            stats = {}
            for row in cursor.fetchall():
                stats[row[0]] = {
                    "confirmed": row[1],
                    "false_positives": row[2],
                    "false_negatives": row[3]
                }
            return stats

    def get_false_positive_rate_by_confidence(self) -> list[dict]:
        """Get false positive rate grouped by confidence intervals.

        Returns:
            List of dicts with confidence intervals and false positive rates.
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("""
                SELECT
                    CASE
                        WHEN issue_confidence >= 0.9 THEN '0.9-1.0'
                        WHEN issue_confidence >= 0.8 THEN '0.8-0.9'
                        WHEN issue_confidence >= 0.7 THEN '0.7-0.8'
                        WHEN issue_confidence >= 0.6 THEN '0.6-0.7'
                        ELSE '0.5-0.6'
                    END as confidence_range,
                    COUNT(*) as total,
                    SUM(CASE WHEN feedback_type = 'false_positive' THEN 1 ELSE 0 END) as false_positives
                FROM issue_feedback
                GROUP BY confidence_range
                ORDER BY confidence_range DESC
            """)

            results = []
            for row in cursor.fetchall():
                total = row[1]
                false_positives = row[2]
                fp_rate = false_positives / total if total > 0 else 0
                results.append({
                    "confidence_range": row[0],
                    "total": total,
                    "false_positives": false_positives,
                    "false_positive_rate": fp_rate
                })
            return results
```

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/test_feedback.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add src/feedback.py tests/test_feedback.py
git commit -m "feat: add feedback store for issue verification history"
```

---

### Task 9: 创建统计分析模块

**Files:**
- Create: `src/stats.py`
- Test: `tests/test_stats.py`

- [ ] **Step 1: 写失败的测试**

```python
# tests/test_stats.py

"""Tests for statistics analysis."""

import tempfile
import os

from src.stats import StatsAnalyzer
from src.feedback import FeedbackStore
from src.models import IssueFeedback


def test_calculate_adaptive_threshold():
    """Test adaptive threshold calculation."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
        db_path = tmp.name

    try:
        store = FeedbackStore(db_path)

        # 添加一些测试数据
        for i in range(10):
            feedback = IssueFeedback(
                issue_id=f"ISSUE-{i:03d}",
                pr_url="https://github.com/owner/repo/pull/123",
                feedback_type="confirmed" if i < 7 else "false_positive",
                timestamp="2026-05-31T10:00:00"
            )
            store.save_feedback(feedback, issue_title=f"Issue {i}",
                               issue_category="SECURITY",
                               issue_severity="HIGH",
                               issue_confidence=0.7 + (i * 0.03))

        analyzer = StatsAnalyzer(store)

        # 测试阈值计算
        threshold = analyzer.calculate_adaptive_threshold("SECURITY", target_fp_rate=0.1)
        assert threshold >= 0.5
        assert threshold <= 1.0
    finally:
        os.unlink(db_path)
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/test_stats.py -v`
Expected: FAIL (模块不存在)

- [ ] **Step 3: 创建统计分析模块**

```python
# src/stats.py

"""Statistics analysis for feedback data."""

import numpy as np
from typing import Optional

from .feedback import FeedbackStore


class StatsAnalyzer:
    """Analyze feedback statistics."""

    def __init__(self, store: FeedbackStore):
        """Initialize stats analyzer.

        Args:
            store: FeedbackStore instance.
        """
        self.store = store

    def calculate_fp_rate_at_threshold(self, data: list[dict], threshold: float) -> float:
        """Calculate false positive rate at a given threshold.

        Args:
            data: List of dicts with 'confidence' and 'feedback_type'.
            threshold: Confidence threshold.

        Returns:
            False positive rate (0.0-1.0).
        """
        filtered = [d for d in data if d["confidence"] >= threshold]
        if not filtered:
            return 0.0

        fp_count = sum(1 for d in filtered if d["feedback_type"] == "false_positive")
        return fp_count / len(filtered)

    def calculate_adaptive_threshold(self, category: str, target_fp_rate: float = 0.1) -> float:
        """Calculate adaptive threshold based on historical feedback.

        Args:
            category: Issue category.
            target_fp_rate: Target false positive rate.

        Returns:
            Optimal threshold (0.5-1.0).
        """
        import sqlite3

        with sqlite3.connect(self.store.db_path) as conn:
            cursor = conn.execute("""
                SELECT issue_confidence, feedback_type
                FROM issue_feedback
                WHERE issue_category = ?
            """, [category])

            data = [{"confidence": row[0], "feedback_type": row[1]} for row in cursor.fetchall()]

        if not data:
            return 0.8  # 默认阈值

        # 找到使误报率 <= target_fp_rate 的最低阈值
        for threshold in np.arange(0.5, 1.0, 0.05):
            fp_rate = self.calculate_fp_rate_at_threshold(data, threshold)
            if fp_rate <= target_fp_rate:
                return float(threshold)

        return 0.8  # 默认阈值

    def get_high_fp_categories(self, min_samples: int = 10, fp_threshold: float = 0.3) -> list[str]:
        """Get categories with high false positive rates.

        Args:
            min_samples: Minimum number of samples required.
            fp_threshold: False positive rate threshold.

        Returns:
            List of category names with high FP rates.
        """
        stats = self.store.get_stats_by_category()
        high_fp_categories = []

        for category, counts in stats.items():
            total = counts["confirmed"] + counts["false_positives"] + counts["false_negatives"]
            if total < min_samples:
                continue

            fp_rate = counts["false_positives"] / total
            if fp_rate >= fp_threshold:
                high_fp_categories.append(category)

        return high_fp_categories
```

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/test_stats.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add src/stats.py tests/test_stats.py
git commit -m "feat: add statistics analyzer for adaptive thresholds"
```

---

### Task 10: 更新报告支持反馈收集

**Files:**
- Modify: `src/report_generator.py`

- [ ] **Step 1: 更新 HTML 模板添加反馈按钮**

```python
# src/report_generator.py - HTML_TEMPLATE 中添加反馈功能

# 在每个 issue 卡片底部添加
<div class="mt-4 pt-4 border-t border-gray-200">
    <div class="flex items-center justify-between">
        <span class="text-xs text-gray-500">这个 issue 对你有帮助吗？</span>
        <div class="flex space-x-2">
            <button onclick="markFeedback('{{ issue.id }}', 'confirmed')"
                    class="px-3 py-1 text-xs font-medium text-green-700 bg-green-100 rounded hover:bg-green-200 transition-colors">
                ✅ 确认有效
            </button>
            <button onclick="markFeedback('{{ issue.id }}', 'false_positive')"
                    class="px-3 py-1 text-xs font-medium text-red-700 bg-red-100 rounded hover:bg-red-200 transition-colors">
                ❌ 标记误报
            </button>
        </div>
    </div>
</div>

# 在页面底部添加 JavaScript
<script>
const feedbackData = {};

function markFeedback(issueId, type) {
    feedbackData[issueId] = type;

    // 更新按钮样式
    const buttons = document.querySelectorAll(`#issue-${issueId} button`);
    buttons.forEach(btn => {
        btn.classList.remove('bg-green-100', 'bg-red-100');
        btn.classList.add('bg-gray-100');
    });

    event.target.classList.remove('bg-gray-100');
    event.target.classList.add(type === 'confirmed' ? 'bg-green-200' : 'bg-red-200');
}

function submitFeedback() {
    const feedback = Object.entries(feedbackData).map(([issueId, type]) => ({
        issue_id: issueId,
        feedback_type: type,
        timestamp: new Date().toISOString()
    }));

    // 这里可以添加实际的提交逻辑
    console.log('Feedback:', feedback);
    alert('感谢您的反馈！');
}
</script>

# 在报告底部添加提交按钮
<div class="mt-8 flex justify-center">
    <button onclick="submitFeedback()"
            class="px-6 py-3 text-sm font-medium text-white bg-blue-600 rounded-lg hover:bg-blue-700 transition-colors">
        提交反馈
    </button>
</div>
```

- [ ] **Step 2: 运行测试确认通过**

Run: `pytest tests/test_report_generator.py -v`
Expected: PASS

- [ ] **Step 3: 提交**

```bash
git add src/report_generator.py
git commit -m "feat: add feedback buttons to HTML report"
```

---

### Task 11: 集成反馈到 CLI

**Files:**
- Modify: `src/cli.py`

- [ ] **Step 1: 添加 feedback 命令**

```python
# src/cli.py

from .feedback import FeedbackStore
from .stats import StatsAnalyzer

@cli.command()
@click.option("--db", default="feedback.db", help="Feedback database path")
def stats(db: str):
    """Show feedback statistics."""
    store = FeedbackStore(db)
    analyzer = StatsAnalyzer(store)

    # 显示总体统计
    overall = store.get_stats()
    click.echo("=== 反馈统计 ===")
    click.echo(f"总反馈数: {overall['total_feedback']}")
    click.echo(f"确认有效: {overall['confirmed']}")
    click.echo(f"误报: {overall['false_positives']}")
    click.echo(f"漏报: {overall['false_negatives']}")

    if overall['total_feedback'] > 0:
        fp_rate = overall['false_positives'] / overall['total_feedback']
        click.echo(f"误报率: {fp_rate:.1%}")

    # 显示高误报分类
    high_fp = analyzer.get_high_fp_categories()
    if high_fp:
        click.echo("\n=== 高误报分类 ===")
        for cat in high_fp:
            click.echo(f"  - {cat}")

    # 显示自适应阈值建议
    click.echo("\n=== 自适应阈值建议 ===")
    for category in ["SECURITY", "PERFORMANCE", "BUG", "STYLE"]:
        threshold = analyzer.calculate_adaptive_threshold(category)
        click.echo(f"  {category}: {threshold:.2f}")
```

- [ ] **Step 2: 运行测试确认通过**

Run: `pytest tests/ -v`
Expected: PASS

- [ ] **Step 3: 提交**

```bash
git add src/cli.py
git commit -m "feat: add stats command for feedback analysis"
```

---

## 最终验证

### Task 12: 运行完整测试套件

- [ ] **Step 1: 运行所有测试**

Run: `pytest tests/ -v`
Expected: 所有测试通过

- [ ] **Step 2: 检查代码覆盖率**

Run: `pytest tests/ --cov=src --cov-report=term-missing`
Expected: 覆盖率 >= 80%

- [ ] **Step 3: 提交最终版本**

```bash
git add -A
git commit -m "feat: complete false positive/negative control system"
```
