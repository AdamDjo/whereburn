"""Plain-text and JSON reports."""

from __future__ import annotations

import textwrap
from datetime import datetime
from pathlib import PurePosixPath, PureWindowsPath

from .analysis import Cause, find_causes, fmt
from .model import Session


def when(stamp: str) -> str:
    try:
        moment = datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone()
    except ValueError:
        return stamp[:16]
    return moment.strftime("%Y-%m-%d %H:%M")


def folder(cwd: str) -> str:
    if not cwd:
        return "?"
    path = PureWindowsPath(cwd) if "\\" in cwd else PurePosixPath(cwd)
    return path.name or cwd


WIDTH = 88


def wrapped(text: str, first: str, indent: str = "     ") -> list[str]:
    return textwrap.wrap(text, WIDTH, initial_indent=first, subsequent_indent=indent)


def pct(part: int, whole: int) -> int:
    return part * 100 // whole if whole else 0


def session_line(s: Session, indent: str = "") -> str:
    label = s.label[0].upper() + s.label[1:]
    return (
        f"{indent}{label}: {fmt(s.input_tokens)} in, {s.model_calls} model calls, "
        f"{s.actions} actions, context peak {fmt(s.peak_context)}"
    )


def render(root: Session) -> str:
    total_in = root.family_input()
    family = root.family()
    lines = [
        f"Session {when(root.started)}  [{root.source}]  folder: {folder(root.cwd)}",
        (
            f"  {fmt(total_in)} tokens sent to the model "
            f"({pct(root.family_cached(), total_in)}% from cache), "
            f"{fmt(root.family_output())} written back."
        ),
        session_line(root, "  "),
    ]
    for child in family[1:]:
        lines.append(session_line(child, "    - "))
    biggest = sorted((o for s in family for o in s.outputs), key=lambda o: o.chars, reverse=True)[
        :3
    ]
    if biggest:
        lines.append(
            "  Biggest tool outputs: " + ", ".join(f"{o.tool} {fmt(o.tokens)}" for o in biggest)
        )
    lines.append("")

    causes: list[Cause] = find_causes(root)
    if not causes:
        lines.append("  Nothing stands out: this session is already lean.")
        return "\n".join(lines)
    lines.append("  Main causes (estimates, they overlap):")
    for number, cause in enumerate(causes, 1):
        lines.append(f"  {number}. {cause.title} (~{fmt(cause.tokens)} tokens)")
        lines.extend(wrapped(cause.detail, "     "))
        lines.extend(wrapped("Fix: " + cause.fix, "     "))
    return "\n".join(lines)


def render_all(roots: list[Session], detailed: int) -> str:
    if not roots:
        return "No session found. Check the log folders with --codex-dir / --claude-dir."
    out = ["whereburn: where your tokens went", ""]
    for root in roots[:detailed]:
        out.append(render(root))
        out.append("")
    rest = roots[detailed : detailed + 5]
    if rest:
        out.append("Other sessions:")
        for root in rest:
            subs = len(root.family()) - 1
            extra = f", {subs} subagent(s)" if subs else ""
            out.append(
                f"  {when(root.started)}  [{root.source}]  {folder(root.cwd)}: "
                f"{fmt(root.family_input())}{extra}"
            )
    return "\n".join(out).rstrip() + "\n"


def render_rules(roots: list[Session]) -> str:
    """A rules block for AGENTS.md / CLAUDE.md, one rule per cause found."""
    rules: list[str] = []
    for root in roots:
        for cause in find_causes(root):
            if cause.rule not in rules:
                rules.append(cause.rule)
    if not rules:
        return "No rule needed: no cause found in these sessions.\n"
    lines = ["## Token budget (from whereburn)", ""]
    for rule in rules:
        lines.extend(textwrap.wrap(rule, WIDTH, initial_indent="- ", subsequent_indent="  "))
    return "\n".join(lines) + "\n"


def to_dict(root: Session) -> dict:
    def one(s: Session) -> dict:
        return {
            "source": s.source,
            "id": s.session_id,
            "label": s.label,
            "started": s.started,
            "input_tokens": s.input_tokens,
            "cached_tokens": s.cached_tokens,
            "output_tokens": s.output_tokens,
            "model_calls": s.model_calls,
            "peak_context": s.peak_context,
            "actions": s.actions,
            "polling_calls": s.polling_calls,
            "images": s.images,
            "full_size_images": s.full_size_images,
            "biggest_outputs": [
                {"tool": o.tool, "tokens": o.tokens, "later_calls": o.later_calls}
                for o in sorted(s.outputs, key=lambda o: o.chars, reverse=True)[:5]
            ],
        }

    return {
        "total_input_tokens": root.family_input(),
        "sessions": [one(s) for s in root.family()],
        "causes": [
            {
                "key": c.key,
                "title": c.title,
                "tokens": c.tokens,
                "detail": c.detail,
                "fix": c.fix,
                "rule": c.rule,
            }
            for c in find_causes(root)
        ],
    }
