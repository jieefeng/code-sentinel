# README 改进设计文档

## 为什么

当前 README 存在以下问题：

1. **依赖清单与实际不一致**：列出了 `tree-sitter-python`、`tree-sitter-typescript`、`tree-sitter-javascript`，但代码中只使用了 `tree-sitter-java`。同时遗漏了 `requirements.txt` 中已有的 `python-dotenv`。
2. **原创功能说明过于简略**：只有 3 个 bullet point，没有解释设计思路、选型理由、与现有方案的区别。
3. **缺少安装方式引导**：没有提到 `pip install -r requirements.txt`。

## 做什么

对 README 做增量改进，不改变整体结构：

### 1. 依赖清单修正

- 删除未使用的依赖：`tree-sitter-python`、`tree-sitter-typescript`、`tree-sitter-javascript`
- 补充遗漏的依赖：`python-dotenv`
- 添加 `pip install -r requirements.txt` 安装引导
- 为每个依赖添加简短说明，解释其在项目中的作用

### 2. 原创功能说明扩充

为每个原创功能补充：
- 设计思路（为什么这样设计）
- 选型理由（为什么不用现成方案）
- 源码链接（指向具体实现文件）

## 怎么做

### 依赖清单改进

```markdown
## 依赖清单

### 安装

```bash
pip install -r requirements.txt
```

### 核心依赖

| 依赖 | 版本 | 用途 |
|------|------|------|
| requests | >=2.31.0 | GitHub API 调用，获取 PR Diff 和文件内容 |
| httpx | >=0.25.0 | LLM API 调用，支持异步和超时配置 |
| pydantic | >=2.0.0 | JSON Schema 校验，确保 LLM 输出格式正确 |
| jinja2 | >=3.1.0 | HTML 模板渲染，生成可视化报告 |
| click | >=8.1.0 | CLI 参数解析，提供命令行交互 |
| tree-sitter | >=0.20.0 | AST 解析核心库 |
| tree-sitter-java | >=0.20.0 | Java 语法支持，用于智能切片 |
| python-dotenv | >=1.0.0 | 环境变量管理，从 .env 文件加载配置 |
```

### 原创功能说明改进

```markdown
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
```

## 怎么算成功

- [ ] README 中的依赖清单与 `requirements.txt` 完全一致
- [ ] 每个依赖都有清晰的用途说明
- [ ] 原创功能说明包含设计思路、选型理由、源码链接
- [ ] 安装方式有明确引导（`pip install -r requirements.txt`）
- [ ] 整体结构保持不变，只是增量改进
