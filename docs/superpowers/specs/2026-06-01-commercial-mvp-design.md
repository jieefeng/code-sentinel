# Code Sentinel 商业化 MVP 设计文档

> 日期: 2026-06-01
> 状态: 设计完成，待实现
> 分支: feat/false-positive-control

## 1. 背景与目标

### 1.1 市场定位

Code Sentinel 是一个 AI 驱动的 PR 代码审查助手，目标是在中国市场的 AI 代码审查赛道中，以**成本优势**作为核心差异化。

**竞品分析要点：**
- CodeRabbit、Claude Code Review、Qodo 等已在国际市场成熟
- 国内市场渗透率低，竞品少
- 国产 LLM（Qwen、MiniMax、GLM）成本远低于 GPT-4/Claude

**核心优势：**
- AST 精准切片只发送变更函数，token 消耗降低 60%+
- 上下文质量 > 模型规模的哲学，用中小型模型实现高质量审查
- 确定性置信度评分（纯规则，不用 LLM 二次判断）

### 1.2 目标用户

- 对成本敏感的中小团队
- 开源项目维护者
- 国内企业（数据安全要求不高，接受 SaaS 模式）

### 1.3 MVP 范围

**核心流程闭环：**
1. GitHub App（Webhook）- PR 自动触发
2. PR 行内评论 - 直接在代码行上标注问题
3. 误报控制 - 确定性置信度评分 + 路径级规则
4. 基础反馈 - 用户标记误报/漏报
5. 成本仪表盘 - 显示每次审查的 token 消耗和成本

**暂不做：**
- Web UI
- 多平台支持（GitLab/Gitee）
- 高级分析（向量搜索、跨仓分析）
- 用户学习系统（第二阶段）

## 2. 架构设计

### 2.1 整体架构

```
┌─────────────────────────────────────────────────────┐
│                    GitHub Cloud                      │
│   PR 事件 ──→ Webhook ──→ POST /api/webhook/github  │
└──────────────────────────────┬──────────────────────┘
                               │
┌──────────────────────────────▼──────────────────────┐
│              FastAPI 网关层 (app/)                    │
│                                                      │
│  ┌─────────────┐  ┌──────────────┐  ┌────────────┐ │
│  │ Webhook      │  │ Feedback     │  │ Stats      │ │
│  │ Handler      │  │ API          │  │ API        │ │
│  └──────┬──────┘  └──────┬───────┘  └────────────┘ │
│         │                │                           │
│  ┌──────▼────────────────▼───────────────────────┐ │
│  │          Task Dispatcher (同步处理)             │ │
│  └──────┬────────────────────────────────────────┘ │
└─────────┼───────────────────────────────────────────┘
          │
┌─────────▼───────────────────────────────────────────┐
│              现有 CLI 分析引擎 (src/)                  │
│                                                      │
│  GitHubClient → LanguageRegistry → ContextBuilder   │
│       → LLMAnalyzer → ReportGenerator               │
│                                                      │
│  (代码零改动，作为库被网关调用)                         │
└─────────────────────────────────────────────────────┘
          │
┌─────────▼───────────────────────────────────────────┐
│              数据层 (SQLite)                          │
│  reviews 表: PR 审查记录 + token 消耗                 │
│  issues 表: 每个 issue 的置信度 + 反馈状态            │
│  feedbacks 表: 用户反馈 (误报/漏报标记)               │
└─────────────────────────────────────────────────────┘
```

### 2.2 设计原则

- **复用优先**：现有分析引擎零改动，作为 Python 库被调用
- **渐进式**：先同步处理，后续可升级为异步队列
- **轻量级**：SQLite 单文件数据库，无需额外基础设施
- **可配置**：用户通过 .code-sentinel.yaml 自定义审查规则

## 3. 误报控制机制

### 3.1 确定性置信度评分

不依赖 LLM 二次判断，用纯规则计算每个 issue 的可信度分数（参考 Claude Prism 开源框架）。

