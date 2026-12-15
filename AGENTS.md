# whereburn: rules for code agents

- Python 3.10+, standard library only. No network access, ever: the tool reads local logs.
- Code, comments, README and commit messages in English. `README.fr.md` is the translation.
- One reader per tool (`codex.py`, `claude.py`) fills a `Session`; `analysis.py` ranks causes; `report.py` prints.
- Tests: `python -m unittest discover -s tests`. Fixtures in `tests/fixtures` are small fake logs.
- Never commit a real session log, path, prompt or name. `.gitignore` blocks `*.jsonl` outside the fixtures.
- Report text stays short and plain: one sentence per cause, one concrete fix.
