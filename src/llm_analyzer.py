"""LLM analyzer for code review."""

import json
from typing import Optional

import httpx
from pydantic import BaseModel, ValidationError

from .models import Issue, ReviewResult, Severity, Category, CodeLocation
from .context_slicer import ContextSlice


class IssueSchema(BaseModel):
    """Schema for a single issue in LLM output."""
    id: str
    severity: str
    category: str
    title: str
    description: str
    suggestion: str
    location: dict
    confidence: float


class ReviewResultSchema(BaseModel):
    """Schema for LLM review result."""
    summary: str
    issues: list[IssueSchema]


SYSTEM_PROMPT = """你是一个专业的 Java 代码评审专家。请分析以下代码变更，识别潜在问题并提供建议。

## 输出要求

请严格按照以下 JSON 格式输出，不要包含任何 Markdown 代码块标记或额外解释：

{
  "summary": "本次 PR 的变更总结",
  "issues": [
    {
      "id": "ISS-001",
      "severity": "HIGH",
      "category": "TRANSACTION",
      "title": "问题标题",
      "description": "问题描述",
      "suggestion": "修复建议",
      "location": {
        "file": "文件路径",
        "start_line": 10,
        "end_line": 20
      },
      "confidence": 0.95
    }
  ]
}

## 字段说明

- severity: HIGH | MEDIUM | LOW | INFO
- category: TRANSACTION | SQL_RISK | RESOURCE_LEAK | CONCURRENCY | EXCEPTION | SECURITY | OTHER
- confidence: 0.0-1.0，表示分析的置信度

## 分析重点

1. 事务失效：同类自调用、缺少 @Transactional
2. SQL 风险：MyBatis ${} 拼接、缺少参数校验
3. 资源泄漏：流、连接未关闭
4. 并发安全：线程安全、锁使用
5. 异常处理：吞异常、泛化捕获
6. 安全漏洞：硬编码密码、SQL 注入
"""

FEW_SHOT_EXAMPLE = """
## 示例输入

文件: OrderService.java
方法: processPayment
代码:
```java
public void processPayment(Order order) {
    orderRepository.save(order);
    wechatPay.charge(order);
}
```

## 示例输出

{
  "summary": "新增订单支付处理方法",
  "issues": [
    {
      "id": "ISS-001",
      "severity": "HIGH",
      "category": "TRANSACTION",
      "title": "缺少事务注解",
      "description": "processPayment 方法执行了数据库保存和外部支付调用，但缺少 @Transactional 注解，无法保证数据一致性。",
      "suggestion": "添加 @Transactional 注解，确保 save 和 charge 操作在同一事务中。",
      "location": {
        "file": "OrderService.java",
        "start_line": 45,
        "end_line": 48
      },
      "confidence": 0.92
    }
  ]
}
"""


class LLMAnalyzer:
    """Analyzer that uses LLM to review code."""

    def __init__(self, api_key: str, api_url: str, model: str = "Qwen2.5-Coder-32B-Instruct"):
        """Initialize LLM analyzer.

        Args:
            api_key: LLM API key.
            api_url: LLM API endpoint URL.
            model: Model name to use.
        """
        self.api_key = api_key
        self.api_url = api_url
        self.model = model
        self.client = httpx.Client(timeout=60.0)

    def build_prompt(self, slices: list[ContextSlice]) -> str:
        """Build the prompt for LLM.

        Args:
            slices: List of context slices.

        Returns:
            Formatted prompt string.
        """
        code_sections = []
        for s in slices:
            code_sections.append(f"文件: {s.file}\n方法: {s.method_name}\n代码:\n```java\n{s.method_code}\n```")

        code_content = "\n\n".join(code_sections)
        return f"{FEW_SHOT_EXAMPLE}\n\n## 待分析代码\n\n{code_content}"

    def call_llm(self, prompt: str) -> str:
        """Call LLM API to get review result.

        Args:
            prompt: The prompt to send to LLM.

        Returns:
            LLM response as string.

        Raises:
            httpx.HTTPStatusError: If API call fails.
        """
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.1,
            "max_tokens": 4096,
        }

        response = self.client.post(self.api_url, json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"]

    def parse_response(self, response: str) -> ReviewResult:
        """Parse LLM response into ReviewResult.

        Args:
            response: Raw LLM response string.

        Returns:
            ReviewResult object.

        Raises:
            ValueError: If response cannot be parsed.
        """
        # Try to extract JSON from response
        json_str = response

        # Remove markdown code block if present
        if "```json" in json_str:
            json_str = json_str.split("```json")[1].split("```")[0]
        elif "```" in json_str:
            json_str = json_str.split("```")[1].split("```")[0]

        # Try to repair common JSON issues
        json_str = self._repair_json(json_str)

        try:
            data = json.loads(json_str)
        except json.JSONDecodeError as e:
            # Fallback: return as INFO issue
            return ReviewResult(
                summary="LLM 输出解析失败",
                issues=[
                    Issue(
                        id="ISS-000",
                        severity=Severity.INFO,
                        category=Category.OTHER,
                        title="LLM 输出解析失败",
                        description=f"无法解析 LLM 输出: {str(e)}",
                        suggestion="请检查 LLM API 配置",
                        location=CodeLocation(file="", start_line=0, end_line=0),
                        confidence=0.0,
                    )
                ],
            )

        # Validate with Pydantic
        try:
            validated = ReviewResultSchema(**data)
        except ValidationError as e:
            return ReviewResult(
                summary="LLM 输出格式错误",
                issues=[
                    Issue(
                        id="ISS-000",
                        severity=Severity.INFO,
                        category=Category.OTHER,
                        title="LLM 输出格式错误",
                        description=f"LLM 输出不符合预期格式: {str(e)}",
                        suggestion="请检查 Prompt 配置",
                        location=CodeLocation(file="", start_line=0, end_line=0),
                        confidence=0.0,
                    )
                ],
            )

        # Convert to ReviewResult
        issues = []
        for issue_data in validated.issues:
            try:
                severity = Severity(issue_data.severity)
            except ValueError:
                severity = Severity.INFO

            try:
                category = Category(issue_data.category)
            except ValueError:
                category = Category.OTHER

            issues.append(Issue(
                id=issue_data.id,
                severity=severity,
                category=category,
                title=issue_data.title,
                description=issue_data.description,
                suggestion=issue_data.suggestion,
                location=CodeLocation(
                    file=issue_data.location.get("file", ""),
                    start_line=issue_data.location.get("start_line", 0),
                    end_line=issue_data.location.get("end_line", 0),
                ),
                confidence=issue_data.confidence,
            ))

        return ReviewResult(summary=validated.summary, issues=issues)

    def _repair_json(self, json_str: str) -> str:
        """Attempt to repair common JSON issues.

        Args:
            json_str: JSON string to repair.

        Returns:
            Repaired JSON string.
        """
        # Remove trailing commas
        import re
        json_str = re.sub(r",\s*([}\]])", r"\1", json_str)

        # Fix unescaped newlines in strings
        json_str = json_str.replace("\n", "\\n")

        return json_str

    def analyze(self, slices: list[ContextSlice]) -> ReviewResult:
        """Analyze code slices and return review result.

        Args:
            slices: List of context slices to analyze.

        Returns:
            ReviewResult object.
        """
        if not slices:
            return ReviewResult(summary="没有需要分析的代码变更", issues=[])

        prompt = self.build_prompt(slices)
        response = self.call_llm(prompt)
        return self.parse_response(response)
