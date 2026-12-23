"""Command line entry point."""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import __version__, claude, codex
from .analysis import link_families
from .model import Session
from .report import render_all, render_rules, to_dict


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="whereburn",
        description="Explain where the tokens of your AI coding sessions went "
        "(Codex and Claude Code logs, read locally).",
    )
    parser.add_argument(
        "paths",
        nargs="*",
        type=Path,
        help="log files or folders to read (default: the usual log folders)",
    )
    parser.add_argument("--source", choices=["all", "codex", "claude"], default="all")
    parser.add_argument("--date", help="only sessions started that day (YYYY-MM-DD, local time)")
    parser.add_argument(
        "--days",
        type=int,
        default=7,
        help="only sessions from the last N days (default 7, 0 = all)",
    )
    parser.add_argument(
        "--top", type=int, default=1, help="how many sessions to explain in detail (default 1)"
    )
    parser.add_argument("--codex-dir", type=Path, default=None)
    parser.add_argument("--claude-dir", type=Path, default=None)
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    parser.add_argument(
        "--rules",
        action="store_true",
        help="print rules to paste into AGENTS.md or CLAUDE.md, one per cause found",
    )
    parser.add_argument("--version", action="version", version=f"whereburn {__version__}")
    return parser.parse_args(argv)


def long_path(path: Path) -> Path:
    """Let Windows open paths over 260 characters (Claude Code nests subagent logs deep)."""
    if sys.platform != "win32":
        return path
    full = os.path.abspath(path)
    if full.startswith("\\\\?\\"):
        return Path(full)
    if full.startswith("\\\\"):
        return Path("\\\\?\\UNC\\" + full[2:])
    return Path("\\\\?\\" + full)


def load(args: argparse.Namespace) -> list[Session]:
    sessions: list[Session] = []
    if args.paths:
        for path in map(long_path, args.paths):
            for log in codex.find_logs(path) if path.is_dir() else [path]:
                if log.name.startswith("rollout-") and args.source != "claude":
                    sessions.append(codex.read_session(log))
            if args.source != "codex":
                logs = claude.find_logs(path) if path.is_dir() else [path]
                sessions.extend(
                    claude.read_session(log) for log in logs if not log.name.startswith("rollout-")
                )
    else:
        if args.source in ("all", "codex"):
            sessions.extend(codex.read_all(long_path(args.codex_dir or codex.default_dir())))
        if args.source in ("all", "claude"):
            sessions.extend(claude.read_all(long_path(args.claude_dir or claude.default_dir())))
    return [s for s in sessions if s.model_calls]


def local_day(stamp: str) -> str:
    try:
        moment = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return stamp[:10]
    return moment.astimezone().strftime("%Y-%m-%d")


def keep(root: Session, args: argparse.Namespace) -> bool:
    if args.date:
        return local_day(root.started) == args.date
    if args.days and not args.paths:
        try:
            moment = datetime.fromisoformat(root.started.replace("Z", "+00:00"))
        except ValueError:
            return True
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone.utc)
        return moment >= datetime.now(timezone.utc) - timedelta(days=args.days)
    return True


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    roots = [r for r in link_families(load(args)) if keep(r, args)]
    top = roots[: max(1, args.top)]
    if args.rules:
        sys.stdout.write(render_rules(top))
    elif args.json:
        print(json.dumps([to_dict(r) for r in top], indent=2))
    else:
        sys.stdout.write(render_all(roots, max(1, args.top)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
