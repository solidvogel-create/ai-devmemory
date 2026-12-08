# Roadmap

Milestones follow the project's master brief. Acceptance criteria per milestone are in
[docs/ACCEPTANCE_CRITERIA.md](docs/ACCEPTANCE_CRITERIA.md); current status in
[docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md). Nothing is released yet.

## M0 — Analysis and foundation
Status: **complete, merged into `main` with PR #1.**
- Repository analysis, competitive analysis, license check, USP hypotheses.
- Architecture, data model (draft schema v1, tested), threat model, ADRs.
- Project structure, development environment, test strategy, CI definition.

## M1 — Functional core
Status: **implemented on branch `feature/m1-core`, pending acceptance review.**
- SQLite database with schema v1 (frozen from the M0 draft) and migrations framework.
- Project management (`init`, `projects`), entries for all kinds (`add/show/list/update/delete`).
- Full-text search (FTS5, LIKE fallback).
- CLI; Markdown and JSON export (deterministic, round-trip tested).
- `doctor` health check; no-network test guard; ≥ 85 % coverage.

## M2 — Session and context engine
- Session management; structured handoffs; resume briefing.
- Decision log with supersession; revision history view.
- Deterministic context packs with budget, deduplication and manifest.

## M3 — AI integration
- MCP server (optional extra), read-only by default, explicit write permissions per kind.
- Claude Code and Codex integration (MCP + AGENTS.md/CLAUDE.md renderers + CLI hooks).
- Further adapters (Gemini CLI, Cursor/Grok Build, Ollama plain prompt) after technical review.

## M4 — Knowledge engine
- Knowledge management across kinds, typed links in both directions.
- Staleness detection (review dates, code-anchor hashes).
- Obsidian export; extensible search interface.

## M5 — Migration and security
- Manifested backups with SHA-256, verification, validated restore.
- Import/export across machines and OSes; robust error handling.
- Security review against the threat model.

## M6 — Open-source release
- Cross-platform CI green; installation guide; English and German documentation.
- Example project with synthetic data; security documentation; release checklist.
- Preparation of a PyPI publication (publication only after explicit approval).
