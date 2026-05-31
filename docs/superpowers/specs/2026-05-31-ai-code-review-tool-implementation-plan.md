# AI 代码评审工具实现计划

**日期：** 2026-05-31

---

## 概述

基于设计文档，实现 code-sentinel 的核心功能，使其成为一个真正可用的 AI 代码评审工具。

---

## 实现阶段

### 阶段 1：核心功能实现

#### 1.1 实现 LLM API 调用模块

**目标**：真正调用 LLM API 进行代码分析

**具体工作**：
1. 修改 `src/llm_analyzer.py`
2. 使用 httpx 实现异步 LLM API 调用
3. 支持 OpenAI 兼容 API 格式
4. 支持重试机制

**实现细节**：
```python
import httpx
from typing import Optional
from .models import ReviewResult
from .languages.base import CodeSlice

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

    async def call_llm_api(self, prompt: str) -> str:
        """Call LLM API.

        Args:
            prompt: Prompt to send to LLM.

        Returns:
            LLM response.
        """
        async with httpx.AsyncClient() as client:
            response = await client.post(
                self.api_url,
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": "系统提示词"},
                        {"role": "user", "content": prompt}
                    ],
                    "temperature": 0.1,
                    "max_tokens": 4000
                },
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json"
                },
                timeout=30.0
            )
            response.raise_for_status()
            data = response.json()
            return data["choices"][0]["message"]["content"]

    def analyze(self, slices: list[CodeSlice], pr_title: str, pr_description: str) -> ReviewResult:
        """Analyze code slices using LLM.

        Args:
            slices: List of CodeSlice objects to analyze.
            pr_title: PR title.
            pr_description: PR description.

        Returns:
            ReviewResult object with analysis results.
        """
        # Build prompt
        prompt = self.build_prompt(slices, pr_title, pr_description)

        # Call LLM API
        response = self.call_llm_api(prompt)

        # Parse response
        result = self.parse_response(response)

        return result
```

**验证方式**：
- 编写单元测试，验证 LLM API 调用
- 编写集成测试，验证完整流程

#### 1.2 添加 JSON 三层防御机制

**目标**：确保 LLM 返回的 JSON 可靠解析

**具体工作**：
1. 修改 `src/llm_analyzer.py`
2. 添加 JSON Repair 功能
3. 添加 Schema 校验功能

**实现细节**：
```python
import json
import re
from pydantic import BaseModel, ValidationError
from typing import List, Optional

class IssueLocation(BaseModel):
    file: str
    start_line: int
    end_line: int

class Issue(BaseModel):
    id: str
    severity: str
    category: str
    title: str
    description: str
    suggestion: str
    location: IssueLocation
    confidence: float

class ReviewResult(BaseModel):
    summary: str
    issues: List[Issue]

class LLMAnalyzer:
    # ... 其他代码 ...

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

        # Remove trailing commas
        json_str = re.sub(r',\s*}', '}', json_str)
        json_str = re.sub(r',\s*]', ']', json_str)

        return json_str

    def parse_response(self, response: str) -> ReviewResult:
        """Parse LLM response.

        Args:
            response: LLM response.

        Returns:
            ReviewResult object.
        """
        # Repair JSON
        json_str = self.repair_json(response)

        # Parse JSON
        try:
            data = json.loads(json_str)
        except json.JSONDecodeError as e:
            raise ValueError(f"Failed to parse JSON: {e}")

        # Validate schema
        try:
            result = ReviewResult(**data)
        except ValidationError as e:
            raise ValueError(f"Failed to validate schema: {e}")

        return result
```

**验证方式**：
- 编写单元测试，验证 JSON Repair 功能
- 编写单元测试，验证 Schema 校验功能

#### 1.3 优化提示词工程

**目标**：提高分析准确性，减少误报和漏报

**具体工作**：
1. 创建 `prompts/` 目录
2. 添加系统提示词模板
3. 添加用户提示词模板
4. 修改 `src/llm_analyzer.py`，使用提示词模板

