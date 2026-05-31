# 多语言支持设计文档

**日期：** 2026-05-31

---

## 一句话概括

让 code-sentinel 从"只能分析 Java"变成"能分析 Java、Python、TypeScript/JavaScript"，并且以后加新语言很简单。

---

## 为什么要做

code-sentinel 现在只能看 Java 的 PR。如果一个 PR 改的是 Python 或 TypeScript 文件，它会直接跳过，告诉你"没找到 Java 文件"。这不合理——大部分项目不是纯 Java 的。

---

## 要做什么

### 1. 支持更多语言

当前只支持：Java

目标支持：Java、Python、TypeScript/JavaScript

核心动作：
- tree-sitter 解析器从"Java 专用"变成"按语言切换"
- GitHub 拉文件时不再只看 `.java`，而是根据文件扩展名自动选择对应的解析器
- LLM prompt 不需要按语言分开，告诉它"这是 Python 代码"就够了

### 2. 多语言 PR 统一处理

一个 PR 里同时改了 `.py` 和 `.ts`？没问题：
- Python 文件走 Python 解析器，TypeScript 文件走 TypeScript 解析器
- 所有结果合并，交给 LLM 统一分析
- 最终输出一份报告，不按语言拆分

### 3. 让"加语言"变得简单

以后想支持 Go 或 Rust，只需要：
- 写一个新的解析器类
- 注册一下文件扩展名
- 完事。不用改其他任何代码。

---

## 不做什么

- 不搞插件系统（过度设计）
- 不搞配置文件驱动（不同语言的 AST 差异太大，配置写不出来）
- 不按语言生成单独的报告（一个 PR 一份报告）
- 不搞单独的 prompt 模板（统一 prompt，语言作为上下文传入）

---

## 核心设计

```
文件扩展名 → 选解析器 → 解析出代码片段 → 合并 → LLM 分析 → 一份报告
```

就这么多。解析器内部怎么用 tree-sitter 是实现细节，对外的接口是一样的：输入 diff + 文件内容，输出代码片段。

---

## 改什么

| 改动 | 说明 |
|------|------|
| 解析器拆分 | 把现在的 `JavaContextSlicer` 变成基类，每种语言一个实现 |
| 文件过滤 | GitHubClient 不再只看 `.java`，改用注册表查扩展名 |
| 数据模型 | `Category` 枚举删掉（Java 特有的），改成字符串 |
| 依赖 | 加 `tree-sitter-python`、`tree-sitter-typescript`、`tree-sitter-javascript` |

---

## 成功标准

1. 对包含 Python 或 TypeScript 文件的 PR 能正常分析
2. 多语言 PR 输出一份报告
3. 加新语言只需要一个新解析器 + 一行注册
