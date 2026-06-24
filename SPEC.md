# diff-explainer — Specification

## Overview

A reusable AI skill that takes a git diff and produces a human-readable explanation, risk flags, and a review checklist. Operates as a CLI tool, importable Python library, and MCP server.

## Input

- **diff_text** (`str`): A unified diff (output of `git diff`, `git diff --cached`, or contents of a `.diff`/`.patch` file).

## Output Schema

```
DiffExplanation:
  summary: str | null         # 2-3 sentence plain-English explanation (LLM-generated)
  category: Category | null   # bug_fix | feature | refactor | config_change | dependency_update
  risk_flags: [RiskFlag]      # Detected risks
  review_checklist: [ReviewQuestion]  # Auto-generated reviewer questions
  files_changed: [FileChange] # Per-file stats and summaries

RiskFlag:
  severity: low | medium | high
  description: str
  file: str | null

FileChange:
  path: str
  additions: int
  deletions: int
  summary: str | null

ReviewQuestion:
  question: str
  context: str | null
```

## Risk Detection Patterns (Regex-based, offline)

| Pattern | Severity | Description |
|---------|----------|-------------|
| Removed try/except/catch/finally | high | Removed error handling |
| Changed timeout/retry values | medium | Changed retry/timeout configuration |
| Modified auth/permission/rbac/acl keywords | high | Modified auth/permission checks |
| `os.environ[` without `.get()` | medium | Env var access without default |
| Added TODO/FIXME/HACK/XXX | low | Added tech debt marker |
| Hardcoded secret patterns (api_key, password, token = "...") | high | Possible hardcoded secret |
| Single file >200 lines changed | medium | Large change in one file |

## Categorization Logic

The LLM classifies the diff into one of:
- **bug_fix**: Changes that fix incorrect behavior
- **feature**: New functionality added
- **refactor**: Restructuring without behavior change
- **config_change**: Configuration/environment changes
- **dependency_update**: Package/dependency version changes

## Hybrid Analysis Approach

1. **Offline layer (always runs):** Regex-based risk detection + file parsing. No network or API key required.
2. **LLM layer (optional):** If `OPENAI_API_KEY` is set, calls gpt-4o-mini for summary, category, and review checklist.

## Graceful Degradation

When `OPENAI_API_KEY` is not set:
- `summary` → null
- `category` → null
- `review_checklist` → empty
- `risk_flags` → still populated (regex-based)
- `files_changed` → still populated (diff parsing)