**实现细节**：
```python
# prompts/system_prompt.txt
你是一位资深代码审查专家，擅长识别代码中的安全漏洞、性能问题和质量问题。

你的任务是分析代码变更，识别潜在的问题，并提供具体的改进建议。

你必须返回有效的 JSON 格式，包含以下字段：
- summary: 审查总结
- issues: 问题列表，每个问题包含 id、severity、category、title、description、suggestion、location、confidence

请确保：
1. 问题描述准确、具体
2. 修复建议可操作
3. 置信度反映问题的真实程度
4. 优先识别高风险问题

# prompts/user_prompt.txt
# 代码审查任务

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
```

**验证方式**：
- 编写单元测试，验证提示词生成
- 编写集成测试，验证 LLM 分析结果

#### 1.4 实现置信度阈值过滤

**目标**：减少误报，提高结果质量

**具体工作**：
1. 修改 `src/models.py`，添加置信度阈值配置
2. 修改 `src/cli.py`，添加置信度阈值参数
3. 修改 `src/llm_analyzer.py`，实现过滤逻辑

**实现细节**：
```python
# src/models.py
@dataclass
class ConfidenceThreshold:
    """Confidence threshold configuration."""
    high: float = 0.8
    medium: float = 0.6
    low: float = 0.4
    info: float = 0.2

# src/cli.py
@cli.command()
@click.option("--confidence-high", default=0.8, help="Confidence threshold for HIGH severity issues")
@click.option("--confidence-medium", default=0.6, help="Confidence threshold for MEDIUM severity issues")
@click.option("--confidence-low", default=0.4, help="Confidence threshold for LOW severity issues")
@click.option("--confidence-info", default=0.2, help="Confidence threshold for INFO severity issues")
def review(pr_url: str, token: str, api_key: str, api_url: str, model: str, output: str, open_browser: bool, confidence_high: float, confidence_medium: float, confidence_low: float, confidence_info: float):
    # ... 其他代码 ...

    # Create confidence threshold
    confidence_threshold = ConfidenceThreshold(
        high=confidence_high,
        medium=confidence_medium,
        low=confidence_low,
        info=confidence_info
    )

    # Analyze with LLM
    llm_analyzer = LLMAnalyzer(api_key=api_key, api_url=api_url, model=model)
    result = llm_analyzer.analyze(all_slices, pr_info.title, pr_info.description, confidence_threshold)

# src/llm_analyzer.py
class LLMAnalyzer:
    # ... 其他代码 ...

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

    def analyze(self, slices: list[CodeSlice], pr_title: str, pr_description: str, confidence_threshold: ConfidenceThreshold) -> ReviewResult:
        # ... 其他代码 ...

        # Filter issues
        filtered_issues = self.filter_issues(result.issues, confidence_threshold)

        return ReviewResult(
            summary=result.summary,
            issues=filtered_issues
        )
```

**验证方式**：
- 编写单元测试，验证过滤逻辑
- 编写集成测试，验证完整流程

#### 1.5 完善模型选择功能

**目标**：支持多种 LLM 模型

**具体工作**：
1. 修改 `src/cli.py`，添加模型配置参数
2. 修改 `src/llm_analyzer.py`，支持模型配置
3. 添加模型验证功能

**实现细节**：
```python
# src/cli.py
@cli.command()
@click.option("--model", envvar="LLM_MODEL", default="qwen3.6-35b-a3b", help="LLM model name")
@click.option("--temperature", envvar="LLM_TEMPERATURE", default=0.1, help="LLM temperature")
@click.option("--max-tokens", envvar="LLM_MAX_TOKENS", default=4000, help="LLM max tokens")
def review(pr_url: str, token: str, api_key: str, api_url: str, model: str, output: str, open_browser: bool, confidence_high: float, confidence_medium: float, confidence_low: float, confidence_info: float, temperature: float, max_tokens: int):
    # ... 其他代码 ...

    # Create LLM analyzer
    llm_analyzer = LLMAnalyzer(
        api_key=api_key,
        api_url=api_url,
        model=model,
        temperature=temperature,
        max_tokens=max_tokens
    )

# src/llm_analyzer.py
class LLMAnalyzer:
    def __init__(self, api_key: Optional[str] = None, api_url: Optional[str] = None, model: Optional[str] = None, temperature: float = 0.1, max_tokens: int = 4000):
        """Initialize LLM analyzer.

        Args:
            api_key: API key for LLM service.
            api_url: API endpoint URL.
            model: Model name.
            temperature: Temperature parameter.
            max_tokens: Max tokens parameter.
        """
        self.api_key = api_key
        self.api_url = api_url
        self.model = model or "qwen3.6-35b-a3b"
        self.temperature = temperature
        self.max_tokens = max_tokens

    async def call_llm_api(self, prompt: str) -> str:
        """Call LLM API.

        Args:
            prompt: Prompt to send to LLM.

        Returns:
            LLM response.
        """
        async with httpx.AsyncClient() as client:
            response = await client.post(
                self.api_url,
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": "系统提示词"},
                        {"role": "user", "content": prompt}
                    ],
                    "temperature": self.temperature,
                    "max_tokens": self.max_tokens
                },
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json"
                },
                timeout=30.0
            )
            response.raise_for_status()
            data = response.json()
            return data["choices"][0]["message"]["content"]
```

