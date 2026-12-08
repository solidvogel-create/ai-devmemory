# Open issues, questions and limitations

Updated: 2026-12-08 (end of M0). IDs are stable; closed items stay with their resolution.

## Decisions needed from the maintainer

| ID | Question | Recommendation | Blocking |
|---|---|---|---|
| OI-10 | **Commit author e-mail.** ✅ Resolved 2026-12-08: the maintainer chose the GitHub noreply address. The repository-local Git identity uses it, and all unpushed M0 commits were rewritten with it. Remaining: the 6 commits already on `origin/main` still carry the personal address; changing them would require a force-push to `main` (not planned). | Optional: enable "Block command line pushes that expose my email" in GitHub e-mail settings | – |
| OI-11 | Push `feature/m0-foundation` and open a PR | ✅ Resolved 2026-12-08: pushed after approval; CI 9/9 green; [PR #1](https://github.com/solidvogel-create/ai-devmemory/pull/1) open. Merge only after the independent M0 acceptance review | Merge |
| OI-12 | Enable GitHub private vulnerability reporting | Yes (repository settings) | No |

## Open technical questions

| ID | Topic | Notes | Target |
|---|---|---|---|
| OI-01 | Competitive landscape moves fast | Re-run the analysis before M3 and M6; several claims are secondary-source only (marked S) | M3, M6 |
| OI-02 | Short CLI alias (`devmem`?) | Check name collisions on PyPI and in common package managers | M1 |
| OI-03 | Optional repo-local store (`.devmemory/`) | Conflicts with ADR-0004 default; maybe export-only in the repo | M4 |
| OI-04 | Revision table growth | Compaction or retention policy without breaking auditability | M4 |
| OI-05 | Semantic search | Optional plugin (local embeddings), never in the core path | after M4 |
| OI-06 | Backup authenticity | SHA-256 detects corruption only; consider minisign/SSH signatures | M5 |
| OI-07 | Users without Python | pipx/uv docs; standalone binaries (PyInstaller/zipapp) | M6 |
| OI-08 | Pin GitHub Actions by commit SHA | Currently pinned by major version tag | M1 |
| OI-09 | Encryption at rest | Out of scope for the core; evaluate SQLCipher as an optional extra (adds a dependency) | after M5 |
| OI-13 | Token estimate accuracy | `ceil(chars/4)` is rough for code and non-Latin text; document per target; allow user factor | M2 |
| OI-14 | MCP SDK license and version | Verify license and API stability of the official Python SDK before M3 | M3 |
| OI-15 | Capture without explicit agent calls | Hooks per client differ; design CLI hook commands that need no model | M3 |
| OI-16 | Concurrent writers (two agents at once) | WAL mode + busy timeout; test with parallel processes | M1 |
| OI-17 | Anchor path CHECK is stricter than needed | `NOT LIKE '%..%'` also rejects legitimate names such as `file..txt`; replace with segment-based validation in the app layer when M1 freezes the schema | M1 |
| OI-18 | Default status per kind | DB default is `active`, but tasks/bugs start as `open`, decisions as `proposed`; the service layer must set the default per kind | M1 |

## Known limitations of the M0 state

- Only `--version` and `env` exist; there is no memory functionality yet.
- The schema is a **draft**; M1 may still change it (then it gets frozen and versioned).
- CI is green on all 9 OS/Python combinations. The LIKE fallback for SQLite builds without FTS5 is untested
  because every runner ships FTS5 (implementation and tests in M1).
- The CI workflow triggers on both `push` to `feature/**` and `pull_request`, so PR
  updates run the matrix twice. Acceptable for now; revisit with OI-08.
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
