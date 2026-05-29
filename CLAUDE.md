# Code Sentinel 项目规范

## Git 提交规范

- 所有 git commit 信息必须使用中文
- 格式：`<类型>: <中文描述>`
- 类型：功能、修复、文档、重构、测试、构建

## 项目结构

- `src/` - 源代码
- `tests/` - 测试代码
- `prompts/` - Prompt 模板

## 技术栈

- Python 3.10+
- tree-sitter (AST 解析)
- httpx (LLM API 调用)
- pydantic (JSON 校验)
- Jinja2 (HTML 模板)
- click (CLI 框架)
