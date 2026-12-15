"""Render a real whereburn run on the fake test fixtures as a terminal-style SVG.

Usage: python docs/make-screenshot.py
Writes docs/screenshot.svg. Standard library only. It only reads tests/fixtures,
never real logs.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARGS = ["tests/fixtures/codex"]
OUT = ROOT / "docs" / "screenshot.svg"

FONT = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"
SIZE = 14
CHAR = 8.45  # average width of one monospace character at 14 px
LINE = 20
PAD = 22
BAR = 34

BG = "#0d1117"
TEXT = "#c9d1d9"
DIM = "#8b949e"
BRAND = "#ff9e44"
TITLE = "#f0f6fc"
CAUSE = "#e3b341"
FIX = "#56d364"
PROMPT = "#79c0ff"


def run() -> list[str]:
    env = dict(os.environ, TZ="UTC", PYTHONIOENCODING="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "whereburn", *ARGS],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return result.stdout.rstrip("\n").splitlines()


def style(lines: list[str]) -> list[tuple[str, str, bool]]:
    """(text, colour, bold) for each output line."""
    out = []
    in_fix = False
    for line in lines:
        if line.startswith("whereburn:"):
            out.append((line, BRAND, True))
        elif line.startswith("Session "):
            out.append((line, TITLE, True))
        elif re.match(r"^  \d\. ", line):
            in_fix = False
            out.append((line, CAUSE, True))
        elif line.startswith("     Fix:") or (in_fix and line.startswith("     ")):
            in_fix = True
            out.append((line, FIX, False))
        elif "Main causes" in line or line.startswith("Other sessions"):
            out.append((line, DIM, False))
        else:
            in_fix = False
            out.append((line, TEXT, False))
    return out


def svg(lines: list[str]) -> str:
    rows = [("$ ", PROMPT, True, "whereburn " + " ".join(ARGS)), ("", TEXT, False, "")] + [
        ("", colour, bold, text) for text, colour, bold in style(lines)
    ]
    longest = max(len(prefix) + len(text) for prefix, _, _, text in rows)
    width = int(longest * CHAR + 2 * PAD)
    height = BAR + PAD + len(rows) * LINE + PAD // 2
    parts = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" '
            'aria-label="whereburn report on the test fixtures">'
        ),
        f'<rect width="{width}" height="{height}" rx="10" fill="{BG}" stroke="#30363d"/>',
        '<circle cx="20" cy="17" r="6" fill="#ff5f57"/>',
        '<circle cx="40" cy="17" r="6" fill="#febc2e"/>',
        '<circle cx="60" cy="17" r="6" fill="#28c840"/>',
        f'<g font-family="{FONT}" font-size="{SIZE}" xml:space="preserve" style="white-space:pre">',
    ]
    y = BAR + PAD
    for prefix, colour, bold, text in rows:
        weight = ' font-weight="700"' if bold else ""
        if prefix:
            parts.append(
                f'<text x="{PAD}" y="{y}" fill="{colour}"{weight}>{escape(prefix)}'
                f'<tspan fill="{TITLE}">{escape(text)}</tspan></text>'
            )
        else:
            # Renderers drop leading spaces: indent with x instead.
            body = text.lstrip(" ")
            x = PAD + (len(text) - len(body)) * CHAR
            parts.append(f'<text x="{x:.1f}" y="{y}" fill="{colour}"{weight}>{escape(body)}</text>')
        y += LINE
    parts += ["</g>", "</svg>"]
    return "\n".join(parts) + "\n"


def main() -> None:
    OUT.write_text(svg(run()), encoding="utf-8", newline="\n")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
