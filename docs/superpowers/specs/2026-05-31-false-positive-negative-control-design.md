# 误报与漏报控制设计文档

**日期:** 2026-05-31
**状态:** 已批准
**范围:** Code Sentinel 误报/漏报控制机制

---

## 1. 问题陈述

Code Sentinel 当前的误报与漏报控制机制较为基础：

**已有机制：**
- 置信度阈值系统（按严重程度过滤）
- LLM prompt 要求返回置信度分数
- CLI 可配置阈值参数

**缺失机制：**
- 无用户反馈收集
- 无二次验证环节
- 无历史数据积累
- 无置信度校准

**目标：** 分三阶段建立完整的误报/漏报控制体系，逐步降低误报率。

---

## 2. 分阶段实施策略

| 阶段 | 方案 | 目标 | 预计时间 |
|------|------|------|----------|
| Phase 1 | Prompt 优化 + 轻量验证 | 快速降低误报率 30-50% | 1-2 周 |
| Phase 2 | 反馈闭环 + 历史学习 | 建立持续改进机制 | 3-4 周 |
| Phase 3 | 多维度验证（可选） | 对高严重度 issue 深度验证 | 按需 |

---

## 3. Phase 1：Prompt 优化 + 轻量验证

### 3.1 Prompt 增强

**目标：** 从源头减少误报，不改变架构。

**修改文件：** `src/llm_analyzer.py` → `build_prompt` 方法

**在 prompt 中加入误报控制指南：**

```
## 误报控制指南

请避免以下常见误报：
1. **已有代码问题** — 只报告本次变更引入的问题，不要报告变更前就存在的问题
2. **风格偏好** — 如果代码能正常工作且不影响可读性，不要报告为 HIGH/MEDIUM
3. **假设性问题** — 不要基于"如果将来..."的假设报告问题，只报告确定存在的风险
4. **上下文缺失** — 如果你不确定某个模式是否是项目惯例，降低置信度到 0.5 以下

对于每个 issue，必须在 description 中说明：
- 为什么这是本次变更引入的问题（而非已有问题）
- 你的判断依据是什么（具体的代码行）
```

### 3.2 二次验证机制

**目标：** 对第一次 LLM 返回的 issue 进行复核，过滤明显误报。

**新增方法：** `LLMAnalyzer.verify_issues()`

```python
def verify_issues(self, issues: list[Issue], slices: list[CodeSlice]) -> list[Issue]:
    """二次验证：用怀疑者视角复核每个 issue"""
    verified = []
    for issue in issues:
        prompt = self._build_verification_prompt(issue, slices)
        response = self.call_llm_api(prompt)
        verdict = self._parse_verification_response(response)
        if verdict.keep:
            verified.append(issue)
    return verified
```

**验证 Prompt 设计：**

```
# 任务：验证代码审查 issue

## 原始 Issue
标题: {issue.title}
描述: {issue.description}
位置: {issue.location.file}:{issue.location.start_line}-{issue.location.end_line}

## 相关代码
{code_context}

## 验证要求
请以怀疑者视角回答：
1. 这个 issue 是否确实是本次变更引入的？（不是已有代码的问题）
2. 这个 issue 的严重程度是否合理？（不应过度严重化）
3. 这个 issue 是否有足够的证据支持？（不是基于假设）

请以 JSON 格式返回：
{
  "keep": true/false,
  "reason": "保留或过滤的原因"
}
```

### 3.3 验证状态追踪

**修改文件：** `src/models.py`

**在 Issue 模型中添加字段：**

```python
@dataclass
class Issue:
    # ... 现有字段 ...
    verification_status: str = "pending"  # pending / confirmed / rejected
    verification_reason: str = ""  # 验证器的判断理由
```

**在 ReviewResult 中添加统计：**

```python
@dataclass
class ReviewResult:
    summary: str
    issues: list[Issue]
    verification_stats: dict = None  # {"total": N, "confirmed": M, "rejected": K}
```

### 3.4 报告增强

