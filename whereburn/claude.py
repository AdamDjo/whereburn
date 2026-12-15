"""Reader for Claude Code transcripts (~/.claude/projects/**/*.jsonl)."""

from __future__ import annotations

import json
import os
import re
from collections.abc import Iterator
from pathlib import Path

from .model import FULL_SIZE_IMAGE_CHARS, POLLING_TOOLS, Session, ToolOutput

SLEEP_RE = re.compile(r"\b(start-sleep|sleep)\b", re.IGNORECASE)


def default_dir() -> Path:
    home = os.environ.get("CLAUDE_CONFIG_DIR")
    base = Path(home) if home else Path.home() / ".claude"
    return base / "projects"


def find_logs(root: Path) -> Iterator[Path]:
    if root.is_file():
        yield root
    elif root.is_dir():
        yield from sorted(root.rglob("*.jsonl"))


def _lines(path: Path) -> Iterator[dict]:
    with open(path, encoding="utf-8", errors="replace") as handle:
        for raw in handle:
            raw = raw.strip()
            if not raw:
                continue
            try:
                item = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if isinstance(item, dict):
                yield item


def _result_size(content) -> int:
    if isinstance(content, str):
        return len(content)
    if isinstance(content, list):
        return sum(
            len(part.get("text", ""))
            for part in content
            if isinstance(part, dict) and part.get("type") == "text"
        )
    return 0


def _images(content) -> list[dict]:
    found = []
    if isinstance(content, list):
        for part in content:
            if not isinstance(part, dict):
                continue
            if part.get("type") == "image":
                found.append(part)
            elif part.get("type") == "tool_result":
                found.extend(_images(part.get("content")))
    return found


def _is_polling(name: str, args: dict) -> bool:
    if name.lower() in POLLING_TOOLS:
        return True
    command = args.get("command") if isinstance(args, dict) else None
    return bool(command and SLEEP_RE.search(str(command)))


def read_session(path: Path) -> Session:
    session = Session(source="claude", session_id=path.stem, path=str(path))
    if path.parent.name == "subagents":
        # <project>/<parent id>/subagents/agent-<id>.jsonl
        session.parent_id = path.parent.parent.name
        meta = path.with_suffix(".meta.json")
        session.agent_name = "agent"
        if meta.exists():
            try:
                session.agent_name = (
                    json.loads(meta.read_text(encoding="utf-8")).get("agentType") or "agent"
                )
            except (OSError, ValueError):
                pass

    seen_messages = set()
    tool_names = {}
    polls_waiting = False

    for item in _lines(path):
        kind = item.get("type")
        if not session.started and item.get("timestamp"):
            session.started = item["timestamp"]
        if not session.cwd and item.get("cwd"):
            session.cwd = item["cwd"]
        if session.parent_id is None and item.get("sessionId"):
            session.session_id = item["sessionId"]
        message = item.get("message")
        if not isinstance(message, dict):
            continue
        content = message.get("content")

        if kind == "assistant":
            message_id = message.get("id") or item.get("requestId")
            usage = message.get("usage") or {}
            # One reply is split over several lines that repeat the same usage.
            if usage and message_id not in seen_messages:
                seen_messages.add(message_id)
                cached = int(usage.get("cache_read_input_tokens") or 0)
                context = (
                    int(usage.get("input_tokens") or 0)
                    + cached
                    + int(usage.get("cache_creation_input_tokens") or 0)
                )
                session.input_tokens += context
                session.cached_tokens += cached
                session.output_tokens += int(usage.get("output_tokens") or 0)
                session.model_calls += 1
                session.contexts.append(context)
                session.peak_context = max(session.peak_context, context)
                if polls_waiting:
                    session.polling_context += context
                    polls_waiting = False
            if isinstance(content, list):
                for part in content:
                    if isinstance(part, dict) and part.get("type") == "tool_use":
                        name = str(part.get("name") or "tool")
                        tool_names[part.get("id")] = name
                        session.actions += 1
                        if _is_polling(name, part.get("input") or {}):
                            session.polling_calls += 1
                            polls_waiting = True

        elif kind == "user" and isinstance(content, list):
            for part in content:
                if isinstance(part, dict) and part.get("type") == "tool_result":
                    session.outputs.append(
                        ToolOutput(
                            tool=tool_names.get(part.get("tool_use_id"), "tool"),
                            chars=_result_size(part.get("content")),
                            later_calls=-session.model_calls,
                        )
                    )
            for image in _images(content):
                source = image.get("source") or {}
                data = str(source.get("data", ""))
                session.add_image(len(data) > FULL_SIZE_IMAGE_CHARS, len(data))

    session.finish()
    return session


def read_all(root: Path) -> list[Session]:
    sessions = [read_session(path) for path in find_logs(root)]
    return [s for s in sessions if s.model_calls]
