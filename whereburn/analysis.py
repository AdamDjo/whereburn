"""Turn sessions into families and rank the causes of token use."""

from __future__ import annotations

from dataclasses import dataclass

from .model import Session

LONG_CONTEXT = 100_000  # tokens; above this every step gets expensive
BIG_OUTPUT = 5_000  # tokens; a tool output this big is worth cutting
MIN_POLLS = 5
SUBAGENT_SHARE = 0.20


# One standing rule per cause, ready to paste into AGENTS.md or CLAUDE.md.
RULES = {
    "history": "One session per step. When the context passes ~100k tokens, write the "
    "useful notes to a file and continue in a fresh session.",
    "subagents": "Give each subagent a short brief and ask for an answer of about 10 lines. "
    "Subagents read search snippets or parts of pages, never whole pages.",
    "outputs": "Never print a whole file, page or log. Limit output (head, grep, a max size) "
    "and write long results to a file, then read only the part you need.",
    "polling": "Never poll with wait or sleep loops. Run long jobs in a terminal that "
    "notifies when they end, or wait once with a long timeout.",
    "images": "Shrink images to about 1000 px wide before viewing them, and put several "
    "in one contact sheet. Prefer measurements or text over screenshots.",
}


@dataclass
class Cause:
    key: str
    title: str
    tokens: int  # estimated tokens, causes can overlap
    detail: str
    fix: str

    @property
    def rule(self) -> str:
        return RULES[self.key]


def link_families(sessions: list[Session]) -> list[Session]:
    """Attach subagents to their parent and return the top-level sessions."""
    by_id: dict[str, Session] = {}
    for session in sessions:
        # Keep the richest copy if a session appears twice.
        old = by_id.get(session.session_id)
        if old is None or session.input_tokens > old.input_tokens:
            by_id[session.session_id] = session
    roots = []
    for session in by_id.values():
        parent = by_id.get(session.parent_id) if session.parent_id else None
        if parent is not None and parent is not session:
            parent.children.append(session)
        else:
            roots.append(session)
    for session in by_id.values():
        session.children.sort(key=lambda s: s.started)
    roots.sort(key=lambda s: s.family_input(), reverse=True)
    return roots


def fmt(n: float) -> str:
    """64_100_000 -> '64.1 M', 313_401 -> '313 k'."""
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f} M"
    if n >= 1_000:
        return f"{n / 1_000:.0f} k"
    return str(int(n))


def find_causes(root: Session) -> list[Cause]:
    family = root.family()
    total = max(1, root.family_input())
    causes: list[Cause] = []

    # 1. Long conversation: every call re-sends everything said before.
    worst = max(family, key=lambda s: s.peak_context)
    growth = 0
    for session in family:
        if session.contexts:
            base = session.contexts[0]
            growth += sum(max(0, c - base) for c in session.contexts)
    if worst.peak_context >= LONG_CONTEXT:
        causes.append(
            Cause(
                "history",
                "Long conversation",
                growth,
                f"Each step re-sends the whole history. The {worst.label} grew to "
                f"{fmt(worst.peak_context)} tokens, so its last steps each cost "
                f"{fmt(worst.peak_context)} tokens, even for a one-line reply.",
                "One session per step. Save notes to a file and start a fresh session "
                f"when the context passes ~{fmt(LONG_CONTEXT)} tokens.",
            )
        )

    # 2. Subagents.
    subs = [s for s in family if s is not root]
    sub_total = sum(s.input_tokens for s in subs)
    if subs and sub_total >= SUBAGENT_SHARE * total:
        biggest = max(subs, key=lambda s: s.input_tokens)
        causes.append(
            Cause(
                "subagents",
                "Heavy subagents",
                sub_total,
                f"{len(subs)} subagent(s) used {fmt(sub_total)} tokens "
                f"({sub_total * 100 // total}% of the total). The biggest, {biggest.label}, "
                f"reached {fmt(biggest.peak_context)} tokens of context.",
                "Give each subagent a short brief, a small task and a short answer "
                "(about 10 lines). Ask it to read search snippets or parts of pages, not whole pages.",
            )
        )

    # 3. Big tool outputs that stayed in the history.
    big = [o for s in family for o in s.outputs if o.tokens >= BIG_OUTPUT]
    if big:
        big.sort(key=lambda o: o.reread_tokens, reverse=True)
        top = big[0]
        cost = sum(o.reread_tokens for o in big)
        causes.append(
            Cause(
                "outputs",
                "Big tool outputs",
                cost,
                f"{len(big)} tool output(s) over {fmt(BIG_OUTPUT)} tokens stayed in the history "
                f"and were re-read at each later step. The worst: '{top.tool}', "
                f"{fmt(top.tokens)} tokens re-read {top.later_calls} times.",
                "Cut outputs at the source: limit lines (head, grep, a max output size), "
                "write long results to a file and read only the part you need.",
            )
        )

    # 4. Polling.
    polls = sum(s.polling_calls for s in family)
    if polls >= MIN_POLLS:
        cost = sum(s.polling_context for s in family)
        causes.append(
            Cause(
                "polling",
                "Polling",
                cost,
                f"{polls} 'wait' or 'sleep' calls. Each check is a full model call "
                "that re-reads the whole context just to learn 'not done yet'.",
                "Don't poll. Run long jobs in a terminal that notifies you when they end, "
                "or wait once with a long timeout.",
            )
        )

    # 5. Images.
    images = sum(s.images for s in family)
    if images:
        full = sum(s.full_size_images for s in family)
        cost = sum(o.reread_tokens for s in family for o in s.image_reads)
        size = f", {full} of them at full size" if full else ""
        causes.append(
            Cause(
                "images",
                "Images",
                cost,
                f"{images} image(s) viewed{size}. An image stays in the history like text "
                "and is re-read at each later step (estimate).",
                "Shrink images to about 1000 px wide, or put several in one contact sheet. "
                "Prefer measurements or text over screenshots.",
            )
        )

    causes.sort(key=lambda c: c.tokens, reverse=True)
    return causes[:5]
