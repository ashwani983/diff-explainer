"""Core diff explanation module. Usable as: from explainer import explain_diff"""

from __future__ import annotations

import json
import os
import re
from typing import List, Tuple

from models import (
    Category,
    DiffExplanation,
    FileChange,
    ReviewQuestion,
    RiskFlag,
    Severity,
)

# --- Risk detection patterns (work offline, no API key needed) ---

RISK_PATTERNS: List[Tuple[re.Pattern, Severity, str]] = [
    (re.compile(r"^-\s*.*(try|except|catch|finally|rescue)\b", re.MULTILINE),
     Severity.high, "Removed error handling code"),
    (re.compile(r"^[+-].*\b(timeout|retry|retries|max_retries|backoff)\s*[=:]", re.MULTILINE),
     Severity.medium, "Changed retry/timeout values"),
    (re.compile(r"^[+-].*\b(auth|permission|authorize|authenticated|rbac|acl)\b", re.MULTILINE | re.IGNORECASE),
     Severity.high, "Modified auth/permission checks"),
    (re.compile(r"^\+.*os\.environ\[", re.MULTILINE),
     Severity.medium, "New env var access without default"),
    (re.compile(r"^\+.*\b(TODO|FIXME|HACK|XXX)\b", re.MULTILINE),
     Severity.low, "Added TODO/FIXME/HACK comment"),
    (re.compile(r"^\+.*(api[_-]?key|password|secret|token)\s*[=:]\s*['\"][^'\"]+['\"]", re.MULTILINE | re.IGNORECASE),
     Severity.high, "Possible hardcoded secret"),
    (re.compile(r"^\+.*os\.environ\.get\(\s*['\"][^'\"]+['\"]\s*\)", re.MULTILINE),
     Severity.low, "Env var without explicit default (verify fallback exists)"),
]


def parse_files(diff_text: str) -> List[FileChange]:
    """Parse diff to extract per-file change stats."""
    files: List[FileChange] = []
    current_file = None
    additions = 0
    deletions = 0

    for line in diff_text.splitlines():
        if line.startswith("diff --git"):
            if current_file:
                files.append(FileChange(path=current_file, additions=additions, deletions=deletions))
            match = re.search(r"b/(.+)$", line)
            current_file = match.group(1) if match else "unknown"
            additions = 0
            deletions = 0
        elif line.startswith("+++ /dev/null"):
            current_file = current_file  # file deleted, keep the a/ path
        elif line.startswith("--- a/") and current_file == "unknown":
            current_file = line[6:]  # fallback for deleted files
        elif line.startswith("+") and not line.startswith("+++"):
            additions += 1
        elif line.startswith("-") and not line.startswith("---"):
            deletions += 1

    if current_file:
        files.append(FileChange(path=current_file, additions=additions, deletions=deletions))
    return files


def detect_risks(diff_text: str, files: List[FileChange]) -> List[RiskFlag]:
    """Detect risks using regex patterns. Works offline."""
    flags: List[RiskFlag] = []

    for pattern, severity, description in RISK_PATTERNS:
        if pattern.search(diff_text):
            flags.append(RiskFlag(severity=severity, description=description))

    # Large file change detection
    for f in files:
        if f.additions + f.deletions > 200:
            flags.append(RiskFlag(
                severity=Severity.medium,
                description=f"Large change ({f.additions + f.deletions} lines)",
                file=f.path,
            ))

    return flags


def _call_llm(diff_text: str, files: List[FileChange], risks: List[RiskFlag]) -> dict | None:
    """Call OpenAI for summary, category, checklist. Returns None if no API key."""
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return None

    try:
        from openai import OpenAI
    except ImportError:
        return None

    client = OpenAI(api_key=api_key, timeout=30.0)

    file_list = "\n".join(f"- {f.path} (+{f.additions}/-{f.deletions})" for f in files)
    risk_list = "\n".join(f"- [{r.severity.value}] {r.description}" for r in risks) or "None detected"

    prompt = f"""Analyze this git diff and return JSON with:
- "summary": 2-3 sentence plain-English explanation of the changes
- "category": one of bug_fix, feature, refactor, config_change, dependency_update
- "review_checklist": list of 3-5 review questions (each a string)

Files changed:
{file_list}

Risk flags detected:
{risk_list}

Diff (truncated to 4000 chars):
{diff_text[:4000]}

Return ONLY valid JSON, no markdown fences."""

    resp = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3,
        max_tokens=800,
    )

    try:
        return json.loads(resp.choices[0].message.content)
    except (json.JSONDecodeError, IndexError, AttributeError):
        return None


def explain_diff(diff_text: str) -> DiffExplanation:
    """Main entry point: analyze a diff and return a structured explanation."""
    if not diff_text.strip():
        return DiffExplanation(summary="Empty diff — no changes detected.")

    files = parse_files(diff_text)
    risks = detect_risks(diff_text, files)

    llm_result = _call_llm(diff_text, files, risks)

    summary = None
    category = None
    checklist: List[ReviewQuestion] = []

    if llm_result:
        summary = llm_result.get("summary")
        cat_str = llm_result.get("category", "")
        try:
            category = Category(cat_str)
        except ValueError:
            category = None
        for q in llm_result.get("review_checklist", []):
            if isinstance(q, str):
                checklist.append(ReviewQuestion(question=q))
            elif isinstance(q, dict):
                checklist.append(ReviewQuestion(**q))

    # Add per-file summaries from LLM if available
    for f in files:
        if not f.summary:
            f.summary = f"+{f.additions}/-{f.deletions} lines"

    return DiffExplanation(
        summary=summary,
        category=category,
        risk_flags=risks,
        review_checklist=checklist,
        files_changed=files,
    )