**修改文件：** `src/report_generator.py`

在报告中展示验证统计信息：
- "经过二次验证，从 X 个原始 issue 中过滤了 Y 个疑似误报"
- 被过滤的 issue 以折叠形式展示，标注"疑似误报"

---

## 4. Phase 2：反馈闭环 + 历史学习

### 4.1 反馈收集机制

**目标：** 让用户能标记误报/漏报，收集真实反馈数据。

**HTML 报告增强：**
- 每个 issue 卡片添加两个按钮：
  - ✅ "确认有效" — 标记为真阳性
  - ❌ "标记误报" — 标记为假阳性
- 报告底部添加"提交反馈"按钮，将所有标记发送到后端

**反馈数据模型：**

```python
@dataclass
class IssueFeedback:
    issue_id: str
    pr_url: str
    feedback_type: str  # "confirmed" / "false_positive" / "false_negative"
    user_comment: str = ""
    timestamp: str = ""
```

### 4.2 反馈存储与统计

**目标：** 用 SQLite 存储反馈数据，建立统计分析基础。

**数据库表设计：**

```sql
CREATE TABLE issue_feedback (
    id INTEGER PRIMARY KEY,
    issue_id TEXT,
    pr_url TEXT,
    issue_title TEXT,
    issue_category TEXT,
    issue_severity TEXT,
    issue_confidence REAL,
    feedback_type TEXT,
    user_comment TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE review_sessions (
    id INTEGER PRIMARY KEY,
    pr_url TEXT,
    total_issues INTEGER,
    confirmed_issues INTEGER,
    false_positives INTEGER,
    model_used TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

**统计分析：**
- 按 category 统计误报率
- 按 severity 统计误报率
- 按置信度区间统计准确率
- 识别高频误报模式

### 4.3 阈值自适应

**目标：** 根据历史误报率自动调整置信度阈值。

**算法：**

```python
def calculate_adaptive_threshold(category: str, target_fp_rate: float = 0.1) -> float:
    """根据历史误报率计算最优阈值"""
    # 查询该 category 的历史数据
    stats = db.query("""
        SELECT issue_confidence, feedback_type
        FROM issue_feedback
        WHERE issue_category = ?
    """, [category])

    # 找到使误报率 <= target_fp_rate 的最低阈值
    for threshold in np.arange(0.5, 1.0, 0.05):
        fp_rate = calculate_fp_rate_at_threshold(stats, threshold)
        if fp_rate <= target_fp_rate:
            return threshold

    return 0.8  # 默认阈值
```

### 4.4 Prompt 迭代

**目标：** 根据高频误报模式，自动优化 prompt。

**实现方式：**
- 分析高频误报的共同特征（category、code pattern、severity）
- 在 prompt 中加入针对性的"不要报告"指令
- 支持手动添加自定义误报规则

---

## 5. Phase 3：多维度验证体系（可选）

**触发条件：** Phase 1+2 实施后，误报率仍然不可接受时启用。

### 5.1 多 Prompt 验证

**目标：** 用多个独立视角验证高严重度 issue，降低漏报率。

**实现方式：**
- 对 HIGH/MEDIUM severity 的 issue，启动 3 个并行验证器：
  1. **正确性验证器** — 从代码逻辑角度验证
  2. **安全性验证器** — 从安全漏洞角度验证
  3. **影响面验证器** — 从实际影响范围验证

**验证器架构：**

```python
class IssueVerifier:
    """多维度验证器"""

    def __init__(self, llm_analyzer: LLMAnalyzer):
        self.analyzer = llm_analyzer
        self.verifiers = [
            CorrectnessVerifier(),
            SecurityVerifier(),
            ImpactVerifier(),
        ]

    def verify(self, issue: Issue, context: CodeContext) -> VerificationResult:
        """多维度验证"""
        results = []
        for verifier in self.verifiers:
            result = verifier.verify(issue, context)
            results.append(result)

        # 综合判断：至少 2/3 验证器确认才保留
        confirmed = sum(1 for r in results if r.confirmed) >= 2
        return VerificationResult(
            confirmed=confirmed,
            details=results
        )
