# Open issues, questions and limitations

Updated: 2026-12-08 (end of M1). IDs are stable; closed items stay with their resolution.

## Decisions needed from the maintainer

| ID | Question | Recommendation | Blocking |
|---|---|---|---|
| OI-10 | **Commit author e-mail.** ✅ Resolved 2026-12-08: the maintainer chose the GitHub noreply address. The repository-local Git identity uses it, and all unpushed M0 commits were rewritten with it. Remaining: the 6 commits already on `origin/main` still carry the personal address; changing them would require a force-push to `main` (not planned). **New 2026-12-08:** the merge commit of PR #1 (`a91d5bf`), created by GitHub's merge button, also carries the personal address, because GitHub uses the account's primary address for web merges. A test now pins these 7 commits so the list cannot grow unnoticed | Before merging PR #2: enable "Keep my email addresses private" in the GitHub e-mail settings, otherwise the next merge commit carries the personal address again (and the new test fails on `main`) | M1 merge |
| OI-11 | Push `feature/m0-foundation` and open a PR | ✅ Resolved 2026-12-08: pushed after approval; merged as [PR #1](https://github.com/solidvogel-create/ai-devmemory/pull/1) after the maintainer's approval | – |
| OI-12 | Enable GitHub private vulnerability reporting | Yes (repository settings) | No |
| OI-19 | **Additional M1 requirements from the external M0 review.** ✅ Resolved 2026-12-08: the nine requirements arrived after the first M1 push and were checked one by one. Five were already met, four needed additions (history safe against `INSERT OR REPLACE`, one project per database, secret scanner with Git history scan, single CI run). Evidence per requirement: [ACCEPTANCE_CRITERIA.md](ACCEPTANCE_CRITERIA.md#additional-requirements-from-the-external-m0-review-received-2026-12-08) | Independent M1 acceptance review | M1 merge |

## Open technical questions

| ID | Topic | Notes | Target |
|---|---|---|---|
| OI-01 | Competitive landscape moves fast | Re-run the analysis before M3 and M6; several claims are secondary-source only (marked S) | M3, M6 |
| OI-02 | Short CLI alias (`devmem`?) | Decided in M1: no alias before the release. A second command name is a packaging decision and needs the name check on PyPI and package managers that belongs to M6 | M6 |
| OI-03 | Optional repo-local store (`.devmemory/`) | Conflicts with ADR-0004 default; maybe export-only in the repo | M4 |
| OI-04 | Revision table growth | Compaction or retention policy without breaking auditability | M4 |
| OI-05 | Semantic search | Optional plugin (local embeddings), never in the core path | after M4 |
| OI-06 | Backup authenticity | SHA-256 detects corruption only; consider minisign/SSH signatures | M5 |
| OI-07 | Users without Python | pipx/uv docs; standalone binaries (PyInstaller/zipapp) | M6 |
| OI-08 | Pin GitHub Actions by commit SHA | ✅ Resolved in M1: `actions/checkout` v4.4.0 and `actions/setup-python` v5.6.0 pinned by SHA. Newer major versions exist; updating is a deliberate change | – |
| OI-09 | Encryption at rest | Out of scope for the core; evaluate SQLCipher as an optional extra (adds a dependency) | after M5 |
| OI-13 | Token estimate accuracy | `ceil(chars/4)` is rough for code and non-Latin text; document per target; allow user factor | M2 |
| OI-14 | MCP SDK license and version | Verify license and API stability of the official Python SDK before M3 | M3 |
| OI-15 | Capture without explicit agent calls | Hooks per client differ; design CLI hook commands that need no model | M3 |
| OI-16 | Concurrent writers (two agents at once) | ✅ Resolved in M1 (ADR-0017): WAL, `BEGIN IMMEDIATE`, busy timeout 5 s, version check; `tests/test_concurrency.py` runs 4 processes | – |
| OI-17 | Anchor path CHECK is stricter than needed | ✅ Resolved in M1: the CHECK rejects only whole `..` segments; `paths.validate_relative_path` validates per segment | – |
| OI-18 | Default status per kind | ✅ Resolved in M1: the first status of each kind in `models.STATUSES_BY_KIND` is its default | – |
| OI-20 | Search differs between engines for partial words | FTS5 matches whole words, the LIKE fallback matches substrings (ADR-0016). Prefix search would need an explicit option | M4 |
| OI-21 | No commands for sessions, links and anchors | Tables exist and are exported/imported; commands come with M2 (sessions) and M4 (links, anchors) | M2, M4 |
| OI-22 | Backup files of `init --force` accumulate | `memory.db.bak-<timestamp>` is never removed by the tool; a listing/cleanup command belongs to M5 | M5 |
| OI-23 | Symlink test skipped on Windows | Creating symlinks needs a privilege the developer account does not have; the test runs on all three operating systems in CI | – |
| OI-24 | Busy timeout is fixed at 5 s | Long-running writers make others fail with exit code 6; make it configurable if real use shows the need | M3 |

## Known limitations of the M1 state

- Command-line only. No sessions, context packs, MCP server, links, anchors or backups.
- Every CI runner ships FTS5. The LIKE fallback is therefore tested by creating projects
  without the index (`fts=False`), not on a SQLite build that lacks FTS5.
- Text search is case-insensitive only as far as SQLite is: FTS5 folds Unicode case,
  `LIKE` folds ASCII only.
- The credential warning knows four patterns and never blocks a write.
- A project database must not be placed on a network share: SQLite's WAL mode needs a
  local file system.
- CI runs once per change: `pull_request` for branches, `push` for `main`. A feature
  branch without a pull request is not tested by CI.
- The append-only and one-project rules are database triggers. They stop faulty SQL, not
  someone who can edit the database file.
- GitHub-hosted macOS runners were short of capacity on 2026-12-08: three macOS jobs were
  cancelled before starting ("job was not acquired by Runner") and passed after re-runs.
  No code change was involved.
- Competitive analysis: some claims rely on secondary sources (marked S/n/v).

## Environment issues during M0 (not project defects)

- **claude-mem** (memory plugin of the development environment) could not save
  observations: expired Claude Code login. No impact on the repository; documented as a
  competitive use case.
- **sage / Norton AI Agent Protection** and a "GateGuard" hook required confirmations
  before writes and deletions; one deletion (a duplicate clone in a temporary session
  folder) was blocked and left in place. No impact on the repository.
- Cloning into the deep session folder failed ("Filename too long"); solved by working at
  `C:\Users\<user>\OpenSource\ai-devmemory`.