**验证方式**：
- 编写单元测试，验证模型配置
- 编写集成测试，验证完整流程

### 阶段 2：测试与优化

#### 2.1 编写单元测试

**目标**：确保代码质量，覆盖率不低于 80%

**具体工作**：
1. 修改 `tests/test_llm_analyzer.py`
2. 添加 LLM API 调用测试
3. 添加 JSON 防御测试
4. 添加置信度过滤测试

**测试用例**：
```python
# tests/test_llm_analyzer.py
import pytest
from unittest.mock import Mock, patch
from src.llm_analyzer import LLMAnalyzer
from src.models import ConfidenceThreshold

def test_llm_analyzer_initialization():
    """Test LLM analyzer initialization."""
    analyzer = LLMAnalyzer(api_key="test-key", api_url="https://api.example.com", model="test-model")
    assert analyzer.api_key == "test-key"
    assert analyzer.api_url == "https://api.example.com"
    assert analyzer.model == "test-model"

def test_repair_json():
    """Test JSON repair functionality."""
    analyzer = LLMAnalyzer()

    # Test removing markdown code blocks
    json_str = '```json\n{"key": "value"}\n```'
    repaired = analyzer.repair_json(json_str)
    assert repaired == '{"key": "value"}'

    # Test removing trailing commas
    json_str = '{"key": "value",}'
    repaired = analyzer.repair_json(json_str)
    assert repaired == '{"key": "value"}'

def test_filter_issues():
    """Test issue filtering functionality."""
    analyzer = LLMAnalyzer()
    confidence_threshold = ConfidenceThreshold(high=0.8, medium=0.6, low=0.4, info=0.2)

    issues = [
        Mock(severity="HIGH", confidence=0.9),
        Mock(severity="HIGH", confidence=0.7),
        Mock(severity="MEDIUM", confidence=0.5),
        Mock(severity="LOW", confidence=0.3),
    ]

    filtered = analyzer.filter_issues(issues, confidence_threshold)
    assert len(filtered) == 2
    assert filtered[0].confidence == 0.9
    assert filtered[1].confidence == 0.7
```

#### 2.2 编写集成测试

**目标**：确保完整流程正常工作

**具体工作**：
1. 修改 `tests/test_integration.py`
2. 添加完整流程测试
3. 添加错误处理测试

**测试用例**：
```python
# tests/test_integration.py
import pytest
from unittest.mock import Mock, patch
from src.cli import review

def test_review_command():
    """Test review command."""
    with patch('src.cli.GitHubClient') as mock_github_client:
        with patch('src.cli.ContextSlicer') as mock_context_slicer:
            with patch('src.cli.LLMAnalyzer') as mock_llm_analyzer:
                with patch('src.cli.ReportGenerator') as mock_report_generator:
                    # Mock GitHub client
                    mock_github_client.return_value.parse_pr_url.return_value = ("owner", "repo", 123)
                    mock_github_client.return_value.get_pr_info.return_value = Mock(title="Test PR", description="Test description")
                    mock_github_client.return_value.get_pr_files.return_value = []
                    mock_github_client.return_value.get_pr_head_sha.return_value = "abc123"

                    # Mock context slicer
                    mock_context_slicer.return_value.slice_file.return_value = []

                    # Mock LLM analyzer
                    mock_llm_analyzer.return_value.analyze.return_value = Mock(summary="Test summary", issues=[])

                    # Mock report generator
                    mock_report_generator.return_value.save_report.return_value = Mock()

                    # Run review command
                    result = review(pr_url="https://github.com/owner/repo/pull/123", token="test-token", api_key="test-key", api_url="https://api.example.com", model="test-model", output="report.html", open_browser=False, confidence_high=0.8, confidence_medium=0.6, confidence_low=0.4, confidence_info=0.2, temperature=0.1, max_tokens=4000)

                    # Verify
                    assert result is None
```

