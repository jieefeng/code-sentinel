# Code Sentinel

AI-powered PR Review Assistant for multi-language code analysis.

## 功能特性

- **PR 变更总结**：自动分析 PR 的变更内容，生成简洁的总结
- **风险代码识别**：识别潜在的代码风险，如事务失效、SQL 注入、资源泄漏等
- **Review 建议生成**：基于 AI 分析，提供具体的代码改进建议
- **多语言支持**：支持 Java、Python、TypeScript/JavaScript
- **置信度过滤**：按严重程度分级过滤，减少误报

## 技术亮点

- **AST 智能切片**：使用 tree-sitter 解析语法树，精准定位变更方法边界
- **上下文质量换模型规模**：通过精简的上下文，用中等规模模型达到接近大模型的效果
- **JSON 三层防御**：System Prompt 强约束 + JSON Repair 兜底 + Schema 校验降级
- **置信度阈值过滤**：按严重程度分级过滤，减少误报和漏报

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
# 基本用法
code-sentinel review <github-pr-url>

# 指定模型
code-sentinel review <github-pr-url> --model qwen3.6-35b-a3b

# 配置置信度阈值
code-sentinel review <github-pr-url> --confidence-high 0.9 --confidence-medium 0.7

# 不打开浏览器
code-sentinel review <github-pr-url> --no-open-browser
```

### CLI 选项

| 选项 | 环境变量 | 默认值 | 说明 |
|------|----------|--------|------|
| `--token` | `GITHUB_TOKEN` | - | GitHub personal access token |
| `--api-key` | `LLM_API_KEY` | - | LLM API key |
| `--api-url` | `LLM_API_URL` | - | LLM API endpoint URL |
| `--model` | `LLM_MODEL` | `qwen3.6-35b-a3b` | LLM model name |
| `--output` | - | `report.html` | Output HTML file path |
| `--open-browser/--no-open-browser` | - | `True` | Open report in browser |
| `--confidence-high` | - | `0.8` | Confidence threshold for HIGH severity |
| `--confidence-medium` | - | `0.6` | Confidence threshold for MEDIUM severity |
| `--confidence-low` | - | `0.4` | Confidence threshold for LOW severity |
| `--confidence-info` | - | `0.2` | Confidence threshold for INFO severity |

## 架构设计

```
用户输入 PR URL
    ↓
cli.py 解析参数
    ↓
github_client.py 获取 Diff + 文件内容
    ↓
context_slicer.py AST 智能切片
    ↓
llm_analyzer.py 调用 LLM + JSON 防御 + 置信度过滤
    ↓
report_generator.py 生成 HTML 报告
    ↓
CLI 输出 + 浏览器打开报告
```

## 依赖清单

| 依赖 | 版本 | 用途 |
|------|------|------|
| requests | >=2.31.0 | GitHub API 调用 |
| httpx | >=0.25.0 | LLM API 调用 |
| pydantic | >=2.0.0 | JSON Schema 校验 |
| jinja2 | >=3.1.0 | HTML 模板渲染 |
| click | >=8.1.0 | CLI 参数解析 |
| tree-sitter | >=0.20.0 | AST 解析 |
| tree-sitter-java | >=0.20.0 | Java grammar |
| tree-sitter-python | >=0.21.0 | Python grammar |
| tree-sitter-typescript | >=0.21.0 | TypeScript grammar |
| tree-sitter-javascript | >=0.21.0 | JavaScript grammar |

## 原创功能说明

- **AST 智能切片**：基于 tree-sitter 的上下文提取算法
- **JSON 三层防御**：LLM 输出的工程化处理
- **CLI 工具**：完整的命令行交互体验

## 未来扩展方向

1. **多语言支持**：扩展到 Kotlin、Go 等语言
2. **Web 应用形态**：添加 FastAPI 适配层
3. **GitHub Bot**：接入 Webhook 实现自动 Review
4. **跨文件依赖分析**：接入 Language Server Protocol

## 开发过程

### PR 记录

| PR # | 标题 | 功能描述 |
|------|------|----------|
| 1 | 项目初始化 | 创建项目骨架、目录结构、依赖配置 |
| 2 | GitHub API 集成 | 获取 PR Diff 和文件内容 |
| 3 | tree-sitter 上下文切片 | 用 AST 定位变更方法边界 |
| 4 | LLM 分析模块 | 调用国产 API + JSON 防御 |
| 5 | HTML 报告生成 | 生成静态 HTML 报告 |
| 6 | CLI 入口与流程编排 | 串联所有模块，支持命令行调用 |
| 7 | 集成测试 + 文档 | 端到端测试 + README 完善 |

## License

MIT
