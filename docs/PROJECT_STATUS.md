# Project status

**Updated:** 2026-12-08 · **Active milestone:** M0 complete, awaiting review ·
**Branch:** `feature/m0-foundation`, pushed; [PR #1](https://github.com/solidvogel-create/ai-devmemory/pull/1) open, not merged · **Version:** 0.0.1.dev0

## Summary

M0 (analysis and foundation) is done. The repository holds a tested package skeleton, a
draft data model validated against SQLite, and complete design documentation. There is
**no memory functionality yet**; that starts with M1 after review.

## M0 acceptance criteria

| ID | Status | Evidence |
|---|---|---|
| AC-M0-01 required documents | ✅ | hygiene test (17 documents) |
| AC-M0-02 competitive analysis ≥ 12 tools | ✅ | 18 tools, sources, verification levels |
| AC-M0-03 ≥ 5 USP hypotheses mapped to criteria | ✅ | 7 hypotheses (U1–U7) |
| AC-M0-04 ADRs | ✅ | 14 ADRs (10 accepted, 4 proposed) |
| AC-M0-05 install, zero runtime deps | ✅ | fresh-venv wheel install, test |
| AC-M0-06 `--version`, `env` | ✅ | tests |
| AC-M0-07 data model executable and enforced | ✅ | 44 schema tests |
| AC-M0-08 no secrets/PII/DB files | ✅ | hygiene tests incl. detection self-check |
| AC-M0-09 roadmap M0–M6 | ✅ | test |
| AC-M0-10 local quality gates | ✅ | TEST_REPORT run M0-1 |
| AC-M0-11 CI defined and green | ✅ | first run 9/9 green; CI on `2750bf0`: push run [48076853351](https://github.com/solidvogel-create/ai-devmemory/actions/runs/48076853351) and pull_request run [48076861762](https://github.com/solidvogel-create/ai-devmemory/actions/runs/48076861762), 18/18 jobs green |
| AC-M0-12 threat model | ✅ | 13 threats, 10 security requirements |
| AC-M0-13 branch work, push only after approval, no merge | ✅ | pushed after approval; [PR #1](https://github.com/solidvogel-create/ai-devmemory/pull/1) open, not merged |

## What exists

| Area | State |
|---|---|
| Package `ai_devmemory` | skeleton: `cli` (`--version`, `env`), `environment`, `schema` loader |
| Data model | `schema/v1_draft.sql` (draft; frozen in M1) |
| Tests | 79 passing, 94 % coverage of `src/` |
| CI | GitHub Actions, all jobs green on `2750bf0` (push + pull_request, 18/18) |
| Docs | all mandatory files present and current |

## Next step

M1, functional core. See the work order at the end of the M0 report and
[ACCEPTANCE_CRITERIA.md](ACCEPTANCE_CRITERIA.md#m1--functional-core). Start only after the
maintainer has reviewed M0.

## Resume hints for the next session (any tool)

1. `git switch feature/m0-foundation` (or the M1 branch once created).
2. Activate `.venv`, run the quality gates from CONTRIBUTING.md.
3. Read `docs/OPEN_ISSUES.md`. M0 acceptance review of PR #1 is pending. Commits use the
   GitHub noreply address configured in the repository-local Git config (OI-10).
