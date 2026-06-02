# Context Engineering 增强设计

**日期:** 2026-06-01
**状态:** 已确认
**目标:** 提升 code-sentinel 的 review 深度，从函数级别扩展到调用链和 PR 意图级别

## 背景

当前 code-sentinel 的上下文获取仅限于**单文件函数级别**：通过 tree-sitter 解析 AST，找到 diff 变更行所在的函数，提取该函数代码作为 LLM 分析的上下文。

这种机制存在明显局限：
- 无法理解函数间的调用关系（改了 `bar()`，不知道谁调用了它）
- 无法感知跨文件影响（改了模块接口，不知道下游是否受影响）
- 缺乏 PR 意图信息（LLM 不知道这次改动的目的）

参考 CodeRabbit 等行业标杆，上下文工程（Context Engineering）是提升 AI 代码审查质量的关键。

## 设计目标

1. **调用链分析** — 从变更函数出发，追踪调用关系（调用了谁、被谁调用）
2. **跨文件追踪** — 通过 import 依赖追踪跨文件的函数调用
3. **PR 意图分析** — 获取 PR 描述和关联 Issue，理解改动目的
4. **可扩展架构** — 新的上下文来源可以作为 Provider 插件接入

## 架构设计

### 整体架构

```
┌─────────────────────────────────────────────────┐
│                   CLI (cli.py)                   │
│         review command: orchestrator             │
└──────────────────────┬──────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────┐
│              ContextBuilder (新增)                │
│  职责: 编排多个 Provider，组装最终上下文            │
│                                                   │
│  ┌──────────────┐ ┌──────────────────────────┐  │
│  │ Slice        │ │ CallChain                │  │
│  │ Provider     │ │ Provider                 │  │
│  │ (已有)       │ │ (新增，含跨文件追踪)      │  │
│  └──────────────┘ └──────────────────────────┘  │
│  ┌──────────────────┐                            │
│  │ PRIntentProvider │                            │
│  │ (新增)           │                            │
│  └──────────────────┘                            │
└──────────────────────┬──────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────┐
│              LLMAnalyzer (已有)                   │
│  接收组装好的上下文，调用 LLM                      │
└─────────────────────────────────────────────────┘
```

### Provider 接口

```python
# src/context/provider.py

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum

class ContextKind(Enum):
    """上下文类型，用于优先级排序和 prompt 组装。"""
    DIFF_SLICE = "diff_slice"          # 变更函数代码
    CALL_CHAIN = "call_chain"          # 调用链上下文（含跨文件）
    PR_INTENT = "pr_intent"            # PR 描述/Issue

@dataclass
class ContextPiece:
    """一块上下文片段。"""
    kind: ContextKind
    source: str                        # 来源标识，如文件名、PR URL
    content: str                       # 实际内容（代码或文本）
    token_count: int                   # 预估 token 数
    priority: int = 0                  # 优先级，越高越重要
    metadata: dict = field(default_factory=dict)

class ContextProvider(ABC):
    """上下文提供者接口。"""

    @abstractmethod
    def provide(
        self,
        changes: list["FileChange"],
        repo_path: str,
        **kwargs
    ) -> list[ContextPiece]:
        """提供上下文片段。"""
        pass
```

### 文件内容获取

对于远程仓库（GitHub App Webhook 场景），通过 GitHub API 按需获取文件内容，不 clone 整个仓库。

```python
# src/context/resolver.py

from abc import ABC, abstractmethod
from typing import Optional

class FileContentResolver(ABC):
    """统一的文件内容获取接口。"""

    @abstractmethod
    def get_content(self, file_path: str) -> Optional[str]:
        """获取指定文件的内容。"""
        pass
```

两种实现：
- `LocalFSResolver` — 本地文件系统直接读取
- `GitHubAPIResolver` — 通过 GitHub API 获取（`GET /repos/{owner}/{repo}/contents/{path}`）

## Provider 详细设计

### 1. SliceProvider（已有，包装现有 ContextSlicer）

复用现有的 `ContextSlicer` + `LanguageAnalyzer`，提取变更行所在的函数代码。

- **ContextKind:** `DIFF_SLICE`
- **Priority:** 8（高）
- **不变:** 保持现有逻辑

### 2. CallChainProvider（新增）

从变更函数出发，追踪调用关系。

**分析流程：**
1. 对每个变更函数，扫描其 AST 中的 `call_expression` 节点
2. 提取被调用函数名
3. 在同文件 AST 中查找被调用函数定义 → 提取代码
4. 如果调用指向其他文件（通过 import 解析）→ 通过 Resolver 获取目标文件 → 提取函数代码
5. 反向扫描：查找同文件中调用了变更函数的函数 → 提取代码

**范围控制：**
- 默认追踪深度：1 层（直接调用/被调用）
- 每个关联函数最多提取 300 tokens
- 最多追踪 10 个关联函数

**输出：**
```python
ContextPiece(
    kind=ContextKind.CALL_CHAIN,
    source="src/utils.py:bar",
    content="def bar(x):\n    return x * 2",
    token_count=15,
    priority=6,
    metadata={
        "direction": "callee",      # callee（调用了）或 caller（被调用）
        "depth": 1,                  # 追踪深度
        "file": "src/utils.py",
        "function": "bar",
    }
)
```

