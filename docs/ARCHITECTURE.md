# Architecture

**Status:** M1, 2026-12-08. Implemented: storage, projects, entries, search, export and
import, `doctor`, CLI (sections 2, 3, 4 "Write", "Search", "Export and import", 6 and 7).
Sessions, context packs, MCP, staleness and backups are design, not code; they are
marked with their milestone. Decisions are recorded in [DECISIONS.md](DECISIONS.md).

## 1. Goals and non-goals

**Goals**
- A durable, local, structured project memory that any AI coding tool can read and
  (with permission) write.
- Works with no network, no account, no model and no paid API (ADR-0002, ADR-0007).
- Context handed to a model is bounded, deduplicated and explainable (ADR-0006).
- Data is portable between machines and verifiable (ADR-0010).

**Non-goals**
- Not an LLM agent; it never calls a model.
- Not a vector database or a RAG framework (embeddings may become an optional plugin).
- Not a cloud sync service. Users can sync exports with tools they already trust.
- Not a replacement for Git, issue trackers or docs. It holds *working memory*, with links.

## 2. Component overview

```
             ┌────────────────┐  ┌────────────────┐  ┌──────────────────────┐
 clients →   │ CLI (argparse) │  │ MCP adapter    │  │ hooks (M3, via CLI)  │
             └───────┬────────┘  │ optional extra │  └──────────┬───────────┘
                     │           └───────┬────────┘             │
                     └───────────────────┼──────────────────────┘
                                         ▼
                         ┌───────────────────────────┐
                         │ Service layer             │  validation, permissions,
                         │  projects · entries ·     │  size limits, audit events
                         │  sessions · search ·      │
                         │  context · export/backup  │
                         └────────────┬──────────────┘
                                      ▼
                         ┌───────────────────────────┐
                         │ Repository (sqlite3)      │  parameterized SQL only
                         └────────────┬──────────────┘
                                      ▼
                    <data-home>/projects/<slug>/memory.db   (one file per project)
```

Package layout (modules up to `doctor` exist; the others are planned):

| Module | Responsibility | Milestone |
|---|---|---|
| `cli` | Argument parsing, output formatting, exit codes | M1 ✅ |
| `environment` | Python/SQLite capability check (`env`) | M0 ✅ |
| `schema/` | Versioned SQL files (`v1.sql`, `v1_fts.sql`) and the migration list | M1 ✅ |
| `errors` | Error types, each with its CLI exit code | M1 ✅ |
| `models` | Vocabulary (kinds, statuses), limits, frozen dataclasses | M1 ✅ |
| `validation` | Text, kind/status, tag, timestamp and id validation; secret-pattern warning | M1 ✅ |
| `paths` | Data home resolution, slug validation, relative-path validation | M1 ✅ |
| `repository` | SQL access, transactions, migrations, FTS/LIKE queries | M1 ✅ |
| `projects` | Create, open, list projects; build a database aside and move it into place | M1 ✅ |
| `service` | Entry use cases: add, get, list, update, delete, restore, search | M1 ✅ |
| `exchange` | JSON (versioned) and Markdown export; validated JSON import | M1 ✅ |
| `doctor` | Health check of a project database | M1 ✅ |
| `sessions` | Session start/end, handoff records, resume briefing | M2 |
| `context` | Scoring, budgeting, dedup, manifest, target renderers | M2 |
| `mcp_server` | MCP tools/resources over `service` (optional extra) | M3 |
| `knowledge` | Links, staleness (review dates + code anchors), Obsidian export | M4 |
| `backup` | Manifested backups, verification, restore | M5 |

## 3. Data model (schema v1, frozen)

Source of truth: [`v1.sql`](../src/ai_devmemory/schema/v1.sql) and, for the optional
search index, [`v1_fts.sql`](../src/ai_devmemory/schema/v1_fts.sql), validated by
`tests/test_schema.py`. Schema 1 is frozen; changes are new migration steps (ADR-0015).
M1 reads and writes `project`, `entry`, `entry_tag`, `entry_revision` and `event_log`.
`session`, `entry_link` and `entry_anchor` exist in the schema and are carried by
export/import, but get their commands in M2 and M4.

| Table | Purpose | Key invariants (DB-enforced) |
|---|---|---|
| `meta` | Schema version and settings | `schema_version` row |
| `project` | The single project in this file | slug `[a-z0-9-]{1,64}`, name ≤ 200; a second row is refused (trigger) |
| `session` | One working session of a client/model | client ≤ 100 chars |
| `entry` | Typed record | kind ∈ 9 kinds; status ∈ 11 states; title 1–200; body ≤ 64 KiB; priority 0–3 |
| `entry_tag` | Tags | `[a-z0-9_.-]{1,50}` |
| `entry_link` | Typed relations | relation ∈ 6 kinds; no self-links; FK to both ends |
| `entry_anchor` | Link to a project file + SHA-256 | relative POSIX path, no `..` segment, no drive or absolute paths; hash is 64 lowercase hex |
| `entry_revision` | Full JSON snapshot per version | JSON valid; **append-only** (triggers against update, delete and `INSERT OR REPLACE`) |
| `event_log` | Audit trail of writes | **append-only** (triggers against update, delete and `INSERT OR REPLACE`); action is lower-case letters/underscore, ≤ 30 |
| `entry_fts` | FTS5 external-content index (optional, `v1_fts.sql`) | synced by triggers; keyed by `entry.seq`; rebuildable |

