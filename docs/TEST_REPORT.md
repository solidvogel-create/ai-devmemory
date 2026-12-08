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

## Run M0-2, 2026-12-08: GitHub Actions CI (first run)

**Run:** [48075118848](https://github.com/solidvogel-create/ai-devmemory/actions/runs/48075118848)
· **Commit:** `31ea5ec72230cd7332e7e33ebe271f0c011946f6` · **Trigger:** push of
`feature/m0-foundation` · **Result: success, 9/9 jobs green on the first attempt (no fixes
needed).** Every job ran `pip install -e ".[dev]"`, `ai-devmemory env`, `ruff check`,
`ruff format --check`, `mypy` and `pytest`.

| Job | Python | SQLite | FTS5 | pytest |
|---|---|---|---|---|
| ubuntu-latest | 3.11.18 | 3.46.1 | available | 79 passed |
| ubuntu-latest | 3.12.16 | 3.46.1 | available | 79 passed |
| ubuntu-latest | 3.13.18 | 3.46.1 | available | 79 passed |
| windows-latest | 3.11.9 | 3.45.1 | available | 79 passed |
| windows-latest | 3.12.10 | 3.49.1 | available | 79 passed |
| windows-latest | 3.13.17 | 3.50.4 | available | 79 passed |
| macos-latest | 3.11.9 | 3.45.1 | available | 79 passed |
| macos-latest | 3.12.10 | 3.49.1 | available | 79 passed |
| macos-latest | 3.13.17 | 3.50.4 | available | 79 passed |

Values are taken from the job logs (`gh run view 48075118848 --log`). The LIKE fallback
path for missing FTS5 could not be exercised, because every runner provides FTS5; it
is covered by tests from M1 on (AC-M1-03).

## Run M0-3, 2026-12-08: local gates repeated after CI

Same environment as M0-1, on commit `31ea5ec`: `ruff check .` passed, `ruff format
--check .` 28 files formatted, `mypy` no issues in 10 files, `pytest -q` 79 passed.

## Run M0-4, 2026-12-08: GitHub Actions CI on the PR head

**Commit:** `2750bf0ac4fc06a83af8d27b9ee2b33dc132691e` (documentation only) · PR
[#1](https://github.com/solidvogel-create/ai-devmemory/pull/1).

| Run | Event | Final result |
|---|---|---|
| [48076853351](https://github.com/solidvogel-create/ai-devmemory/actions/runs/48076853351) | push | 9/9 green (attempt 3) |
| [48076861762](https://github.com/solidvogel-create/ai-devmemory/actions/runs/48076861762) | pull_request | 9/9 green (attempt 2) |

Every job reported `79 passed`, with the same Python and SQLite versions as run M0-2.

**Cancellations (infrastructure, not test failures):**
- Push run: macOS/3.11 was cancelled in attempts 1 and 2.
- Pull-request run: macOS/3.13 was cancelled in attempt 1.

All three had 0 executed steps. GitHub's annotation: "The job was not acquired by Runner of
type hosted even after multiple attempts", plus a notice about capacity constraints on
macOS arm64 runners. Only the cancelled jobs were re-run (`gh run rerun --failed`), and
all passed. After that the PR showed 18/18 successful checks, mergeable, merge state
`CLEAN`.

## Not run in M0

| Check | Reason |
|---|---|
| YAML schema validation of `.github/workflows/ci.yml` | No validator installed; indirectly verified because GitHub accepted and executed the workflow |
| LIKE search fallback (no FTS5) | Not implemented before M1; no runner without FTS5 |
