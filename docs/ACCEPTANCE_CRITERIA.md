# Acceptance criteria

Every milestone is complete only when **all** its criteria are verified. "Verified" means
an automated test, a command with checkable output, or a reviewable document named in the
"Evidence" column. Criteria for later milestones may be refined when that milestone starts.
Changes are recorded in the CHANGELOG.

## M0 – Analysis and foundation

| ID | Criterion | Evidence |
|---|---|---|
| AC-M0-01 | All mandatory documents exist and are non-empty | `tests/test_repository_hygiene.py::test_required_document_present` |
| AC-M0-02 | Competitive analysis covers ≥ 12 tools with license, storage, write dependencies, sources and verification level | `docs/COMPETITIVE_ANALYSIS.md` |
| AC-M0-03 | At least 5 USP hypotheses, each mapped to a later acceptance criterion | `docs/COMPETITIVE_ANALYSIS.md` §4 |
| AC-M0-04 | Architecture decisions recorded as ADRs (Nygard) | `docs/DECISIONS.md` (14 ADRs at the end of M0) |
| AC-M0-05 | Package installs in a fresh venv; core has zero runtime dependencies | `pip install -e .[dev]`; `test_core_has_no_runtime_dependencies` |
| AC-M0-06 | `ai-devmemory --version` and `ai-devmemory env` work | `tests/test_package.py` |
| AC-M0-07 | Draft data model is executable in SQLite and its documented invariants are enforced | `tests/test_schema.py` (named `test_schema_draft.py` in M0) |
| AC-M0-08 | No secrets, private e-mails, machine paths or DB files tracked | `test_no_secrets_private_emails_or_machine_paths`, `test_no_database_files_tracked` |
| AC-M0-09 | Roadmap lists M0–M6 | `test_roadmap_lists_all_milestones` |
| AC-M0-10 | `ruff check`, `ruff format --check`, `mypy --strict` and `pytest` pass locally | `docs/TEST_REPORT.md` |
| AC-M0-11 | CI workflow defined for Windows/Linux/macOS × Python 3.11–3.13 and green | `.github/workflows/ci.yml`; first run [48075118848](https://github.com/solidvogel-create/ai-devmemory/actions/runs/48075118848) 9/9 green; CI on `2750bf0`: push run [48076853351](https://github.com/solidvogel-create/ai-devmemory/actions/runs/48076853351) and pull_request run [48076861762](https://github.com/solidvogel-create/ai-devmemory/actions/runs/48076861762), 18/18 jobs green |
| AC-M0-12 | Threat model with security requirements | `docs/THREAT_MODEL.md` |
| AC-M0-13 | All work on branch `feature/m0-foundation`; pushed only after explicit approval; PR against `main` open, not merged; no force-push | `git log origin/main..origin/feature/m0-foundation`; [PR #1](https://github.com/solidvogel-create/ai-devmemory/pull/1) |

## M1 – Functional core

| ID | Criterion | Evidence |
|---|---|---|
| AC-M1-01 | `init <slug>` creates `<data-home>/projects/<slug>/memory.db` with schema v1; refuses existing projects without `--force`; invalid slugs rejected | `tests/test_projects.py`, `tests/test_cli.py` (`test_init_*`), `tests/test_paths.py` |
| AC-M1-02 | `add`, `show`, `list`, `update`, `delete` (soft) for all 9 kinds; kind/status pairs validated; every change writes a revision and an event | `tests/test_service.py`, `tests/test_cli.py` |
| AC-M1-03 | `search` returns FTS5 results ranked by bm25; identical results with the LIKE fallback for simple terms (test runs both paths) | `tests/test_search.py` (`test_fts_ranks_by_bm25`, `test_both_engines_find_the_same_entries`) |
| AC-M1-04 | `export --format json\|markdown` is deterministic (golden-file tests); JSON has `format_version`; it round-trips into a fresh DB without loss | `tests/test_exchange.py`, `tests/golden/` |
| AC-M1-05 | Hostile inputs (SQL meta characters, FTS syntax, 10 MB body, unicode edge cases, path traversal) are rejected or stored as inert data, never crash | `tests/test_hostile_input.py`, `tests/test_search.py`, `tests/test_exchange.py` (65 invalid and 9 malformed import files), `tests/test_paths.py` |
| AC-M1-06 | Test suite runs with sockets blocked (proves no network I/O) | autouse fixture in `tests/conftest.py`; `tests/test_no_network.py` |
| AC-M1-07 | `doctor` reports integrity check, schema version and last-write age; exit code ≠ 0 on problems | `tests/test_doctor.py`, `tests/test_cli.py` (`test_doctor_*`) |
| AC-M1-08 | Line coverage ≥ 85 % for `src/`; Ruff and mypy strict clean | `docs/TEST_REPORT.md` run M1-1; CI step "Tests with coverage gate" |
| AC-M1-09 | CI green on all 9 OS/Python combinations (requires push approval) | `docs/TEST_REPORT.md` run M1-2: [48123837640](https://github.com/solidvogel-create/ai-devmemory/actions/runs/48123837640), 9/9 green |

### Additional requirements from the external M0 review (received 2026-12-08)

Checked against the M1 state when they arrived. "Already met" means no code change was
needed; "added" names what was missing.

| ID | Requirement | State | Evidence and tests | Remaining limitation |
|---|---|---|---|---|
| RQ-01 | Append-only history also holds against `INSERT OR REPLACE` | **added**: triggers `entry_revision_no_replace`, `event_log_no_replace` | `test_history_cannot_be_overwritten_by_conflict_clauses` (4 statement forms), `test_history_still_accepts_new_rows`, existing `test_revision_history_is_append_only`, `test_event_log_is_append_only` | Protects against faulty or careless SQL. Someone with write access to the file can drop the triggers; that needs signed backups (OI-06) |
| RQ-02 | One project per database is enforced | **added**: trigger `project_single` | `test_database_holds_exactly_one_project` (3 statement forms × same/other id), `test_import_never_overwrites` | Deleting the project row is not blocked; such a database is reported as a storage error (`test_database_without_project_row_is_a_storage_error`) |
| RQ-03 | Entry, revision and audit event are written atomically | already met (ADR-0017) | `test_failed_write_rolls_back_completely` (add, update, delete), `test_update_writes_revision_and_event`, `test_duplicate_id_is_rejected_by_the_database`, `test_build_database_failure_leaves_nothing_behind`, `test_failed_restart_keeps_the_existing_project` | – |
| RQ-04 | Parallel writers covered by regression tests | already met | `tests/test_concurrency.py` (4 processes: 80 new entries with updates; 20 updates of one entry, none lost), `test_two_connections_see_each_other`, `test_stale_write_is_detected_in_the_database`, `test_expected_version_guards_against_lost_updates` | Waiting time fixed at 5 s (OI-24) |
| RQ-05 | FTS5 and LIKE fallback fully tested | already met; **added** a simulated SQLite build without FTS5 | `tests/test_search.py` (85 tests on both engines), `test_sqlite_build_without_fts5_is_fully_usable`, `test_fts_can_be_switched_off`, `test_migrate_adds_the_index_to_an_existing_database`, `test_inconsistent_search_index_is_reported` | No CI runner has a real SQLite without FTS5; the missing capability is simulated at the probe |
| RQ-06 | Better secret scanner; Git history checked separately | **added**: 7 more patterns in the repository scan (13 in total) and 6 more in the write-time warning (10); new history scan | `test_secret_patterns_detect_synthetic_samples` (13 samples), `test_git_history_contains_no_secrets`, `test_no_new_commit_exposes_a_personal_address`, `test_secret_warnings_name_the_pattern_but_never_the_secret` | Pattern matching finds known formats only. 7 old commits carry a personal author address in their metadata (OI-10); the test pins that list so it cannot grow |
| RQ-07 | GitHub Actions pinned to full, verified commit SHAs | already met (done in M1 before the requirement arrived) | `.github/workflows/ci.yml`: 40-character SHAs of `actions/checkout` v4.4.0 and `actions/setup-python` v5.6.0; GitHub reports both commits as signature-verified (checked with `gh api`, TEST_REPORT run M1-3) | The runner images and `pip` packages of the dev tools are not pinned |
| RQ-08 | No duplicate CI runs | **added**: `push` only for `main`, `pull_request` for branches, one concurrency group per pull request | `.github/workflows/ci.yml`; run counts in TEST_REPORT run M1-3 | A feature branch without a pull request is not tested by CI |
| RQ-09 | Destructive operations only with explicit approval | already met | Tool: `delete` is a soft delete with `restore`; `init --force` and `export --force` are explicit and `init --force` keeps a backup; `import` never overwrites (`test_soft_delete_and_restore`, `test_force_keeps_the_old_database_as_backup`, `test_init_refuses_existing_project_without_force`, `test_import_never_overwrites`, `test_export_and_import`). Process: AGENTS.md rule 9 (no push, merge, tag or publish without approval); no force-push was used | The tool has no hard delete at all; removing data for good means deleting files by hand |

## M2 – Session and context engine

| ID | Criterion |
|---|---|
| AC-M2-01 | `session start/end` records client, model and times |
| AC-M2-02 | `session end --handoff` produces a structured handoff; `session resume` renders it |
| AC-M2-03 | Decisions support supersession; superseded entries are marked and excluded from packs by default |
| AC-M2-04 | `context --budget N` never exceeds N estimated tokens (property test) |
| AC-M2-05 | Same DB + same parameters → byte-identical pack and manifest (test) |
| AC-M2-06 | Manifest lists every candidate with score, decision and reason |
| AC-M2-07 | Pack begins with a health header and an untrusted-data preamble |
| AC-M2-08 | `history <id>` shows every revision |

## M3 – AI integration

| ID | Criterion |
|---|---|
| AC-M3-01 | MCP server (optional extra) exposes read tools and context resources; tested with an MCP client in CI |
| AC-M3-02 | Writes refused unless enabled per project and kind; refusals logged |
| AC-M3-03 | Documented, tested setup for Claude Code and Codex; further adapters only after review |
| AC-M3-04 | Renderers for AGENTS.md, CLAUDE.md, GEMINI.md sections and plain prompt |
| AC-M3-05 | Optional hook commands capture events through the CLI without any model or login |

## M4 – Knowledge engine

| ID | Criterion |
|---|---|
| AC-M4-01 | Links between entries queryable in both directions |
| AC-M4-02 | Staleness: review dates and code-anchor hash changes flag entries (tests with synthetic files) |
| AC-M4-03 | Obsidian export: one file per entry, YAML front matter, wikilinks; safe filenames on all OSes |
| AC-M4-04 | Search extensible via a documented interface (FTS, LIKE, future plugins) |

## M5 – Migration and security

| ID | Criterion |
|---|---|
| AC-M5-01 | `backup` writes a manifest with SHA-256 for every file |
| AC-M5-02 | `verify` detects any single-byte change (test) |
| AC-M5-03 | `restore` validates completely before writing; atomic replace; previous DB kept |
| AC-M5-04 | Malicious archives (zip slip, zip bomb, wrong schema) are rejected (tests) |
| AC-M5-05 | Backup made on one OS restores on the others (CI cross-OS job) |
| AC-M5-06 | Security review against THREAT_MODEL.md documented; all SR-xx have tests |

## M6 – Open-source release

| ID | Criterion |
|---|---|
| AC-M6-01 | CI green on Windows/Linux/macOS × 3.11–3.13 |
| AC-M6-02 | English and German README and installation guide |
| AC-M6-03 | Example project with synthetic data |
| AC-M6-04 | Release checklist completed; built sdist/wheel install-tested; PyPI publication prepared but only executed after explicit approval |
