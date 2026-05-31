#!/bin/bash
# ============================================================
# 创建单个 PR 脚本
# 将所有功能合并到一个 PR
# ============================================================

set -e

REMOTE="origin"
MASTER="master"
REPO="jieefeng/code-sentinel"
BRANCH="feat/all-features"

echo "============================================"
echo "创建单个 PR"
echo "============================================"

# 创建分支
echo ""
echo "[1/3] 创建分支: $BRANCH"
git checkout -b $BRANCH $MASTER

# Cherry-pick 所有提交
echo ""
echo "[2/3] Cherry-pick 所有提交"
git cherry-pick \
    b50bb4b 5140b95 e7c96ae bd8893d b97d972 \
    e87cd64 846a6ec 9b77ef7 \
    05de67b 8e45717 9807276 cab9cf9 4b2af4f b37dafa f3d7b88 \
    7be3c46 9960c7f 58715ba b7f46c5 e2fdc97 49af2b1 f36e960 \
    0d147d0 590f82f \
    574889a ed04c66 e480947 33bb82c \
    358cb2d 0b7fda2 7d32b67

# 推送
echo ""
echo "[3/3] 推送并创建 PR"
git push -u $REMOTE $BRANCH

gh pr create --repo $REPO --base $MASTER --head $BRANCH \
  --title "feat: add multi-language support, LLM improvements, and traceability" \
  --body "## 功能描述

本次 PR 包含以下功能：

### 1. 多语言支持
- 语言分析器基类 (LanguageAnalyzer)
- 语言注册表 (LanguageRegistry)
- Java/Python/TypeScript 分析器实现
- 模型重构 (Category/Severity)

### 2. LLM 模块改进
- JSON 防御机制
- 重试逻辑
- CLI 选项

### 3. Traceability 字段
- Issue 可追溯性字段
- HTML 报告更新

### 4. 设计文档
- False Positive/Negative 控制设计
- GitHub 风格 Diff 渲染设计

## 测试方式

\`\`\`bash
python -m pytest tests/ -v
\`\`\`

## 变更文件

- src/languages/ - 语言分析器
- src/llm_analyzer.py - LLM 改进
- src/models.py - 模型重构
- src/report_generator.py - 报告更新
- tests/ - 测试用例"

echo ""
echo "============================================"
echo "🎉 PR 创建完成！"
echo "============================================"
echo ""
echo "PR: feat/all-features → master"
echo ""
echo "下一步：在 GitHub 上 review 并合并"
echo "============================================"
