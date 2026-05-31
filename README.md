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
pip install -r requirements.txt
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
| requests | >=2.31.0 | GitHub API 调用，获取 PR Diff 和文件内容 |
| httpx | >=0.25.0 | LLM API 调用，支持超时配置 |
| pydantic | >=2.0.0 | JSON Schema 校验，确保 LLM 输出格式正确 |
| jinja2 | >=3.1.0 | HTML 模板渲染，生成可视化报告 |
| click | >=8.1.0 | CLI 参数解析，提供命令行交互 |
| tree-sitter | >=0.20.0 | AST 解析核心库 |
| tree-sitter-java | >=0.20.0 | Java 语法支持，用于智能切片 |
| python-dotenv | >=1.0.0 | 环境变量管理，从 .env 文件加载配置 |

## 原创功能说明

### AST 智能切片

**设计思路**：基于 tree-sitter 解析语法树，精准定位变更方法边界。相比简单的行号范围提取，AST 切片能：
- 正确识别方法边界（包括嵌套方法）
- 提取完整的上下文（方法签名、注解、注释）
- 控制 token 预算，避免超出 LLM 上下文窗口

**为什么不用现有方案**：
- SonarQube/CodeQL：重量级，需要完整的构建环境，不适合 PR 级别的快速分析
- 简单的行号提取：无法理解代码结构，容易截断方法或包含无关代码

**源码**：[`src/context_slicer.py`](src/context_slicer.py)

### JSON 三层防御

**设计思路**：LLM 输出的 JSON 经常存在格式问题（多余逗号、未转义字符、Markdown 包裹）。三层防御确保稳定解析：
1. **System Prompt 强约束**：在 Prompt 中明确要求纯 JSON 输出
2. **JSON Repair 兜底**：自动修复常见格式问题（尾逗号、未转义换行）
3. **Schema 校验降级**：使用 Pydantic 验证结构，失败时返回友好的降级结果

**为什么不用现有方案**：
- 直接 `json.loads()`：LLM 输出不稳定，经常解析失败
- 正则提取：过于脆弱，无法处理嵌套结构

**源码**：[`src/llm_analyzer.py`](src/llm_analyzer.py)

### CLI 工具

**设计思路**：基于 Click 框架提供完整的命令行交互，支持：
- 参数验证和帮助信息
- 环境变量和命令行参数双重配置
- 进度反馈和错误处理

**源码**：[`src/cli.py`](src/cli.py)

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
