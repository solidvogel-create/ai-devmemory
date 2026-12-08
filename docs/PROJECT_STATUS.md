# Project status

**Updated:** 2026-12-08 · **Active milestone:** M1 implemented, awaiting review ·
**Branch:** `feature/m1-core` (based on `main` at `a91d5bf`) · **Version:** 0.1.0.dev0

## Summary

M0 is merged ([PR #1](https://github.com/solidvogel-create/ai-devmemory/pull/1), merge
commit `a91d5bf`). M1 (functional core) is implemented on `feature/m1-core`: a
command-line tool that stores, changes, searches, exports and imports typed project
records in one SQLite file per project and reports its own health. M1 is **not merged**;
that needs the maintainer's review. Sessions, context packs and the MCP adapter do not
exist yet (M2, M3).

## M1 acceptance criteria

| ID | Status | Evidence |
|---|---|---|
| AC-M1-01 init, refuse existing, invalid slugs | ✅ | `tests/test_projects.py`, `tests/test_cli.py`, `tests/test_paths.py` |
| AC-M1-02 entries of all 9 kinds, revision + event per change | ✅ | `tests/test_service.py`, `tests/test_cli.py` |
| AC-M1-03 FTS5 ranked by bm25, LIKE fallback with identical results | ✅ | `tests/test_search.py` |
| AC-M1-04 deterministic export, round trip without loss | ✅ | `tests/test_exchange.py`, `tests/golden/` |
| AC-M1-05 hostile input rejected or inert | ✅ | `tests/test_hostile_input.py`, `tests/test_search.py`, `tests/test_exchange.py` |
| AC-M1-06 suite runs with sockets blocked | ✅ | `tests/conftest.py`, `tests/test_no_network.py` |
| AC-M1-07 `doctor` with exit code on problems | ✅ | `tests/test_doctor.py`, `tests/test_cli.py` |
| AC-M1-08 coverage ≥ 85 %, Ruff and mypy clean | ✅ | 98 % locally, TEST_REPORT run M1-1 |
| AC-M1-09 CI green on 9 OS/Python combinations | ✅ | run [48123837640](https://github.com/solidvogel-create/ai-devmemory/actions/runs/48123837640) on `4e378cb`: 9/9 green, 581 passed in every job |

## What exists

| Area | State |
|---|---|
| Package `ai_devmemory` | 12 modules: `cli`, `service`, `repository`, `projects`, `exchange`, `doctor`, `validation`, `paths`, `models`, `errors`, `environment`, `schema` |
| Commands | `env`, `init`, `projects`, `add`, `show`, `list`, `update`, `delete`, `restore`, `search`, `export`, `import`, `doctor` |
| Data model | `schema/v1.sql` frozen as version 1; `schema/v1_fts.sql` optional index |
| Tests | 614; locally 612 passed and 2 skipped (no symlink rights on the developer account); coverage 98–99 % |
| CI | GitHub Actions matrix, actions pinned by SHA, coverage gate 85 % |
| Docs | all mandatory files current; ADR-0015 to ADR-0018 added |

## Not part of M1

- No commands yet for sessions, links between entries and code anchors. The tables exist
  and are carried by export/import (M2, M4).
- No context packs, no MCP server, no hooks (M2, M3). No backup/restore command (M5):
  `export`/`import` is the way to move a project today.

## Additional requirements from the external M0 review

Received after the first M1 push and checked one by one (OI-19): 5 of 9 were already
met, 4 needed additions, all done. Table with evidence, tests and limitations:
[ACCEPTANCE_CRITERIA.md](ACCEPTANCE_CRITERIA.md#additional-requirements-from-the-external-m0-review-received-2026-12-08).

## M1 code review (external, 2026-12-08)

Four findings (M1-R01 to M1-R04) were reproduced with tests in `tests/test_review_m1.py`
and fixed; details in [TEST_REPORT.md](TEST_REPORT.md), run M1-4, remaining limits in
[OPEN_ISSUES.md](OPEN_ISSUES.md).

## Next step

Independent acceptance review of M1, then merge of the M1 pull request. Before the
merge: switch on "Keep my email addresses private" on GitHub (OI-10). After that M2
(session and context engine), see
[ACCEPTANCE_CRITERIA.md](ACCEPTANCE_CRITERIA.md#m2--session-and-context-engine).

## Resume hints for the next session (any tool)

1. `git switch feature/m1-core` (or `main` once M1 is merged).
2. Activate `.venv`, run the quality gates from CONTRIBUTING.md.
3. Read `docs/OPEN_ISSUES.md` and the M1 report in `docs/reports/M1_REPORT.de.md`.
4. Do not merge, tag or publish without the maintainer's explicit approval.
