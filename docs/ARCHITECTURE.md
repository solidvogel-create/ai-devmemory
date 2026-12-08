# Architecture

**Status:** M0 design, 2026-12-08. Only the package skeleton, the `env` command and
the draft schema (`src/ai_devmemory/schema/v1_draft.sql`) are implemented. Everything
else on this page is design, not code. Decisions are recorded in [DECISIONS.md](DECISIONS.md).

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

Planned package layout (M1–M5; only `cli`, `environment`, `schema` exist today):

| Module | Responsibility | Milestone |
|---|---|---|
| `cli` | Argument parsing, output formatting, exit codes | M0 (stub), M1 |
| `environment` | Python/SQLite capability check (`env`), later `doctor` | M0, M1 |
| `schema/` | Versioned SQL files and migrations | M0 draft, M1 frozen |
| `paths` | Data home resolution, slug validation, safe path joins | M1 |
| `models` | Frozen dataclasses for Project, Entry, Session, Link, Anchor | M1 |
| `repository` | SQL access, transactions, FTS/LIKE search | M1 |
| `service` | Use cases, validation, permission checks, event logging | M1 |
| `export` | JSON (versioned) and Markdown renderers | M1 |
| `sessions` | Session start/end, handoff records, resume briefing | M2 |
| `context` | Scoring, budgeting, dedup, manifest, target renderers | M2 |
| `mcp_server` | MCP tools/resources over `service` (optional extra) | M3 |
| `knowledge` | Links, staleness (review dates + code anchors), Obsidian export | M4 |
| `backup` | Manifested backups, verification, restore | M5 |

## 3. Data model (schema v1 draft)

Source of truth: [`v1_draft.sql`](../src/ai_devmemory/schema/v1_draft.sql), validated by
`tests/test_schema_draft.py`. It becomes binding when M1 freezes it.

| Table | Purpose | Key invariants (DB-enforced) |
|---|---|---|
| `meta` | Schema version and settings | `schema_version` row |
| `project` | The single project in this file | slug `[a-z0-9-]{1,64}`, name ≤ 200 |
| `session` | One working session of a client/model | client ≤ 100 chars |
| `entry` | Typed record | kind ∈ 9 kinds; status ∈ 11 states; title 1–200; body ≤ 64 KiB; priority 0–3 |
| `entry_tag` | Tags | `[a-z0-9_.-]{1,50}` |
| `entry_link` | Typed relations | relation ∈ 6 kinds; no self-links; FK to both ends |
| `entry_anchor` | Link to a project file + SHA-256 | relative POSIX path, no `..`, no drive or absolute paths; hash is 64 lowercase hex |
| `entry_revision` | Full JSON snapshot per version | JSON valid; **append-only** (triggers) |
| `event_log` | Audit trail of writes | **append-only** (triggers) |
| `entry_fts` | FTS5 external-content index | synced by triggers; keyed by `entry.seq` |

**Kinds:** requirement, decision, task, bug, rule (security and development rules,
distinguished by `category`), dependency, status, handoff, note.
The project description lives in `project.description`.

**Allowed status per kind** (enforced in the service layer from M1):

| Kind | Statuses |
|---|---|
| task | open, in_progress, blocked, done, wontfix, archived |
| bug | open, in_progress, done, wontfix, archived |
| decision | proposed, accepted, superseded, deprecated, archived |
| requirement, rule, dependency | active, deprecated, superseded, archived |
| status, handoff, note | active, archived |

**Timestamps:** UTC, ISO-8601 with `Z`. **IDs:** UUIDv4 strings.

## 4. Key flows

**Write (M1):** validate input (types, sizes, kind/status pair) → begin transaction →
insert/update `entry` → append `entry_revision` → append `event_log` → commit. On any
error: roll back and return a non-zero exit code / MCP error. No background queue (ADR-0007).

**Search (M1):** FTS5 `MATCH` with user input passed as a bound parameter and quoted as
an FTS phrase (no raw FTS syntax from users unless `--raw`). LIKE fallback with escaped
wildcards when FTS5 is missing.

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
- All file paths derived from user input go through one validation function (M1) that
  rejects absolute paths, `..`, drive letters, reserved Windows names and symlink escapes.
- Size limits: title 200, body 64 KiB, tag 50, tags per entry 32, import file 50 MiB.
- No network access in the core. Enforced in CI by a test that blocks sockets (M1).
- Stored content is data, never instructions (ADR-0008).
