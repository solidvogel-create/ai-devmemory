# Contributing

Issues and pull requests are welcome. Describe the problem, the proposed solution and the
tests. Keep changes focused and document behaviour changes in the CHANGELOG.

## Ground rules

- **Synthetic data only.** Never commit credentials, private project data, memory databases
  or personal information. `tests/test_repository_hygiene.py` checks for common leaks.
- **Local-first.** Core features must work offline, without accounts or API keys, and
  without runtime dependencies (ADR-0002). Optional integrations go into extras.
- **Tests are required** for every behaviour change. Never claim a test passed that you
  did not run.
- **Architecture changes** need a new ADR in `docs/DECISIONS.md`.
- **No copied code** from other projects without a license check and an ADR (ADR-0011).
  Never copy from AGPL/GPL/BSL projects.
- Security issues: see [SECURITY.md](SECURITY.md); do not post exploit details publicly.

## Development setup

```
python -m venv .venv
# Windows: .venv\Scripts\activate   ·   Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"
```

Windows: clone into a short path (e.g. `C:\Users\<you>\OpenSource\`) and run
`git config core.longpaths true` if Git reports "Filename too long".

## Quality gates

All must pass before a commit is proposed:

```
ruff check .
ruff format --check .
mypy
pytest --cov --cov-fail-under=85
```

## Git workflow

- Feature branches (`feature/<topic>`), small commits, English commit messages in the
  imperative mood ("Add export command").
- No force-pushes to `main`. Releases are tagged only after review.