**评分规则：**

| 因子 | 分数 | 说明 |
|------|------|------|
| **基础分** | 40 | 所有 issue 起始分数 |
| **正向因子** | | |
| 定位到具体行 | +25 | 可定位的 issue 更可信 |
| 是本次 PR 新增代码 | +25 | 新增代码是作者的责任 |
| 引用具体规则 | +20 | 有 OWASP/语言规范等支撑 |
| 可复现场景 | +15 | 描述了输入、预期、实际结果 |
| **负向因子** | | |
| 只评论已删除代码 | -30 | 评论已删除代码是噪声 |
| linter 能抓到 | -25 | 不应重复 linter 的工作 |
| 纯风格偏好 | -25 | 无规则支撑的主观意见 |
| 引用不存在的符号 | -50 | 幻觉检测：issue 中提到的函数/类/变量在代码库中不存在（通过 AST 索引或 grep 验证） |

**阈值配置：**
- strict (≥90)：最小噪声，可能漏报
- default (≥80)：平衡模式，推荐
- lenient (≥60)：宁可多报不漏报

### 3.2 路径级审查规则

用户通过 `.code-sentinel.yaml` 配置文件，按目录指定审查重点和忽略项：

```yaml
review:
  global_exclusions:
    - "代码格式化（由 Prettier/Black 处理）"
    - "import 排序（由 isort 处理）"
    - "命名风格（由 linter 处理）"

  path_rules:
    - path: "src/api/"
      focus: "输入校验、权限检查、SQL 注入"
      ignore: "日志格式、import 顺序"

    - path: "src/legacy/"
      rule: "只报安全漏洞和崩溃风险，不报重构建议"

  confidence_threshold: 80
```

### 3.3 Prompt 层约束

在现有 system prompt 中增加审查约束，引导 LLM 从源头减少噪声：

1. 只报告与本次 PR 变更直接相关的问题
2. 不确定是否是 bug 时不要报告
3. 不报告代码风格问题
4. 每个问题必须关联到具体 diff hunk
5. confidence 字段按实际置信度填写

### 3.4 过滤流程

```
LLM 返回 issues 列表
        │
        ▼
┌───────────────────────────┐
│ 路径规则过滤               │
│ 命中 ignore → 丢弃         │
└───────────┬───────────────┘
            │
            ▼
┌───────────────────────────┐
│ 确定性评分                 │
│ score = 40 + 正向 - 负向   │
└───────────┬───────────────┘
            │
            ▼
┌───────────────────────────┐
│ 阈值过滤                   │
│ score < threshold → 丢弃   │
└───────────┬───────────────┘
            │
            ▼
      发布为行内评论
```

## 4. 数据层设计

### 4.1 表结构

```sql
CREATE TABLE reviews (
    id INTEGER PRIMARY KEY,
    pr_url TEXT NOT NULL,
    repo TEXT NOT NULL,
    pr_number INTEGER NOT NULL,
    status TEXT DEFAULT 'pending',
    issues_found INTEGER DEFAULT 0,
    issues_published INTEGER DEFAULT 0,
    token_input INTEGER DEFAULT 0,
    token_output INTEGER DEFAULT 0,
    cost_cents REAL DEFAULT 0,
    duration_ms INTEGER DEFAULT 0,
    llm_model TEXT,
    llm_provider TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE issues (
    id INTEGER PRIMARY KEY,
    review_id INTEGER REFERENCES reviews(id),
    file_path TEXT NOT NULL,
    line_number INTEGER,
    severity TEXT,
    confidence_score INTEGER,
    published BOOLEAN,
    category TEXT,
    description TEXT,
    code_snippet TEXT,
    function_name TEXT,
    diff_hunk TEXT
);

CREATE TABLE feedbacks (
    id INTEGER PRIMARY KEY,
    issue_id INTEGER REFERENCES issues(id),
    feedback_type TEXT,
    user_comment TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### 4.2 成本追踪

国产 LLM 定价（元/百万 token，2026 年参考价）：

| 模型 | 输入 | 输出 |
|------|------|------|
| qwen3.6-35b-a3b | 0.8 | 2.0 |
| MiniMax-Text-01 | 1.0 | 3.0 |
| glm-4-flash | 免费 | 免费 |

成本计算公式：`cost = (input_tokens × input_price + output_tokens × output_price) / 1_000_000`

## 5. GitHub 集成

### 5.1 GitHub App 配置

- Webhook URL: `https://your-domain/api/webhook/github`
- 权限: `pull_requests: read`、`contents: read`
- 事件订阅: `pull_request`（opened、synchronize）

