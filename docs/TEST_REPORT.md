# Test report

Only runs that actually happened are listed. Anything not executed is marked **not run**.

## Run M0-1, 2026-12-08 (branch `feature/m0-foundation`)

**Environment:** Windows 11 (10.0.26300), CPython 3.13.17, SQLite 3.50.4 (FTS5 and JSON1
available), virtual environment `.venv`. Tools: pytest 9.2.0, pytest-cov 7.1.0 (coverage
7.18.0), Ruff 0.17.6, mypy 2.4.1.

| Command | Result |
|---|---|
| `python -m pip install -e ".[dev]"` | success |
| `ruff check .` | All checks passed |
| `ruff format --check .` | 27 files already formatted |
| `mypy` (strict, `src` + `tests`) | Success: no issues found in 10 source files |
| `pytest -q` | **79 passed**, 0 failed, 0 skipped |
| `pytest -q --cov` | 79 passed; line+branch coverage of `src/` **94 %** (`__main__.py` runs only in a subprocess and is not counted; `environment.py` lines 55–56 = error branch of the SQLite probe) |
| `pip wheel --no-deps .` → install wheel into a **fresh** venv → `ai-devmemory --version`, `ai-devmemory env` | wheel `ai_devmemory-0.0.1.dev0-py3-none-any.whl` built; installed with **no other packages**; `env` exit code 0, status OK |
| Load `v1_draft.sql` from the installed wheel and apply it to SQLite | success, `schema_version = 1-draft` (schema file is packaged) |

### Tests by file

| File | Tests | Covers |
|---|---|---|
| `tests/test_package.py` | 8 | version consistency, zero runtime deps, CLI `--version`/`env`/help/unknown command, `python -m`, environment report |
| `tests/test_schema_draft.py` | 44 | tables, 9 kinds, status vocabulary, size limits incl. boundaries, slug rules, anchor path traversal (6 cases), hash format, append-only revisions and audit log, JSON validity, links and FKs, tag format, FTS sync on insert/update/delete, FTS after VACUUM incl. FTS integrity check, SQL-injection string stored as data, schema loader rejects path components |
| `tests/test_repository_hygiene.py` | 27 | 17 required documents, secret/e-mail/machine-path scan of all tracked and untracked non-ignored files, the scanner's own detection on synthetic samples (6 patterns) and allowed placeholders, roadmap M0–M6, no DB files |

### Self-verification during the run

The repository hygiene scan **did find a real issue** during M0: a synthetic e-mail
sample written literally into a test file. The sample is now assembled at runtime. This
confirms that the scan has detection power and is not a test that always passes.

## Not run in M0

| Check | Reason |
|---|---|
| GitHub Actions matrix (Linux, macOS, Windows × 3.11/3.12/3.13) | Requires a push; pushing needs explicit approval |
| Python 3.11 and 3.12 | Not installed locally |
| Linux and macOS | No such machine available in this session |
| YAML schema validation of `.github/workflows/ci.yml` | No validator installed (would add a dependency); file reviewed manually |