```

### 5.2 上下文增强

**目标：** 引入更多上下文信息辅助判断。

**新增上下文来源：**
1. **Git Blame** — 查看变更行的作者和历史，判断是否是项目惯例
2. **项目规范** — 读取 `.editorconfig`、`pyproject.toml` 等配置，判断风格偏好
3. **历史 PR** — 查询类似变更的审查结果，参考历史判断

---

## 6. 架构变更概览

### 6.1 新增文件

| 文件 | 用途 |
|------|------|
| `src/verifier.py` | 二次验证逻辑 |
| `src/feedback.py` | 反馈收集与存储 |
| `src/stats.py` | 统计分析与阈值自适应 |
| `tests/test_verifier.py` | 验证器测试 |
| `tests/test_feedback.py` | 反馈系统测试 |

### 6.2 修改文件

| 文件 | 修改内容 |
|------|----------|
| `src/llm_analyzer.py` | 添加 `verify_issues` 方法、优化 `build_prompt` |
| `src/models.py` | 添加 `verification_status`、`IssueFeedback` 等模型 |
| `src/report_generator.py` | 展示验证统计、添加反馈按钮 |
| `src/cli.py` | 添加 `--no-verify` 选项、反馈相关命令 |

### 6.3 数据流变更

**Phase 1 数据流：**
```
代码变更 → ContextSlicer → LLMAnalyzer.analyze()
                                    ↓
                              LLMAnalyzer.verify_issues()  ← 新增
                                    ↓
                              ReviewResult (含验证统计)
                                    ↓
                              ReportGenerator → HTML 报告
```

**Phase 2 数据流（在 Phase 1 基础上）：**
```
HTML 报告 → 用户反馈 → FeedbackCollector → SQLite
                                              ↓
                                        StatsAnalyzer
                                              ↓
                                        阈值自适应 / Prompt 迭代
```

---

## 7. 测试策略

### 7.1 单元测试

- `test_verifier.py` — 验证器逻辑测试
  - 测试验证器正确保留真阳性
  - 测试验证器正确过滤假阳性
  - 测试边界情况（置信度 0.5 附近的 issue）

- `test_feedback.py` — 反馈系统测试
  - 测试反馈存储
  - 测试统计计算
  - 测试阈值自适应算法

### 7.2 集成测试

- 端到端测试：从 PR 分析到验证到报告生成
- 反馈闭环测试：从报告到反馈到阈值调整

### 7.3 准确率评估

- 准备标注数据集（100+ 已知误报/漏报的 case）
- 对比 Phase 1 前后的误报率变化
- 目标：误报率降低 30-50%

---

## 8. 风险与缓解

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| 二次验证增加 LLM 调用成本 | 中 | 只对 HIGH/MEDIUM 验证，LOW/INFO 跳过 |
| 用户不愿提供反馈 | 高 | 简化反馈流程，一键标记 |
| 验证器本身产生误判 | 中 | 采用"宁可漏报不可误报"策略，验证器只过滤高置信度误报 |
| 冷启动问题（无历史数据） | 中 | Phase 1 不依赖历史数据，Phase 2 有默认阈值 |

---

## 9. 成功指标

| 指标 | Phase 1 目标 | Phase 2 目标 |
|------|--------------|--------------|
| 误报率 | 降低 30-50% | 降低 60-70% |
| 漏报率 | 不增加 | 降低 10-20% |
| 用户满意度 | - | 反馈标记使用率 > 30% |
| LLM 调用成本 | 增加 50-100% | 增加 20-30%（缓存优化后） |

---

## 10. 附录

### A. 相关文件

- `src/llm_analyzer.py` — LLM 分析器
- `src/models.py` — 数据模型
- `src/report_generator.py` — 报告生成器
- `src/cli.py` — CLI 入口

### B. 参考资料

- Prompt Engineering 最佳实践
- LLM 输出校准技术
- 代码审查自动化研究