#### 2.3 优化性能

**目标**：提高响应速度，优化资源占用

**具体工作**：
1. 优化 httpx 异步调用
2. 优化上下文大小控制
3. 优化提示词长度

**优化策略**：
- 使用连接池
- 控制并发请求
- 优化提示词长度

#### 2.4 完善文档

**目标**：提供完整的文档

**具体工作**：
1. 更新 README.md
2. 添加 API 文档
3. 添加使用示例

### 阶段 3：未来扩展

#### 3.1 多语言支持扩展

**目标**：支持更多编程语言

**具体工作**：
1. 添加 Go 语言支持
2. 添加 Rust 语言支持
3. 添加 C++ 语言支持

#### 3.2 Web 应用形态

**目标**：提供 Web 界面

**具体工作**：
1. 添加 FastAPI 适配层
2. 提供 Web 界面
3. 支持批量分析

#### 3.3 GitHub Bot

**目标**：实现自动 Review

**具体工作**：
1. 接入 Webhook
2. 自动添加评论
3. 支持自定义规则

#### 3.4 跨文件依赖分析

**目标**：分析函数调用关系

**具体工作**：
1. 接入 Language Server Protocol
2. 分析函数调用关系
3. 识别潜在的连锁影响

---

## 时间计划

### 阶段 1：核心功能实现（1-2 周）

1. 实现 LLM API 调用模块（2-3 天）
2. 添加 JSON 三层防御机制（1-2 天）
3. 优化提示词工程（1-2 天）
4. 实现置信度阈值过滤（1 天）
5. 完善模型选择功能（1 天）

### 阶段 2：测试与优化（1 周）

1. 编写单元测试（2-3 天）
2. 编写集成测试（1-2 天）
3. 优化性能（1 天）
4. 完善文档（1 天）

### 阶段 3：未来扩展（按需）

1. 多语言支持扩展（按需）
2. Web 应用形态（按需）
3. GitHub Bot（按需）
4. 跨文件依赖分析（按需）

---

## 风险与应对

### 风险 1：LLM API 调用失败

**应对**：
- 实现重试机制
- 提供友好的错误提示
- 支持切换模型

### 风险 2：JSON 解析失败

**应对**：
- 实现 JSON Repair 功能
- 实现 Schema 校验降级
- 记录解析失败的原因

### 风险 3：分析准确性不高

**应对**：
- 优化提示词工程
- 调整置信度阈值
- 收集用户反馈

### 风险 4：响应速度慢

**应对**：
- 优化 httpx 异步调用
- 控制上下文大小
- 优化提示词长度

---

## 成功标准

### 功能标准

1. **PR 变更总结**：能够生成简洁、准确的 PR 变更总结
2. **风险代码识别**：能够识别常见的代码风险（安全、性能、质量等）
3. **Review 建议生成**：能够提供具体、可操作的改进建议
4. **分析准确性**：误报率低于 20%，漏报率低于 30%
5. **上下文理解**：能够准确提取变更方法的上下文
6. **误报与漏报控制**：通过置信度阈值过滤，减少噪音

### 性能标准

1. **响应速度**：单个 PR 分析时间不超过 60 秒
2. **资源占用**：内存占用不超过 500MB
3. **并发支持**：支持同时分析多个 PR（未来扩展）

### 用户体验标准

1. **CLI 工具**：参数清晰，帮助信息完整
2. **HTML 报告**：美观、易读、可分享
3. **错误提示**：清晰、友好、有帮助

### 技术标准

1. **代码质量**：符合 PEP 8 规范，有完整的类型注解
2. **测试覆盖**：单元测试覆盖率不低于 80%
3. **文档完整**：有完整的 README 和 API 文档