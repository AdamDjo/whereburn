# whereburn

**Where did my tokens go?** `whereburn` reads the session logs that Codex and Claude Code
already keep on your computer, and tells you in plain words why a session burned so many
tokens, with one concrete fix for each cause.

[Lire en français](README.fr.md)

- Reads Codex logs (`$CODEX_HOME/sessions/**/rollout-*.jsonl`) and Claude Code
  transcripts (`~/.claude/projects/**/*.jsonl`).
- Groups each session with its subagents.
- Local only: no network, no account, no dependency. Python 3.10+ standard library.

## Install

```bash
pipx install git+https://github.com/AdamDjo/whereburn
# or, from a clone:
python -m whereburn
```

## Use

```bash
whereburn                     # most expensive session of the last 7 days
whereburn --date 2026-01-02   # sessions started that day
whereburn --top 3             # explain the 3 most expensive sessions
whereburn --source codex      # only Codex (or: claude)
whereburn path/to/logs        # read given files or folders
whereburn --json              # machine-readable output
```

## What it measures

Per session and per subagent:

- tokens sent to the model (input, part served from cache) and tokens written back;
- number of model calls, context peak, number of actions (tool calls);
- the biggest tool outputs, and how many later calls re-read each of them;
- polling calls (`wait`, `sleep`, output checks);
- images viewed, and how many at full size.

## The causes it explains

| Cause | What happens | Fix it suggests |
| --- | --- | --- |
| Long conversation | Every step re-sends the whole history | One session per step; restart past ~100 k tokens |
| Heavy subagents | Subagents read whole pages and return long answers | Short brief, small task, ~10-line answer |
| Big tool outputs | A huge output stays in the history and is re-read each step | Cut at the source (head, grep, max size), use files |
| Polling | Each "is it done?" is a full model call | Run long jobs in a terminal that notifies you |
| Images | Full-size images stay in the history | Shrink to ~1000 px, use contact sheets |

## Sample report

From the fake logs in `tests/fixtures` ([full report](docs/sample-report.txt)):

```text
Session 2026-01-02 10:00  [codex]  folder: project
  1.2 M tokens sent to the model (97% from cache), 2 k written back.
  Main session: 1.1 M in, 9 model calls, 8 actions, context peak 152 k
    - Subagent Scout: 140 k in, 2 model calls, 1 actions, context peak 90 k

  Main causes (estimates, they overlap):
  1. Long conversation (~958 k tokens)
     Each step re-sends the whole history. The main session grew to 152 k tokens, ...
     Fix: One session per step. Save notes to a file and start a fresh session ...
  2. Polling (~758 k tokens)
     6 'wait' or 'sleep' calls. Each check is a full model call ...
```

## How the numbers are estimated

- Token totals and context sizes come straight from the logs.
- Tool outputs are not counted in tokens by the logs: their size is estimated at
  4 characters per token. "Re-read" cost = size x number of model calls made after it.
- Images are estimated at 1,500 tokens, 3,000 at full size.
- Causes overlap (a big output also makes the conversation long), so they do not add up
  to the total. They show what to fix first.
- Cached input is cheaper, but it is still sent to the model and often counts toward
  usage limits.

## Tests

```bash
python -m unittest discover -s tests
```

The fixtures are small fake logs written by hand. Never commit real logs: they contain
your prompts, paths and files.

## Licence

MIT
