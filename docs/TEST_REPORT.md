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

## Run M1-1, 2026-12-08: local gates (branch `feature/m1-core`)

**Environment:** Windows 11 (10.0.26300), CPython 3.13.17, SQLite 3.50.4 (FTS5 available),
virtual environment `.venv`; same tool versions as run M0-1.

| Command | Result |
|---|---|
| `ruff check .` | All checks passed |
| `ruff format --check .` | all files already formatted |
| `mypy` (strict, `src` + `tests`) | Success: no issues found in 30 source files |
| `pytest --cov --cov-fail-under=85` | **580 passed, 1 skipped**, 0 failed; coverage of `src/` **98.41 %** (line + branch); gate reached |
| `pip wheel --no-deps .` → install into a **fresh** venv → `--version`, `env`, `init`, `add`, `search`, `doctor`, `export` | wheel `ai_devmemory-0.1.0.dev0-py3-none-any.whl`; installed with **no other packages**; all commands exit code 0; both schema files are packaged |

The skipped test is `test_project_dir_rejects_symlink_out_of_data_home`: the Windows
account may not create symbolic links. It runs on Linux and macOS in CI (OI-23).

Uncovered lines: `__main__.py` (runs only in a subprocess), the error branch of the
SQLite probe in `environment.py`, the POSIX-only permission calls and the moving of
`-wal`/`-shm` side files in `projects.py`, and two platform branches in `paths.py`.

### Tests by file (581)

| File | Tests | Covers |
|---|---|---|
| `tests/test_schema.py` | 53 | schema v1 constraints and triggers, core schema without FTS, anchor paths with dots (OI-17), event action shape, FTS sync and VACUUM |
| `tests/test_paths.py` | 65 | slug rules incl. Windows device names, data home per platform, traversal, symlink escape, relative paths, move without overwrite |
| `tests/test_validation.py` | 68 | text (Unicode, control characters, surrogates, limits), kind/status pairs, priority, tags, timestamps, ids, credential warning |
| `tests/test_projects.py` | 24 | init, refuse existing, `--force` backup, unreadable database, newer schema refused, FTS on/off, later index creation, failed restart, busy checkpoint, creation race |
| `tests/test_service.py` | 46 | all 9 kinds and default statuses, revision + event per change, optimistic versions, soft delete/restore, prefix ids, filters, rollback of failed writes |
| `tests/test_search.py` | 85 | bm25 ranking, same results on both engines (11 queries), 26 hostile queries × 2 engines, operators as plain words, LIKE wildcards, index follows updates, error translation |
| `tests/test_exchange.py` | 87 | golden files (JSON, Markdown), determinism and read-only export, round trip, BOM, never overwrite, 65 invalid and 9 malformed import files, size cap, Markdown fences and escaping |
| `tests/test_cli.py` | 39 | every command through `main()`, JSON output, exit codes 0–6, body from file/stdin, 10 MB body file, project/actor selection, export file handling |
| `tests/test_doctor.py` | 12 | healthy report, missing index, stale memory, clock in the future, schema mismatch, broken reference, stale search index |
| `tests/test_concurrency.py` | 2 | 4 processes × 20 entries with updates; 4 processes updating one entry (20 updates, none lost) |
| `tests/test_no_network.py` | 16 | sockets blocked; source scan for network, process and code-execution imports and third-party modules |
| `tests/test_hostile_input.py` | 49 | SQL/markup/Unicode edge texts stored verbatim on both engines, malformed text rejected, 10 MB body refused quickly, hostile identifiers |
| `tests/test_package.py` | 8 | version, zero runtime dependencies, `--version`, `env`, `python -m` |
| `tests/test_repository_hygiene.py` | 27 | required documents, secret/e-mail/machine-path scan, no database files |

### Defects found by the tests and the review during M1 (all fixed before the first push)

| Found by | Defect | Fix |
|---|---|---|
| `test_force_preserves_an_unreadable_database` | `repository.connect` left the file handle open when a pragma failed; on Windows the unreadable file could not be moved to a backup | connection closed on failure |
| `test_inconsistent_search_index_is_reported` | `doctor` used the FTS5 integrity check without content comparison; a stale index was reported as consistent | `rank = 1` form, which compares index and data |
| 10 MB test | text was scanned character by character before its length was checked | length check first |
| independent review (subagent), confirmed by running | import: list/object values in id fields, huge integers and lone surrogates ended in `TypeError`, `OverflowError` or `UnicodeEncodeError` | type, range and vocabulary checks; remaining database errors become validation errors |
| independent review | revision snapshots and event entry ids were hardly validated on import | snapshots validated like entries and matched to their revision; ids validated |
| independent review | `init --force` set the old database aside before the new one was built | new database built first, then swapped |
| independent review | a blocked WAL checkpoint was treated as successful; the `-wal` file would have been removed | busy flag read; side files move with the backup |
| independent review | creation race: a second `init`/`import`/`export` could overwrite the first | move into place fails if the target exists |
| independent review | `export --output` used a fixed `<name>.tmp` | unique temporary file, removed on failure |
| independent review | Markdown export wrote titles, categories and authors unescaped | Markdown/HTML characters escaped |
| independent review | `doctor`: a last write dated in the future made every age check pass | reported as a failure beyond 5 minutes of tolerance |

