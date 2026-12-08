# Changelog

All notable changes are documented here. Format based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions will follow
[Semantic Versioning](https://semver.org/) from the first release.

## [Unreleased]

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
- GitHub Actions CI definition (Windows/Linux/macOS × Python 3.11–3.13), not yet run.
- `.gitattributes` for LF line endings.

### Changed
- ROADMAP restructured from M0–M4 to the binding milestones M0–M6.
- README, SECURITY and CONTRIBUTING expanded.