**语言支持：**
- Python: 解析 `import X` / `from X import Y` + `call` 节点
- TypeScript/JavaScript: 解析 `import { X } from './Y'` + `call_expression` 节点
- Java: 解析 `import com.xxx.Y` + `method_invocation` 节点

**限制：**
- 不追踪动态调用（eval、反射、字符串拼接的函数名）
- 不追踪回调函数参数（如 `list.map(fn)` 中的 `fn`）
- 对无法静态解析的调用，标记为 `confidence: "low"`

### 3. PRIntentProvider（新增）

通过 GitHub API 获取 PR 元信息。

**数据来源：**
```
GitHub API: GET /repos/{owner}/{repo}/pulls/{pr_number}
  → title, body, labels

GitHub API: GET /repos/{owner}/{repo}/issues/{issue_number}
  → issue title, body（如果 PR body 中引用了 issue）
```

**输出：**
```python
ContextPiece(
    kind=ContextKind.PR_INTENT,
    source="PR #42",
    content="## PR: feat: add user authentication\n\n实现 JWT 认证...",
    token_count=150,
    priority=10,  # 最高优先级
)
```

**注入位置：** prompt 最前面，让 LLM 首先理解意图。

## ContextBuilder 组装逻辑

```python
class ContextBuilder:
    def __init__(self, providers: list[ContextProvider], resolver: FileContentResolver):
        self.providers = providers
        self.resolver = resolver
        self.max_context_tokens = 6000

    def build(self, changes: list[FileChange], **kwargs) -> str:
        # 1. 收集所有 Provider 的输出
        pieces: list[ContextPiece] = []
        for provider in self.providers:
            pieces.extend(provider.provide(changes, resolver=self.resolver, **kwargs))

        # 2. 按 priority 排序
        pieces.sort(key=lambda p: p.priority, reverse=True)

        # 3. Token 预算裁剪
        selected = []
        remaining = self.max_context_tokens
        for piece in pieces:
            if piece.token_count <= remaining:
                selected.append(piece)
                remaining -= piece.token_count

        # 4. 按 kind 分组，组装 prompt
        return self._assemble_prompt(selected)
```

## Prompt 结构

```
┌────────────────────────────────────────────┐
│ PR 意图（priority: 10）                     │
│ "PR #42: feat: add user auth               │
│  实现 JWT 认证..."                          │
├────────────────────────────────────────────┤
│ 变更函数代码（priority: 8）                 │
│ "文件 src/auth.py:                         │
│  def login(request):                       │
│      ..."                                  │
├────────────────────────────────────────────┤
│ 调用链上下文（priority: 6）                 │
│ "被 login() 调用:                          │
│  def verify_token(token): ..."             │
│ "调用了 login():                           │
│  def auth_handler(request): ..."           │
└────────────────────────────────────────────┘
```

## 文件结构

```
src/
├── context/
│   ├── __init__.py
│   ├── builder.py              # ContextBuilder 主类
│   ├── provider.py             # ContextProvider 接口 + ContextPiece 数据类
│   ├── resolver.py             # FileContentResolver 接口
│   ├── resolvers/
│   │   ├── __init__.py
│   │   ├── local.py            # LocalFSResolver
│   │   └── github.py           # GitHubAPIResolver
│   └── providers/
│       ├── __init__.py
│       ├── slice_provider.py   # 包装现有 ContextSlicer
│       ├── call_chain.py       # CallChainProvider（含跨文件追踪）
│       └── pr_intent.py        # PRIntentProvider
├── llm_analyzer.py             # 已有，不变
├── context_slicer.py           # 已有，SliceProvider 内部使用
└── cli.py                      # 已有，新增 --depth 参数
```

## CLI 变更

```bash
# 新增参数
code-sentinel review --pr 42 --repo owner/repo \
  --depth full          # full=全部Provider, basic=仅Slice
  --github-token xxx    # GitHub API token（远程模式需要）
```

## 与现有代码的关系

- `ContextSlicer` 不变，被 `SliceProvider` 包装调用
- `LanguageAnalyzer` 不变，提供 AST 解析能力给 `CallChainProvider` 复用
- `LLMAnalyzer` 不变，接收的 prompt 格式由 `ContextBuilder` 负责组装
- `cli.py` 增加 `--depth` 参数，控制启用哪些 Provider

## 实现优先级

1. **Phase 1:** Provider 接口 + ContextBuilder + SliceProvider 包装
2. **Phase 2:** CallChainProvider（同文件调用链）
3. **Phase 3:** CallChainProvider（跨文件追踪）+ FileContentResolver
4. **Phase 4:** PRIntentProvider + GitHubAPIResolver

## 限制与未来扩展

**当前不支持：**
- 向量嵌入索引（语义相似性搜索）
- 跨仓库分析
- 历史 review 学习
- 编码规范检查

**未来可扩展：**
- 通过新增 Provider 插件接入上述能力
- 向量索引可作为 `EmbeddingProvider` 接入
- 跨仓库可通过 `MultiRepoProvider` + linked repos 配置实现
