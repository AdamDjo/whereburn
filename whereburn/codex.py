"""Reader for Codex session logs ($CODEX_HOME/sessions/**/rollout-*.jsonl)."""

from __future__ import annotations

import json
import os
import re
from collections.abc import Iterator
from pathlib import Path

from .model import FULL_SIZE_IMAGE_CHARS, POLLING_TOOLS, Session, ToolOutput

SLEEP_RE = re.compile(r"\b(start-sleep|sleep)\b", re.IGNORECASE)
CALL_TYPES = {"function_call", "custom_tool_call", "local_shell_call"}
OUTPUT_TYPES = {"function_call_output", "custom_tool_call_output", "local_shell_call_output"}


def default_dir() -> Path:
    home = os.environ.get("CODEX_HOME")
    base = Path(home) if home else Path.home() / ".codex"
    return base / "sessions"


def find_logs(root: Path) -> Iterator[Path]:
    if root.is_file():
        yield root
    elif root.is_dir():
        yield from sorted(root.rglob("rollout-*.jsonl"))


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


def _text_size(output) -> int:
    """Characters of text in a tool output (images are counted apart)."""
    if isinstance(output, str):
        return len(output)
    if isinstance(output, list):
        return sum(len(part.get("text", "")) for part in output if isinstance(part, dict))
    if isinstance(output, dict):
        return _text_size(output.get("content") or output.get("output") or "")
    return 0


def _images(node, found: list[dict]) -> None:
    if isinstance(node, dict):
        if node.get("type") == "input_image":
            found.append(node)
            return
        for value in node.values():
            _images(value, found)
    elif isinstance(node, list):
        for value in node:
            _images(value, found)


def _is_polling(name: str, payload: dict) -> bool:
    if name.lower() in POLLING_TOOLS:
        return True
    args = payload.get("arguments") or payload.get("input") or ""
    if isinstance(args, dict):
        args = json.dumps(args)
    return bool(SLEEP_RE.search(str(args)))


def read_session(path: Path) -> Session:
    session = Session(source="codex", session_id=path.stem, path=str(path))
    meta_seen = False
    history_start = 0  # lines before this ordinal are copied from the parent
    last_total = None
    call_names = {}
    # In Codex the token count of a response is logged after the tool call it
    # made. A wait call is paid by the response that comes after that one.
    poll_seen = False
    poll_armed = False

    for line_no, item in enumerate(_lines(path)):
        kind = item.get("type")
        payload = item.get("payload")
        if not isinstance(payload, dict):
            continue
        ordinal = item.get("ordinal", line_no)

        if kind == "session_meta":
            # A subagent log starts with its own meta, then its parent's.
            if not meta_seen:
                meta_seen = True
                session.session_id = payload.get("id") or session.session_id
                session.started = payload.get("timestamp", "")
                session.cwd = payload.get("cwd", "")
                session.parent_id = payload.get("parent_thread_id")
                session.agent_name = payload.get("agent_nickname") or ""
                history_start = payload.get("subagent_history_start_ordinal") or 0
                source = payload.get("source")
                if session.parent_id and not session.agent_name and isinstance(source, dict):
                    sub = source.get("subagent")
                    if isinstance(sub, dict):
                        other = sub.get("other")
                        session.agent_name = (
                            other if isinstance(other, str) else next(iter(sub), "")
                        )
            continue

        if ordinal < history_start:
            continue

        ptype = payload.get("type")
        if kind == "event_msg" and ptype == "token_count":
            info = payload.get("info") or {}
            total = info.get("total_token_usage") or {}
            last = info.get("last_token_usage") or {}
            if not total or total == last_total:
                continue  # repeated event, no new model call
            last_total = total
            context = int(last.get("input_tokens") or 0)
            session.input_tokens = int(total.get("input_tokens") or 0)
            session.cached_tokens = int(total.get("cached_input_tokens") or 0)
            session.output_tokens = int(total.get("output_tokens") or 0)
            session.model_calls += 1
            session.contexts.append(context)
            session.peak_context = max(session.peak_context, context)
            if poll_armed:
                session.polling_context += context
            poll_armed, poll_seen = poll_seen, False
            continue

        if kind != "response_item":
            continue

        if ptype in CALL_TYPES:
            name = str(payload.get("name") or ptype)
            call_names[payload.get("call_id")] = name
            session.actions += 1
            if _is_polling(name, payload):
                session.polling_calls += 1
                poll_seen = True
        elif ptype in OUTPUT_TYPES:
            name = call_names.get(payload.get("call_id"), "tool")
            # The response that asked for this output is logged after it.
            out = ToolOutput(
                tool=name,
                chars=_text_size(payload.get("output")),
                later_calls=-(session.model_calls + 1),
            )
            session.outputs.append(out)

        found: list[dict] = []
        _images(payload, found)
        for image in found:
            data = str(image.get("image_url", ""))
            full = image.get("detail") in ("original", "high") or len(data) > FULL_SIZE_IMAGE_CHARS
            session.add_image(full, len(data), pending_response=True)

    session.finish()
    return session


def read_all(root: Path) -> list[Session]:
    return [read_session(path) for path in find_logs(root)]
