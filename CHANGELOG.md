# Changelog

All notable changes are documented here. Format based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions will follow
[Semantic Versioning](https://semver.org/) from the first release.

## [Unreleased]

### Fixed (M1, findings of the external code review, 2026-12-08)
- A symbolic link in place of `memory.db` is refused, and a database that belongs to
  another project (copied or hard-linked into a second project directory) no longer
  opens under the wrong name.
- `init --force` keeps the write-ahead log with the old database instead of deleting it,
  so a write committed while it runs is in the backup. A database that cannot be moved
  because it is in use is reported as a conflict (exit code 5) and left unchanged.
- Placing a new database on a file system without hard links can no longer replace a
  file that another process created at the same moment.
- `show`, `list`, `search`, `history` and `export` read one snapshot of the database. A
  concurrent write can no longer produce an entry with the tags or history of a newer
  version.

### Added (M1, 2026-12-08, branch `feature/m1-core`)
- Schema v1 frozen (`schema/v1.sql`), ordered migrations, optional FTS5 index in its own
  script (`schema/v1_fts.sql`); databases from a newer tool version are refused.
- Project management: `init` (with `--force`, which keeps the old database as a backup
  file) and `projects`. One database per project under the data home.
- Entries of all 9 kinds: `add`, `show`, `list`, `update`, `delete` (soft), `restore`.
  Kind/status pairs, sizes and characters are validated; every change writes a revision
  snapshot and an audit event in one transaction; `--expect-version` detects conflicts.
- `search`: FTS5 ranked by bm25 with a LIKE fallback; terms are always literal text.
- `export` as deterministic JSON (`format_version` 1, lossless) or Markdown; `import`
  of a JSON export into a new project after full validation.
- `doctor`: schema version, integrity, foreign keys, search index against the data,
  entry counts, age of the last write; exit code 1 on problems.
- Exit codes 0–6, `--json` output, settings through `AI_DEVMEMORY_HOME`,
  `AI_DEVMEMORY_PROJECT`, `AI_DEVMEMORY_ACTOR`, `AI_DEVMEMORY_DISABLE_FTS`.
- Warning (never blocking) when an entry looks like it contains a credential.
- 502 new tests: service, search on both engines, golden-file exports, round trip,
  invalid and hostile import files, CLI, concurrency with parallel processes, a
  no-network guard and a source scan. Coverage gate of 85 % in CI.
- ADR-0015 to ADR-0018.

### Added (M1, requirements from the external M0 review)
- Database triggers: history tables refuse `INSERT OR REPLACE` on an existing key; a
  database refuses a second project.
- Secret scanning: 7 more patterns for the repository scan, 6 more for the write-time
  warning, and a scan of the whole Git history; a test pins the commits that carry a
  personal author address.
- Test with a simulated SQLite build without FTS5.
- CI runs once per change (pull requests through `pull_request`, `main` through `push`)
  and checks out the full history.

### Changed (M1)
- `schema/v1_draft.sql` became `schema/v1.sql`. Against the draft: the anchor path check
  rejects only whole `..` segments (OI-17); the shape of `event_log.action` is checked by
  the database, its vocabulary by the application; the FTS5 table moved to its own file.
- Version `0.1.0.dev0`. GitHub Actions are pinned by commit SHA (OI-08).

### Fixed (M1, found by tests and an independent review before the first push)
- `doctor` did not compare the search index with the data and would have reported a
  stale index as consistent.
- A database file that cannot be opened stayed locked on Windows.
- Crafted import files could end in a traceback instead of a validation error; revision
  snapshots and event entry ids were not validated.
- `init --force` could leave the project without an active database if the rebuild
  failed; data only present in the write-ahead log could be missing from the backup.
- Two processes creating the same project or export file could overwrite each other.
- Markdown export: titles, categories, authors and the project name are now escaped.

### Added (M0, 2026-12-08, branch `feature/m0-foundation`)
- Python package skeleton (`src/ai_devmemory`) with zero runtime dependencies.
- CLI `ai-devmemory` with `--version` and `env` (Python/SQLite capability check).
- Draft data model `schema/v1_draft.sql` (typed entries, links, tags, code anchors,
  append-only revisions and audit log, FTS5 index) with 44 schema tests.
- Repository hygiene tests (required docs, no secrets, private e-mails, machine paths or
  database files).
- Documentation: architecture, competitive analysis, threat model, 14 ADRs, acceptance
  criteria M0–M6, test strategy, test report, project status, open issues, AGENTS.md,
  CLAUDE.md.
- GitHub Actions CI (Windows/Linux/macOS × Python 3.11–3.13); first run 9/9 green.
- `.gitattributes` for LF line endings.

### Changed
- ROADMAP restructured from M0–M4 to the binding milestones M0–M6.
- README, SECURITY and CONTRIBUTING expanded.