### Environment notes

- The security software of the development machine (Norton AI Agent Protection) blocked
  writing a test file that contained typical attack strings (system file paths, a common
  prompt-injection sentence). The protection was not bypassed: the test data now uses
  neutral synthetic paths and a neutral instruction-shaped sentence
  (`conftest.INSTRUCTION_TEXT`). The tested behaviour is the same.

## Run M1-2, 2026-12-08: GitHub Actions CI (first push of `feature/m1-core`)

**Run:** [48123837640](https://github.com/solidvogel-create/ai-devmemory/actions/runs/48123837640) · **Commit:** `4e378cb` · **Trigger:** push · **Result: success, 9/9 jobs
green on the first attempt, no re-runs.** Every job ran install, `ai-devmemory env`,
`ruff check`, `ruff format --check`, `mypy` and `pytest --cov --cov-fail-under=85`.

| Job | Python | SQLite | pytest | Coverage |
|---|---|---|---|---|
| ubuntu-latest | 3.11.18 | 3.46.1 | 581 passed | 99.03 % |
| ubuntu-latest | 3.12.16 | 3.46.1 | 581 passed | 99.03 % |
| ubuntu-latest | 3.13.18 | 3.46.1 | 581 passed | 99.03 % |
| windows-latest | 3.11.9 | 3.45.1 | 581 passed | 98.55 % |
| windows-latest | 3.12.10 | 3.49.1 | 581 passed | 98.55 % |
| windows-latest | 3.13.17 | 3.50.4 | 581 passed | 98.55 % |
| macos-latest | 3.11.9 | 3.45.1 | 581 passed | 99.03 % |
| macos-latest | 3.12.10 | 3.49.1 | 581 passed | 99.03 % |
| macos-latest | 3.13.17 | 3.50.4 | 581 passed | 99.03 % |

Values are taken from the job logs (`gh run view 48123837640 --log`). No test was skipped
in CI: the symlink test also ran on the Windows runners. The `doctor` index check
(`rank = 1` form) works on all SQLite versions in the matrix (3.45.1 to 3.50.4).
The CI result of later commits on the pull request is shown on the pull request itself.

## Run M1-3, 2026-12-08: additional requirements from the external M0 review

**Probe before any change** (in-memory database with schema v1 as pushed in `4e378cb`):
a second `INSERT INTO project` was accepted; `INSERT OR REPLACE` overwrote an existing
`entry_revision` row and an existing `event_log` row without any error. Both gaps were
real. After the change the same statements fail with `IntegrityError` and the rows are
unchanged (see the tests below).

**Local gates after the change** (same environment as run M1-1):

| Command | Result |
|---|---|
| `ruff check .` / `ruff format --check .` | passed |
| `mypy` | Success: no issues found in 30 source files |
| `pytest --cov --cov-fail-under=85` | **601 passed, 1 skipped**, 0 failed; coverage **98.41 %** |
| `gh api repos/actions/checkout/commits/11d5960a…` and `…/setup-python/commits/a26af69b…` | both `verification.verified = true`, reason `valid` |
| Git history scan with the extended patterns (22 commits before this change) | no credential pattern, no private e-mail address and no machine path in any added line |
| Commit metadata | 7 commits carry a personal author address: the 6 initial commits on `main` and the merge commit of PR #1 (`a91d5bf`); all 15 other commits use the noreply address |

New tests (21): `test_schema.py` 53 → 64, `test_repository_hygiene.py` 27 → 36,
`test_projects.py` 24 → 25; `test_validation.py` checks 10 instead of 4 warning patterns.
Total 602.

**First CI run on this change failed, cause fixed.** Pull-request run 48126745812 on
`2a957d1`: 1 failed, 601 passed in the jobs that ran.
`test_no_new_commit_exposes_a_personal_address` flagged `c66df35`. That is the throwaway
merge commit GitHub builds for a pull-request run (`refs/pull/2/merge`); GitHub writes
the account's primary address into it. It is on no branch. The test now leaves out
exactly that commit (`GITHUB_SHA` when `GITHUB_REF` is `refs/pull/<n>/merge`) and nothing
else; a new test covers the rule. Total 603, locally 602 passed and 1 skipped. The
finding confirms OI-10: a merge through the web interface would write that address into
`main` unless the account keeps its address private.

The push run 48125059350 on `d09fdff` (before this change) ended with 7 jobs passed and
2 macOS jobs cancelled by the runner infrastructure; the pull-request run 48125077772 on
the same commit passed 9/9. That push trigger no longer exists for feature branches.

**CI after the fix:** pull-request run
[48130036779](https://github.com/solidvogel-create/ai-devmemory/actions/runs/48130036779)
on `297852a`: 9/9 jobs passed, **603 passed** in every job, coverage 99.03 % (Ubuntu,
macOS) and 98.55 % (Windows). Attempt 1 passed 8 jobs; `macos-latest / Python 3.12` was
cancelled before it started ("The job was not acquired by Runner of type hosted"), and
only that job was run again in attempt 2. No test was changed between the attempts.

The extended scanner found one real hit while it was being written: a literal noreply
address in the new test itself. It is now assembled at runtime.

## Run M1-4, 2026-12-08: findings of the external M1 code review

Four findings from a static review were checked. The tests were written first and
pushed alone (`9c42dc9`), so CI shows the behaviour of the unchanged code: pull-request
run 48139275404, Ubuntu and macOS jobs **8 failed, 605 passed**; locally on Windows
6 failed, 3 passed, 1 skipped.

| Finding | Reproduced? | Evidence before the fix | Fix | Tests |
|---|---|---|---|---|
| M1-R01 links on `memory.db` | **yes** (all systems; the symlink case on Linux/macOS only, no symlink rights locally) | a symlink, a hard link and a copy of project `alpha` all opened as project `beta` | `paths.db_path` refuses a symlink; `open_project` refuses a database whose stored project name differs from the directory | 3 |
| M1-R02 `init --force` during access | **yes** | Linux/macOS: a write committed between the checkpoint and the move was missing from the backup, which then failed with `disk I/O error`. Windows: no loss, but a raw `PermissionError` | the write-ahead log always moves with its database and is never deleted; a database that cannot be moved is a conflict (exit code 5), nothing changed | 1 new, 2 adjusted |
| M1-R03 fallback without hard links | **yes, Linux/macOS only** (Windows refuses to rename onto an existing file) | a file created by a second process just before the rename was replaced | the name is reserved with an exclusive create, then the placeholder is replaced | 3 |
| M1-R04 related reads | **yes** | export: entry at version 1 next to a revision 2; list: version 1 with the tags of version 2; history longer than the entry that was read | `repository.read_tx`: one read transaction for `get_entry`, `list_entries`, `search`, `history` and the export | 4 |

No finding was unreproducible. Remaining limits are listed in `OPEN_ISSUES.md`.

**Local gates after the fix:** `ruff check .`, `ruff format --check .` and `mypy` (31
source files) passed; `pytest --cov --cov-fail-under=85`: **612 passed, 2 skipped** (both
need symlink rights), coverage 98 %. Total 614 tests, 11 of them new in
`tests/test_review_m1.py`. Two existing tests in `test_projects.py` changed their expected
error: a database in use is now a conflict, and a database without a project row is
refused when it is opened, not at the first read.

**CI after the fix:** pull-request run [48141259713](https://github.com/solidvogel-create/ai-devmemory/actions/runs/48141259713) on `d0d8000`:
9/9 jobs passed, **614 passed** and none skipped in every job, coverage 99.05 % (Ubuntu,
macOS) and 98.98 % (Windows). Attempt 1 passed 8 jobs; `macos-latest / Python 3.13` was
cancelled before it started (no runner available) and only that job was run again.

## Run M1-5, 2026-12-08: `main` after the M1 merge

PR #2 was merged locally with `git merge --no-ff` after the maintainer's approval and
pushed without force: merge commit `1b2825c`, author and committer are the GitHub
noreply address, tree identical to `d0d8000`. Push run [48146684943](https://github.com/solidvogel-create/ai-devmemory/actions/runs/48146684943)
on `main`: 9/9 jobs passed on the first attempt, **614 passed** in every job, coverage
99.05 % (Ubuntu, macOS) and 98.98 % (Windows). The history check
(`test_no_new_commit_exposes_a_personal_address`) passed with the new merge commit.

## Not run in M0

| Check | Reason |
|---|---|
| YAML schema validation of `.github/workflows/ci.yml` | No validator installed; indirectly verified because GitHub accepted and executed the workflow |
| LIKE search fallback (no FTS5) | Not implemented before M1; no runner without FTS5 |