### 5.2 行内评论

通过 GitHub Review API 发布行内评论：

```
POST /repos/{owner}/{repo}/pulls/{pr_number}/reviews
```

评论格式：
- 严重度标识（🔴 HIGH / 🟡 MEDIUM / 🔵 LOW）
- 问题描述
- 代码片段
- 修复建议
- 置信度分数和评分依据

### 5.3 Webhook 处理流程

1. 验证签名（X-Hub-Signature-256）
2. 过滤事件类型（只处理 opened/synchronize）
3. 立即返回 200（GitHub 要求 10 秒内响应）
4. 后台调用分析引擎
5. 过滤 + 评分 + 发布评论
6. 记录审查结果到 SQLite

## 6. API 端点

| 方法 | 路径 | 用途 |
|------|------|------|
| POST | `/api/webhook/github` | 接收 GitHub PR 事件 |
| POST | `/api/feedback` | 接收用户反馈 |
| GET | `/api/reviews/{id}` | 查询审查详情 |
| GET | `/api/stats` | 成本统计数据 |
| GET | `/health` | 健康检查 |

## 7. 新增模块清单

| 文件 | 职责 | 代码量估算 |
|------|------|-----------|
| `app/main.py` | FastAPI 应用入口 | ~30 行 |
| `app/webhook.py` | Webhook 接收 + 签名验证 | ~80 行 |
| `app/feedback.py` | 反馈 API | ~40 行 |
| `app/database.py` | SQLite 表定义 + 操作 | ~100 行 |
| `src/confidence.py` | 确定性置信度评分 | ~80 行 |
| `src/review_config.py` | .code-sentinel.yaml 配置加载 | ~60 行 |
| `src/github_commenter.py` | GitHub Review API 评论 | ~120 行 |
| `src/cost_tracker.py` | 成本计算 | ~30 行 |

**总计：~540 行新增代码**，现有分析引擎零改动。

## 8. 依赖新增

```
fastapi>=0.110.0
uvicorn>=0.27.0
sqlalchemy>=2.0.0
pyyaml>=6.0
```

## 9. 实施顺序

1. **Phase 1**: 确定性置信度评分 + 路径规则配置
2. **Phase 2**: GitHub 行内评论模块
3. **Phase 3**: FastAPI 网关 + Webhook 处理
4. **Phase 4**: 数据层 + 成本追踪 + 反馈 API

## 10. 成功标准

- [ ] PR 提交后自动触发审查（< 30 秒响应）
- [ ] 行内评论正确发布到 GitHub PR
- [ ] 误报率 < 20%（通过置信度评分过滤）
- [ ] 成本数据准确记录（误差 < 5%）
- [ ] 现有 CLI 功能不受影响

## 11. 风险与缓解

| 风险 | 影响 | 缓解措施 |
|------|------|----------|
| GitHub API 限流 | 无法发布评论 | 实现重试机制，记录失败供人工处理 |
| LLM 幻觉导致误报 | 用户体验差 | 确定性评分 + 符号存在性检查 |
| SQLite 并发限制 | 多 PR 同时审查冲突 | 使用 WAL 模式，后续可迁移 PostgreSQL |
| 置信度评分不准 | 过滤过多或过少 | 收集用户反馈，迭代评分规则 |
