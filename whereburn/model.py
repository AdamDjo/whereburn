"""Data structures shared by the log readers and the report."""

from __future__ import annotations

from dataclasses import dataclass, field

# Rough conversion used for tool outputs, whose token count is not logged.
CHARS_PER_TOKEN = 4

# Tool names that mean "check again later" rather than real work.
POLLING_TOOLS = {"wait", "wait_agent", "bashoutput", "taskoutput", "sleep"}


# Rough cost of one image in the context (it depends on its size in pixels).
IMAGE_TOKENS = 1_500
FULL_SIZE_IMAGE_TOKENS = 3_000
# A base64 image longer than this is treated as full size.
FULL_SIZE_IMAGE_CHARS = 400_000


def estimate_tokens(chars: int) -> int:
    return chars // CHARS_PER_TOKEN


@dataclass
class ToolOutput:
    """One tool result that went back into the model's context."""

    tool: str
    chars: int
    # Model calls made after this output: each one re-read it.
    later_calls: int = 0

    @property
    def tokens(self) -> int:
        return estimate_tokens(self.chars)

    @property
    def reread_tokens(self) -> int:
        """Tokens spent re-reading this output on every later model call."""
        return self.tokens * self.later_calls


@dataclass
class Session:
    """One agent thread: a main session or one subagent."""

    source: str  # "codex" or "claude"
    session_id: str
    path: str
    started: str = ""
    cwd: str = ""
    parent_id: str | None = None
    agent_name: str = ""
    input_tokens: int = 0  # everything sent to the model, cached or not
    cached_tokens: int = 0
    output_tokens: int = 0
    model_calls: int = 0
    peak_context: int = 0
    contexts: list[int] = field(default_factory=list)  # context size of each call
    actions: int = 0
    polling_calls: int = 0
    polling_context: int = 0  # tokens re-read by the polling calls
    images: int = 0
    full_size_images: int = 0
    image_chars: int = 0
    outputs: list[ToolOutput] = field(default_factory=list)
    image_reads: list[ToolOutput] = field(default_factory=list)
    children: list[Session] = field(default_factory=list)

    @property
    def is_subagent(self) -> bool:
        return self.parent_id is not None

    @property
    def label(self) -> str:
        if self.agent_name:
            return f"subagent {self.agent_name}"
        return "subagent" if self.is_subagent else "main session"

    def add_image(self, full_size: bool, chars: int, pending_response: bool = False) -> None:
        self.images += 1
        self.image_chars += chars
        if full_size:
            self.full_size_images += 1
        tokens = FULL_SIZE_IMAGE_TOKENS if full_size else IMAGE_TOKENS
        self.image_reads.append(
            ToolOutput(
                tool="image",
                chars=tokens * CHARS_PER_TOKEN,
                later_calls=-(self.model_calls + pending_response),
            )
        )

    def finish(self) -> None:
        """Turn the call counts stored while reading into calls made afterwards."""
        for out in self.outputs + self.image_reads:
            out.later_calls = max(0, out.later_calls + self.model_calls)

    def family(self) -> list[Session]:
        """This session followed by all its subagents, depth first."""
        out = [self]
        for child in self.children:
            out.extend(child.family())
        return out

    def family_input(self) -> int:
        return sum(s.input_tokens for s in self.family())

    def family_output(self) -> int:
        return sum(s.output_tokens for s in self.family())

    def family_cached(self) -> int:
        return sum(s.cached_tokens for s in self.family())
