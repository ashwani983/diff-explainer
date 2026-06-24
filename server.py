"""MCP server for diff-explainer integration."""

import subprocess

from mcp.server.fastmcp import FastMCP

from explainer import explain_diff

mcp = FastMCP("diff-explainer")


@mcp.tool()
def explain_diff_tool(diff_text: str) -> str:
    """Explain a git diff: returns summary, risk flags, and review checklist in markdown."""
    result = explain_diff(diff_text)
    return _format_result(result)


@mcp.tool()
def explain_staged() -> str:
    """Run git diff --cached and explain the staged changes."""
    proc = subprocess.run(["git", "diff", "--cached"], capture_output=True, text=True)
    if not proc.stdout.strip():
        return "No staged changes found. Stage changes with `git add` first."
    result = explain_diff(proc.stdout)
    return _format_result(result)


def _format_result(result) -> str:
    lines = []
    if result.summary:
        lines.append(f"**Summary:** {result.summary}")
    if result.category:
        lines.append(f"**Category:** {result.category.value}")

    if result.files_changed:
        lines.append("\n**Files:**")
        for f in result.files_changed:
            lines.append(f"- `{f.path}` (+{f.additions}/-{f.deletions})")

    if result.risk_flags:
        lines.append("\n**Risks:**")
        for r in result.risk_flags:
            lines.append(f"- [{r.severity.value.upper()}] {r.description}")

    if result.review_checklist:
        lines.append("\n**Review Checklist:**")
        for q in result.review_checklist:
            lines.append(f"- [ ] {q.question}")

    if not result.summary:
        lines.append("\n_Set OPENAI_API_KEY for LLM-generated summary and checklist._")

    return "\n".join(lines)


if __name__ == "__main__":
    mcp.run()
