# Test strategy

## Principles

- **Real SQLite, no mocks for storage.** Tests use in-memory or `tmp_path` databases.
- **Synthetic data only.** No real projects, people, credentials or machine paths.
- **Determinism.** Time and UUIDs are injectable, so outputs are golden-tested.
- **No network.** An autouse fixture blocks sockets for every test (AC-M1-06).
- **Report only what ran.** `docs/TEST_REPORT.md` records the command, environment and
  actual result of every reported run. Tests that did not run are listed as "not run".

## Test layers

| Layer | Scope | Tools | From |
|---|---|---|---|
| Schema tests | Constraints, triggers, FTS sync | pytest + sqlite3 | M0 |
| Unit | Validation, scoring, path checks, renderers | pytest | M1 |
| Integration | CLI end-to-end through `main()` with `AI_DEVMEMORY_HOME=tmp_path`; `python -m` and the concurrency workers run as real processes | pytest (+ subprocess) | M1 |
| Golden files | Exports, context packs, manifests | pytest, checked-in expected files | M1/M2 |
| Property-based | Budget never exceeded; export→import round-trip | hand-written generators (Hypothesis only if justified by ADR) | M2 |
| Security | Injection, traversal, oversize, zip slip/bomb, no-network | pytest; socket blocking fixture | M1–M5 |
| MCP contract | Tool schemas and permission refusals | official MCP SDK test client | M3 |
| Cross-platform | Windows/Linux/macOS × 3.11–3.13 | GitHub Actions matrix | M0 (defined) |
| Repository hygiene | Required docs, no secrets/PII/DB files | pytest | M0 |

## Quality gates (each commit on a feature branch)

```
ruff check .
ruff format --check .
mypy
pytest
```

Since M1 the test step is `pytest --cov --cov-fail-under=85`, locally and in CI.
Golden files are regenerated with `UPDATE_GOLDEN=1 pytest tests/test_exchange.py` and
reviewed as a diff.

## Windows notes

Long paths: repositories should live at short paths (e.g. `C:\Users\<you>\OpenSource\`).
Git needs `core.longpaths=true` in deep directories. Tests must not assume POSIX path
separators or case sensitivity.
