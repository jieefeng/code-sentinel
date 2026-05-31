# Code Sentinel

AI-powered PR Review Assistant for Java code analysis.

## 🎬 Demo 演示

观看实际使用效果：[Code Sentinel 演示视频](https://www.bilibili.com/video/BV1XTVQ6iEwx/)

## 功能特性

- **多语言支持**：支持 Java、Python、TypeScript/JavaScript 代码分析
- **PR 变更总结**：自动分析 PR 的变更内容，生成简洁的总结
- **风险代码识别**：识别潜在的代码风险，如事务失效、SQL 注入、资源泄漏等
- **Review 建议生成**：基于 AI 分析，提供具体的代码改进建议

## 技术亮点

### AST 智能切片

使用 tree-sitter 解析多语言语法树（Java/Python/TypeScript），精准定位变更方法边界。只提取变更方法的上下文，而非整个文件，节省 60%+ 的 token 消耗。

**设计思路**：LLM 的上下文窗口有限，整文件分析会浪费大量 token 在无关代码上。通过 AST 解析，只发送变更方法及其上下文，既节省成本又提高分析精度。

**选型理由**：为什么不选正则表达式？正则无法准确识别方法边界（嵌套括号、字符串字面量、注释中的花括号都会干扰）。tree-sitter 是增量解析器，性能优异，且社区有成熟的 Java/Python/TypeScript grammar。

### 上下文质量换模型规模

通过精简的上下文，用中等规模模型（如 Qwen2.5-Coder-32B）达到接近大模型的效果。

**核心思想**：与其把整个文件扔给 GPT-4，不如把精准的方法上下文给一个中等模型。上下文越精准，模型越容易聚焦，分析质量越高。

### JSON 三层防御

LLM 输出不稳定是工程化难题。我们用三层防御确保输出可靠：

1. **System Prompt 强约束**：在 Prompt 中严格定义 JSON Schema，few-shot 示例引导
2. **JSON Repair 兜底**：移除 Markdown 代码块、修复尾逗号、转义特殊字符
3. **Pydantic Schema 校验**：类型校验 + 字段校验，不合法则降级为 INFO 级别输出

**为什么不直接用 Function Calling？**：国产模型对 Function Calling 支持参差不齐，JSON 输出是更通用的方案。

## 快速开始

### 安装

```bash
pip install -e .
```

### 配置

设置环境变量：

```bash
export LLM_API_KEY="your-api-key"
export LLM_API_URL="https://api.example.com/v1/chat/completions"
```

### 使用

```bash
code-sentinel review <github-pr-url>
```

## 架构设计

```
用户输入 PR URL
    ↓
cli.py 解析参数
    ↓
github_client.py 获取 Diff + 文件内容
    ↓
languages/registry.py 识别文件语言
    ↓
languages/{java,python,typescript}.py AST 智能切片
    ↓
llm_analyzer.py 调用 LLM + JSON 防御
    ↓
report_generator.py 生成 HTML 报告
    ↓
CLI 输出 + 浏览器打开报告
```

## 依赖清单

| 依赖 | 版本 | 用途 |
|------|------|------|
| requests | >=2.31.0 | GitHub API 调用 |
| httpx | >=0.25.0 | 异步 LLM API 调用 |
| pydantic | >=2.0.0 | JSON Schema 校验 |
| jinja2 | >=3.1.0 | HTML 模板渲染 |
| click | >=8.1.0 | CLI 参数解析 |
| tree-sitter | >=0.20.0 | AST 解析 |
| tree-sitter-java | >=0.20.0 | Java grammar |
| tree-sitter-python | >=0.20.0 | Python grammar |
| tree-sitter-typescript | >=0.20.0 | TypeScript grammar |
| tree-sitter-javascript | >=0.20.0 | JavaScript grammar |
| python-dotenv | >=1.0.0 | 环境变量管理 |

## 原创功能说明

### 1. AST 智能切片算法

**源码**：`src/languages/{java,python,typescript}.py`

基于 tree-sitter 的上下文提取算法，核心逻辑：
1. 解析 diff patch 提取变更行号
2. 遍历 AST 定位包含变更行的方法节点
3. 按 token 预算（4000 tokens/文件）截取上下文
4. 超出预算则跳过低优先级方法

**为什么不用现有方案**：GitHub API 返回的 patch 只有变更行的上下文（默认 3 行），缺少完整方法体。现有工具如 CodeReviewBot 直接发送整个文件，token 浪费严重。

### 2. JSON 三层防御机制

**源码**：`src/llm_analyzer.py`

针对 LLM 输出不稳定的工程化处理：
- **第一层**：System Prompt 定义严格 JSON Schema + few-shot 示例
- **第二层**：正则修复常见格式问题（尾逗号、Markdown 包裹、转义字符）
- **第三层**：Pydantic 模型校验，类型不匹配则降级输出

**为什么不用 Function Calling**：测试发现国产模型（Qwen、GLM 等）对 Function Calling 支持不稳定，JSON 输出是更通用的方案。

### 3. 多语言注册表架构

**源码**：`src/languages/registry.py`

通过策略模式支持多语言扩展：
- `LanguageAnalyzer` 基类定义统一接口
- 各语言实现自有的 AST 解析逻辑
- `LanguageRegistry` 根据文件扩展名自动选择分析器
- 新增语言只需实现一个类并注册

## 未来扩展方向

1. **更多语言支持**：扩展到 Kotlin、Go、Rust 等语言
2. **Web 应用形态**：添加 FastAPI 适配层，提供 Web UI
3. **GitHub Bot**：接入 Webhook 实现自动 Review
4. **跨文件依赖分析**：接入 Language Server Protocol，分析变更的影响范围

## 开发过程

项目采用**渐进式迭代**开发策略，分为三个阶段：

### 第一阶段：核心流程打通（PR #1-#7）

从零搭建完整的 PR 审查流水线，每个 PR 聚焦单一模块，确保每步可独立验证。

| PR # | 标题 | 功能描述 | 代码规模 |
|------|------|----------|----------|
| 1 | GitHub API 集成 | 封装 GitHub REST API，支持获取 PR 元信息、文件变更列表、Diff 内容 | +171 行 |
| 2 | tree-sitter 上下文切片 | 基于 AST 解析定位变更方法边界，避免整文件发送给 LLM | +223 行 |
| 3 | LLM 分析模块 | 实现 LLM API 调用，首次引入 JSON 三层防御机制 | +396 行 |
| 4 | HTML 报告生成 | Jinja2 模板渲染，支持风险等级高亮、问题定位 | +189 行 |
| 5 | CLI 入口与流程编排 | Click 框架封装，串联 GitHub→切片→LLM→报告完整流水线 | +122 行 |
| 6 | 集成测试 | Mock 外部依赖，验证端到端流程正确性 | +87 行 |
| 7 | 项目文档 | README、依赖清单、使用说明 | +130 行 |

### 第二阶段：多语言扩展与工程化（PR #9-#13）

将单一 Java 分析器扩展为多语言架构，同时完善工程规范。

| PR # | 标题 | 功能描述 | 代码规模 |
|------|------|----------|----------|
| 9 | 项目初始化与基础配置 | 建立 PR 规范、提交模板、依赖管理 | +115 行 |
| 10 | 多语言 AST 分析支持 | 抽象语言分析器基类，实现 Java/Python/TypeScript 三种语言分析器，引入语言注册表 | +2153 行 |
| 11 | LLM API 调用与 JSON 防御 | 重构 JSON 解析逻辑，强化三层防御：System Prompt 强约束 → JSON Repair 兜底 → Pydantic Schema 校验 | +181 行 |
| 12 | CLI 选项与报告生成器更新 | 新增置信度阈值过滤，报告模板适配多语言 | +504 行 |
| 13 | README 文档改进 | 修正依赖清单、扩充原创功能说明 | +5130 行 |

### 第三阶段：分析精度提升（PR #50-#51）

优化 LLM 输入质量，提升问题发现能力。

| PR # | 标题 | 功能描述 | 代码规模 |
|------|------|----------|----------|
| 50 | Diff 上下文增强 | 在 LLM Prompt 中注入原始 Diff 信息，解决"知道改了什么但不知道原来是什么"的问题 | +595 行 |
| 51 | 多语言支持与 LLM 改进 | 新增 Traceability 字段（问题可追溯性），完善多语言 Prompt 策略 | +2188 行 |

## License

MIT
