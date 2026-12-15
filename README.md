# whereburn

**Your AI coding session burned millions of tokens. whereburn tells you why, and what to change.**

![whereburn explaining a session from the test fixtures](docs/screenshot.svg)

Reads the logs Codex and Claude Code already keep on your computer. Local only, no
dependency, Python 3.10+. [Lire en français](README.fr.md)

## Install

```bash
pipx install git+https://github.com/AdamDjo/whereburn
```

## Use

```bash
whereburn                     # explain your most expensive session of the last 7 days
whereburn --date 2026-01-02   # sessions started that day
whereburn --rules             # rules to paste into AGENTS.md or CLAUDE.md
```

## whereburn and ccusage

ccusage tells you how much. whereburn tells you why, and what to change.
They work well together: ccusage to track the spend, whereburn to find the causes and fix them.

<details>
<summary>What it measures, the causes, and how the numbers are estimated</summary>

### Logs read

- Codex: `$CODEX_HOME/sessions/**/rollout-*.jsonl` (default `~/.codex/sessions`).
- Claude Code: `~/.claude/projects/**/*.jsonl` (or `$CLAUDE_CONFIG_DIR/projects`).
- Each session is grouped with its subagents.

### Measured per session and per subagent

- Tokens sent to the model (and the part served from cache), tokens written back.
- Model calls, context peak, actions (tool calls).
- The biggest tool outputs, and how many later calls re-read each of them.
- Polling calls (`wait`, `sleep`, output checks), images viewed and how many at full size.

### Causes explained

| Cause | What happens | Fix |
| --- | --- | --- |
| Long conversation | Every step re-sends the whole history | One session per step; restart past ~100 k tokens |
| Heavy subagents | Subagents read whole pages and answer at length | Short brief, small task, ~10-line answer |
| Big tool outputs | A huge output stays in the history and is re-read each step | Cut at the source (head, grep, max size), use files |
| Polling | Each "is it done?" is a full model call | Run long jobs in a terminal that notifies you |
| Images | Full-size images stay in the history | Shrink to ~1000 px, use contact sheets |

### How the numbers are estimated

- Token totals and context sizes come straight from the logs.
- Tool output sizes are estimated at 4 characters per token. Re-read cost = size x the
  number of model calls made after it.
- Images count as 1,500 tokens, 3,000 at full size.
- Causes overlap (a big output also makes the conversation long), so they do not add up
  to the total. They show what to fix first.
- Cached input is cheaper, but it is still sent to the model and often counts toward
  usage limits.

### All options

```bash
whereburn --top 3             # explain the 3 most expensive sessions
whereburn --source codex      # only Codex (or: claude)
whereburn --days 30           # look further back (0 = everything)
whereburn path/to/logs        # read given files or folders
whereburn --json              # machine-readable output
```

### Development

```bash
python -m unittest discover -s tests   # tests on small fake logs in tests/fixtures
python docs/make-screenshot.py         # regenerate docs/screenshot.svg from the fixtures
```

Never commit real logs: they contain your prompts, paths and files. Full sample output:
[docs/sample-report.txt](docs/sample-report.txt).

</details>

## Licence

MIT
