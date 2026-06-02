# Code Sentinel Commercial MVP Implementation Plan

**Date:** 2026-06-01
**Design doc:** `docs/superpowers/specs/2026-06-01-commercial-mvp-design.md`
**Branch:** `feat/commercial-mvp`
**Estimated new code:** ~540 lines

---

## 1. Overall Strategy

### Core Principles

**Zero intrusion.** The existing `src/` analysis engine receives zero code changes. All new modules are independent and call existing code via Python imports.

**Library-mode invocation.** The FastAPI gateway layer imports existing modules (`GitHubClient`, `ContextSlicer`, `LLMAnalyzer`) without modifying their interfaces. The existing `cli.py` continues to work unchanged.

**Progressive delivery.** Each Phase is independently testable. Phase 1 can be verified via unit tests alone. Phase 3 brings the full end-to-end flow.

### New File Inventory

| File | Responsibility | Est. Lines | Phase |
|------|---------------|------------|-------|
| `src/confidence.py` | Deterministic confidence scoring engine | ~80 | 1 |
| `src/review_config.py` | `.code-sentinel.yaml` config loading | ~60 | 1 |
| `src/github_commenter.py` | GitHub Review API inline comments | ~120 | 2 |
| `src/cost_tracker.py` | LLM cost calculation | ~30 | 2 |
| `app/__init__.py` | FastAPI application package | ~5 | 3 |
| `app/main.py` | FastAPI app entry + route registration | ~30 | 3 |
| `app/webhook.py` | Webhook receiver + signature verification | ~80 | 3 |
| `app/database.py` | SQLite table definitions + CRUD | ~100 | 4 |
| `app/feedback.py` | Feedback API endpoints | ~40 | 4 |
| `tests/test_confidence.py` | Confidence scoring tests | ~120 | 1 |
| `tests/test_review_config.py` | Config loading tests | ~80 | 1 |
| `tests/test_github_commenter.py` | Comment module tests | ~100 | 2 |
| `tests/test_cost_tracker.py` | Cost calculation tests | ~50 | 2 |
| `tests/test_webhook.py` | Webhook handler tests | ~100 | 3 |
| `tests/test_database.py` | Database operation tests | ~80 | 4 |
| `tests/test_feedback.py` | Feedback API tests | ~60 | 4 |

### Dependency Additions

Add to `requirements.txt` and `pyproject.toml`:

```
fastapi>=0.110.0
uvicorn>=0.27.0
pyyaml>=6.0
```

Note: Use Python standard library `sqlite3` for MVP. SQLAlchemy can be added later if needed.

---

## 2. Phase 1: Deterministic Confidence Scoring + Path Rules

**Goal:** Pure-rule confidence scoring engine and `.code-sentinel.yaml` config loading.

### Task 1.1: Confidence Scoring Engine

**File:** `src/confidence.py`

Scoring factors:

| Factor | Score | Detection Logic |
|--------|-------|----------------|
| Base | 40 | All issues start here |
| Specific line location | +25 | `issue.location.start_line > 0` |
| New code in this PR | +25 | Line number falls within `+` lines in the patch |
| Cites specific rule | +20 | Description contains OWASP/CWE/language spec keywords |
| Reproducible scenario | +15 | Description contains input/output/expected patterns |
| Comments deleted code | -30 | Line number falls within `-` lines in the patch |
| Linter catchable | -25 | Category is STYLE and no rule citation |
| Pure style preference | -25 | Category is STYLE and severity is LOW/INFO |
| Hallucinated symbol | -50 | Symbol names in description not found in codebase |

### Task 1.2: Review Config Loading

**File:** `src/review_config.py`

`ReviewConfig` dataclass with:
- `global_exclusions: list[str]`
- `path_rules: list[PathRule]`
- `confidence_threshold: int` (default 80)

---

## 3. Phase 2: GitHub Inline Comments

**Goal:** Post review results as inline comments on PR via GitHub Review API.

### Task 2.1: GitHub Review API Commenter

**File:** `src/github_commenter.py`

Key methods:
- `format_comment_body(issue, score, score_reasons)`
- `build_review_payload(comments, summary)`
- `submit_review(owner, repo, pr_number, result, scores)`

### Task 2.2: Cost Tracker

**File:** `src/cost_tracker.py`

Pricing table for qwen3.6-35b-a3b, MiniMax-Text-01, glm-4-flash.

---

## 4. Phase 3: FastAPI Gateway + Webhook Handling

**Goal:** FastAPI app that receives GitHub Webhooks and orchestrates the full pipeline.

### Task 3.1: FastAPI Application Entry

**Files:** `app/__init__.py`, `app/main.py`

### Task 3.2: Webhook Handler

**File:** `app/webhook.py`

Processing flow:
1. Verify signature
2. Filter event type
3. Return 200 immediately
4. Background: GitHubClient → ContextSlicer → LLMAnalyzer → ConfidenceScorer → GitHubCommenter

---

## 5. Phase 4: Data Layer + Cost Tracking + Feedback API

**Goal:** SQLite database for review history, token consumption, and user feedback.

### Task 4.1: Database Layer

**File:** `app/database.py`

### Task 4.2: Feedback API

**File:** `app/feedback.py`

---

## 6. Dependency Graph

```
Phase 1                    Phase 2                    Phase 3                    Phase 4
+-----------------+       +-----------------+       +-----------------+       +-----------------+
| 1.1 Scorer      |       | 2.1 Commenter   |       | 3.1 FastAPI      |       | 4.1 Database    |
+--------+--------+       +--------+--------+       +--------+--------+       +--------+--------+
         |                         |                         |                         |
+-----------------+       +-----------------+       +-----------------+       +-----------------+
| 1.2 Config      |       | 2.2 CostTracker |       | 3.2 Webhook     |       | 4.2 Feedback    |
+--------+--------+       +--------+--------+       +--------+--------+       +--------+--------+
```

**Critical path:** 1.1 + 1.2 -> 2.1 -> 3.2 -> 4.3

---

## 7. Implementation Checklist

### Before Starting
- [ ] Create branch `feat/commercial-mvp`
- [ ] Add fastapi, uvicorn, pyyaml to `requirements.txt` and `pyproject.toml`
- [ ] Confirm all existing tests pass

### Phase 1 Commits
- [ ] Create `src/confidence.py` + `tests/test_confidence.py`
- [ ] Create `src/review_config.py` + `tests/test_review_config.py`
- [ ] Commit: `feat: add deterministic confidence scoring and review config`

### Phase 2 Commits
- [ ] Create `src/github_commenter.py` + `tests/test_github_commenter.py`
- [ ] Create `src/cost_tracker.py` + `tests/test_cost_tracker.py`
- [ ] Commit: `feat: add GitHub inline commenter and cost tracker`

### Phase 3 Commits
- [ ] Create `app/__init__.py`, `app/main.py`, `app/webhook.py`
- [ ] Create `tests/test_webhook.py`
- [ ] Commit: `feat: add FastAPI gateway with webhook handler`

### Phase 4 Commits
- [ ] Create `app/database.py` + `tests/test_database.py`
- [ ] Create `app/feedback.py` + `tests/test_feedback.py`
- [ ] Commit: `feat: add SQLite data layer with feedback API`
