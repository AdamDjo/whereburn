# whereburn: rules for code agents

- Python 3.10+, standard library only. No network access, ever: the tool reads local logs.
- Code, comments, README and commit messages in English. `README.fr.md` is the translation.
- One reader per tool (`codex.py`, `claude.py`) fills a `Session`; `analysis.py` ranks causes; `report.py` prints.
- Tests: `python -m unittest discover -s tests`. Fixtures in `tests/fixtures` are small fake logs.
- Never commit a real session log, path, prompt or name. `.gitignore` blocks `*.jsonl` outside the fixtures.
- Report text stays short and plain: one sentence per cause, one concrete fix.

<!-- contribution-workflow:start -->
## Contribution workflow (every agent, every change)

- Every change starts with an issue. No issue yet: create it first.
- Branch from `develop`: `feature/<issue>-<name>`, `fix/<issue>-<name>`, `chore/<issue>-<name>`.
  Never commit to `main` or `develop`.
- Commits: Conventional Commits (`feat(scope): ...`, `fix`, `chore`, `docs`, `refactor`, `test`),
  no `Co-Authored-By` line.
- Pull request to `develop`, title `#<issue> · Short summary`, body from the template with
  `Closes #<issue>`. CI must be green.
- CI lives in `.github/workflows/ci.yml`. Do not add another workflow that runs the tests:
  extend `ci.yml` instead.
- Details: [CONTRIBUTING.md](CONTRIBUTING.md).
<!-- contribution-workflow:end -->