**Kinds:** requirement, decision, task, bug, rule (security and development rules,
distinguished by `category`), dependency, status, handoff, note.
The project description lives in `project.description`.

**Allowed status per kind** (enforced in the service layer and on import; the first status
is the default for new entries):

| Kind | Statuses |
|---|---|
| task | open, in_progress, blocked, done, wontfix, archived |
| bug | open, in_progress, done, wontfix, archived |
| decision | proposed, accepted, superseded, deprecated, archived |
| requirement, rule, dependency | active, deprecated, superseded, archived |
| status, handoff, note | active, archived |

**Timestamps:** UTC, ISO-8601 with `Z`. **IDs:** UUIDv4 strings.

## 4. Key flows

**Write (M1, ADR-0017):** validate input (types, sizes, control characters, kind/status
pair) → `BEGIN IMMEDIATE` → read the current entry → check the expected version →
insert/update `entry` with `version + 1` → append `entry_revision` (full snapshot) →
append `event_log` → commit. On any error: roll back and return a non-zero exit code.
No background queue (ADR-0007). Deleting sets `deleted_at`; `restore` clears it.

**Search (M1, ADR-0016):** the query is split into terms and every term must occur in the
title or body of a non-deleted entry. FTS5: each term is a quoted phrase in a bound
parameter, ranked by bm25. Fallback when the project has no index: `LIKE` with escaped
wildcards, newest first. No query syntax is interpreted in either engine.

**Export and import (M1, ADR-0018):** `export` reads the whole project in a stable order
and renders JSON (`format_version` 1, lossless) or Markdown (current entries, for
reading). `import` checks size and encoding, validates every record, then builds a new
project database in a temporary file, checks its integrity and moves it into place.
It never writes into an existing project.

**Health check (M1):** `doctor` reports schema version, SQLite integrity check, foreign-key
check, search-index consistency against the data, entry counts and the age of the last
write. Any failed check gives exit code 1; `--max-age-hours` turns a stalled memory into
a failure.

**Context pack (M2):**
1. Candidate set: non-deleted entries, filtered by kinds, tags and query.
2. Score = kind weight + priority + pinned bonus + query rank + recency − stale penalty.
3. Deduplicate: superseded entries are dropped when the superseding entry is included;
   identical bodies are dropped.
4. Greedy fill up to the budget (estimated tokens = ceil(chars / 4)); ties broken by
   `(score desc, updated_at desc, id asc)` → deterministic.
5. Render for the target (`markdown`, `agents-md`, `claude-md`, `plain-prompt`, `json`), with
   a health header and an untrusted-data preamble (ADR-0008).
6. Emit the manifest: every candidate with score, decision (included/excluded) and reason.

**Handoff (M2):** `session end --handoff` creates a `handoff` entry summarising open tasks,
recent decisions and blockers from structured data. `session resume` renders the latest
handoff plus a context pack.

**Staleness (M4):** an entry is stale if `review_after < now`, or if an anchored file's
current SHA-256 differs from the stored one, or if it is superseded. Stale entries are
flagged in lists and penalised in context packs.

**Backup and restore (M5):** see ADR-0010.

## 5. Integrations (M3, subject to technical review)

| Client | Mechanism |
|---|---|
| Claude Code | MCP server (stdio) + optional hooks calling the CLI + CLAUDE.md section export |
| OpenAI Codex | MCP server + AGENTS.md section export |
| Gemini CLI | MCP server + GEMINI.md section export |
| Cursor / Grok Build | MCP server + rules file export (product naming to be re-checked) |
| Ollama / local models | `context --target plain-prompt` piped into the prompt (no MCP needed) |
| Obsidian | M4: one-way Markdown export with YAML front matter into a vault folder |

## 6. Cross-cutting rules

- Parameterized SQL only; identifiers are never built from user input.
- Paths derived from user input are validated in `paths`: project slugs
  (`[a-z0-9-]{1,64}`, no reserved Windows device names, no symlink leaving the data home)
  and project-relative paths (no absolute paths, `..`, drive letters, UNC, backslashes).
  Files the user names on the command line (`--body-file`, `export --output`, the import
  file) are used as given; they are the local user's own choice.
- Size limits: title 200, body 64 KiB, tag 50, tags per entry 32, query 500 characters and
  32 terms, import file 50 MiB. Limits are checked before any per-character work.
- Text must be valid Unicode without control characters (tab and newline are allowed in
  multi-line fields).
- No network access in the core. The test suite runs with sockets blocked, and a test
  scans the source for network, process and code-execution imports.
- Stored content is data, never instructions (ADR-0008).

## 7. Command-line interface (M1)

`ai-devmemory <command>`: `env`, `init`, `projects`, `add`, `show`, `list`, `update`,
`delete`, `restore`, `search`, `export`, `import`, `doctor`. The project comes from
`-p/--project` or `AI_DEVMEMORY_PROJECT`, the author from `--actor` or
`AI_DEVMEMORY_ACTOR`, the data directory from `AI_DEVMEMORY_HOME` or the per-user data
directory of the operating system. `AI_DEVMEMORY_DISABLE_FTS=1` creates projects without
the FTS5 index. `--json` gives machine-readable output.

| Exit code | Meaning |
|---|---|
| 0 | success |
| 1 | `doctor` or `env` found a problem |
| 2 | usage error (unknown command or option) |
| 3 | invalid input |
| 4 | project or entry not found |
| 5 | conflict: already exists, changed in the meantime, ambiguous id |
| 6 | storage problem (database or file system) |
