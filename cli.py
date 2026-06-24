"""CLI interface for diff-explainer."""

import subprocess
import sys

import click

from explainer import explain_diff
from models import DiffExplanation


def render_markdown(result: DiffExplanation) -> str:
    lines = []
    lines.append("# Diff Explanation\n")

    if result.summary:
        lines.append(f"## Summary\n{result.summary}\n")

    if result.category:
        lines.append(f"**Category:** {result.category.value}\n")

    if result.files_changed:
        lines.append("## Files Changed")
        for f in result.files_changed:
            lines.append(f"- `{f.path}` — {f.summary}")
        lines.append("")

    if result.risk_flags:
        lines.append("## Risk Flags")
        for r in result.risk_flags:
            icon = {"high": "🔴", "medium": "🟡", "low": "🟢"}[r.severity.value]
            file_note = f" ({r.file})" if r.file else ""
            lines.append(f"- {icon} **{r.severity.value.upper()}**: {r.description}{file_note}")
        lines.append("")

    if result.review_checklist:
        lines.append("## Review Checklist")
        for q in result.review_checklist:
            lines.append(f"- [ ] {q.question}")
        lines.append("")

    if not result.summary and not result.risk_flags:
        lines.append("_No risks detected. LLM summary unavailable (set OPENAI_API_KEY for full analysis)._\n")
    elif not result.summary:
        lines.append("\n_Set OPENAI_API_KEY for LLM-generated summary and review checklist._\n")

    return "\n".join(lines)


@click.command()
@click.option("--file", "-f", "filepath", type=click.Path(exists=True), help="Read diff from file")
@click.option("--git", "-g", "use_git", is_flag=True, help="Run git diff in current directory")
@click.option("--format", "-o", "fmt", type=click.Choice(["markdown", "json"]), default="markdown")
def main(filepath: str | None, use_git: bool, fmt: str):
    """Explain a git diff with risk flags and review checklist."""
    if filepath:
        with open(filepath) as f:
            diff_text = f.read()
    elif use_git:
        result = subprocess.run(["git", "diff"], capture_output=True, text=True)
        diff_text = result.stdout
    elif not sys.stdin.isatty():
        diff_text = sys.stdin.read()
    else:
        click.echo("Error: provide diff via pipe, --file, or --git", err=True)
        sys.exit(1)

    explanation = explain_diff(diff_text)

    if fmt == "json":
        click.echo(explanation.model_dump_json(indent=2))
    else:
        click.echo(render_markdown(explanation))


if __name__ == "__main__":
    main()
