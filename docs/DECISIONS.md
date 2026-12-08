# Architecture Decision Records

Format: lightweight ADRs after Michael Nygard. Records are append-only: a decision is
changed by adding a new ADR that supersedes the old one, never by rewriting history.

Status values: `proposed` (agreed direction, not yet implemented or verified),
`accepted` (in effect), `deprecated`, `superseded by ADR-NNNN`.

| ADR | Title | Status | Date |
|-----|-------|--------|------|
| [0001](#adr-0001-python-311-as-implementation-language) | Python 3.11+ as implementation language | accepted | 2026-12-08 |
| [0002](#adr-0002-no-runtime-dependencies-in-the-core) | No runtime dependencies in the core | accepted | 2026-12-08 |
| [0003](#adr-0003-sqlite-with-fts5-and-a-like-fallback) | SQLite with FTS5 and a LIKE fallback | accepted | 2026-12-08 |
| [0004](#adr-0004-one-database-file-per-project) | One database file per project | accepted | 2026-12-08 |
| [0005](#adr-0005-typed-records-with-append-only-history) | Typed records with append-only history | accepted | 2026-12-08 |
| [0006](#adr-0006-deterministic-explainable-context-engine) | Deterministic, explainable context engine | proposed | 2026-12-08 |
| [0007](#adr-0007-fail-loud-health-reporting) | Fail-loud health reporting | proposed | 2026-12-08 |
| [0008](#adr-0008-stored-content-is-untrusted-data) | Stored content is untrusted data | accepted | 2026-12-08 |
| [0009](#adr-0009-mcp-as-optional-adapter-read-only-by-default) | MCP as optional adapter, read-only by default | proposed | 2026-12-08 |
| [0010](#adr-0010-verifiable-backups-and-tool-independent-exports) | Verifiable backups and tool-independent exports | proposed | 2026-12-08 |
| [0011](#adr-0011-clean-room-policy-towards-competitors) | Clean-room policy towards competitors | accepted | 2026-12-08 |
| [0012](#adr-0012-english-first-documentation-german-at-m6) | English-first documentation, German at M6 | accepted | 2026-12-08 |
| [0013](#adr-0013-adrs-in-a-single-decisionsmd) | ADRs in a single DECISIONS.md | accepted | 2026-12-08 |
| [0014](#adr-0014-toolchain-setuptools-pytest-ruff-mypy-github-actions) | Toolchain: setuptools, pytest, Ruff, mypy, GitHub Actions | accepted | 2026-12-08 |

Deciders for all M0 records: project maintainer (solidvogel-create) with Claude Code as
AI assistant, under the M0 mandate to take reversible technical decisions autonomously.

---

## ADR-0001: Python 3.11+ as implementation language

**Date**: 2026-12-08 · **Status**: accepted

### Context
The tool must run on Windows, Linux and macOS, be easy to install for developers who
already use AI coding tools, and be hackable by contributors. The master brief prefers
Python ≥ 3.11.

### Decision
We implement AI DevMemory in Python, minimum version 3.11 (tested on 3.11–3.13).

### Alternatives Considered
- **Go**: single static binary, fast start. *Why not*: smaller contributor overlap with the
  Python-heavy AI tooling community; the MCP Python SDK is official and mature.
- **TypeScript/Node**: dominant for MCP servers. *Why not*: larger dependency trees
  (`node_modules`), contradicts the minimal-dependency goal.

### Consequences
- Positive: `tomllib`, `sqlite3`, `hashlib`, `argparse`, `json` in the stdlib; good typing.
- Negative: interpreter start-up (~50–100 ms) on every CLI/hook call.
- Risk: users without Python. Mitigation: `pipx`/`uv tool install` docs; standalone builds
  are an open question (OPEN_ISSUES OI-07).

---

## ADR-0002: No runtime dependencies in the core

**Date**: 2026-12-08 · **Status**: accepted

### Context
Every dependency is an attack surface, an install risk and a maintenance cost. The brief
requires avoiding unnecessary dependencies and paid APIs.

### Decision
The core package (storage, CLI, search, export, context, backup) uses the Python standard
library only. Integrations needing third-party code (MCP SDK) are optional extras.

### Alternatives Considered
- **Click/Typer for the CLI**: nicer UX. *Why not*: `argparse` is sufficient.
- **SQLAlchemy**: portable ORM. *Why not*: SQLite only; raw parameterized SQL is
  simpler to audit.
- **platformdirs**: data directory resolution. *Why not*: about 20 lines of code for three OSes.

### Consequences
- Positive: `pip install ai-devmemory` pulls nothing else; trivial supply-chain review.
- Negative: some helper code we write and test ourselves.
- Verified by test `test_core_has_no_runtime_dependencies`.

---

## ADR-0003: SQLite with FTS5 and a LIKE fallback

**Date**: 2026-12-08 · **Status**: accepted

### Context
We need transactional, local, single-file storage with full-text search, readable on any OS.

### Decision
SQLite via the stdlib `sqlite3` module. Full-text search uses an external-content FTS5
table kept in sync by triggers. If the bundled SQLite lacks FTS5, the application omits
the FTS block and uses `LIKE` search. `entry` has an explicit `seq INTEGER PRIMARY KEY`
so VACUUM cannot renumber the rowids the FTS index references.

### Alternatives Considered
- **Plain Markdown files only** (Basic Memory, memory banks). *Why not*: no transactions,
  no constraints, weak integrity guarantees. Markdown remains an *export* format.
- **Vector database / embeddings**. *Why not*: model downloads or paid APIs; non-deterministic
  ranking. May become an optional plugin (OPEN_ISSUES OI-05).
- **JSONL file** (MCP reference memory server). *Why not*: whole-file rewrites; no indexes.

### Consequences
- Positive: ACID, WAL, CHECK constraints and triggers enforce invariants in the database.
- Negative: binary file is not diff-friendly in Git → solved by exports (ADR-0010).
- Verified: FTS5 available in local SQLite 3.50.4; FTS sync survives VACUUM
  (`test_fts_survives_vacuum`).

---

## ADR-0004: One database file per project

**Date**: 2026-12-08 · **Status**: accepted

### Context
Project isolation is a security requirement: a client working on project A must not read
or modify project B, even through a bug in a query filter.

### Decision
Each project lives in its own SQLite file:
`<data-home>/projects/<slug>/memory.db`. The data home is `AI_DEVMEMORY_HOME` if set,
otherwise the OS data directory (`%LOCALAPPDATA%\ai-devmemory`,
`~/Library/Application Support/ai-devmemory`, `${XDG_DATA_HOME:-~/.local/share}/ai-devmemory`).
Slugs match `^[a-z0-9-]{1,64}$`, which makes path traversal through the slug impossible.
Databases are never stored inside the Git repository by default.

### Alternatives Considered
- **One shared DB with `project_id` filters**: easier cross-project search. *Why not*:
  isolation depends on every query being correct.
- **DB inside the repo (`.devmemory/`)**: travels with the code. *Why not*: binary merge
  conflicts, risk of committing private notes. Kept as an opt-in idea (OPEN_ISSUES OI-03).

### Consequences
- Positive: isolation by construction; backups and deletes are per project.
- Negative: cross-project search requires opening several files (explicit, opt-in).

---

## ADR-0005: Typed records with append-only history

**Date**: 2026-12-08 · **Status**: accepted

### Context
Most competitors store free-text "observations" or notes. Engineering knowledge has
structure: decisions get superseded, tasks get done, bugs get fixed, rules stay in force.

### Decision
One `entry` table with a closed `kind` vocabulary: requirement, decision, task, bug, rule,
dependency, status, handoff, note. Lifecycle via `status`, typed links (`supersedes`,
`blocks`, `fixes`, …), tags, priority, pin flag, `verified_at`/`review_after` for staleness,
code anchors (path + SHA-256). Every change writes a full JSON snapshot to
`entry_revision`, which triggers make append-only. Deletes are soft.

### Alternatives Considered
- **One table per kind**: stronger typing. *Why not*: duplicates search/export logic.
- **Schemaless JSON documents**: flexible. *Why not*: no constraints in the DB.

### Consequences
- Positive: traceable history; "what was decided and why" is queryable.
- Negative: revision table grows; compaction policy is an open question (OI-04).

---

## ADR-0006: Deterministic, explainable context engine

**Date**: 2026-12-08 · **Status**: proposed (implementation M2)

### Context
Clients have limited context windows. Competitors select context with embeddings or LLM
summaries, which is hard to audit and fails when a model or login is unavailable.

### Decision
Context packs are built by a deterministic scoring function over typed records (kind
weight, priority, pinned, status, recency, staleness penalty, query match). Size is bounded
by a budget in estimated tokens (`ceil(chars / 4)`, documented as an estimate). Every pack
comes with a **manifest** listing each included and excluded entry with score and reason.
Same database state + same parameters → byte-identical output.

### Alternatives Considered
- **Embedding similarity**: better recall for paraphrases. *Why not as default*:
  non-deterministic across model versions; extra dependencies. Possible plugin later.
- **LLM summarisation**: compact. *Why not*: needs a model or API; loses provenance.

### Consequences
- Positive: testable (golden files), auditable, works offline and without any login.
- Negative: weaker semantic recall; the token estimate is approximate.

---

## ADR-0007: Fail-loud health reporting

**Date**: 2026-12-08 · **Status**: proposed (implementation M1/M2)

### Context
Observed on 2026-12-08: the claude-mem plugin silently stopped saving memories for more
than 24 h because its LLM observer lost the Claude Code login. Only a startup banner
revealed the problem. A memory tool that fails silently is worse than none, because users
believe information is being kept.

### Decision
- Writes are synchronous and either commit or return an error. No background queue
  holds unsaved data.
- `ai-devmemory doctor` reports schema, integrity check, last successful write
  (from `event_log`), and backup age.
- Each context pack starts with a one-line health header (entries, last write, stale count).
- The core needs no network, no account and no model to write or read.

### Alternatives Considered
- **Asynchronous capture with enrichment** (claude-mem model). *Why not*: creates the
  failure mode above. Optional enrichment may *add* to stored records, never gate capture.

### Consequences
- Positive: failures are visible at the point of use.
- Negative: no automatic summarisation of sessions; agents or hooks must write explicitly.

---

## ADR-0008: Stored content is untrusted data

**Date**: 2026-12-08 · **Status**: accepted

### Context
Memory content flows back into LLM prompts. Anything stored (by an agent, an import, a
compromised file) can contain prompt-injection text.

### Decision
Stored text is never executed or interpreted as instructions by AI DevMemory. Context
exports wrap content in clearly delimited data blocks with a fixed preamble stating that
it is project data, not instructions. No feature runs stored commands. Inputs are
size-limited at the DB layer (CHECK constraints) and in the application.

### Consequences
- Positive: limits injection blast radius; documented in THREAT_MODEL.md.
- Negative: delimiters reduce but cannot eliminate injection risk in the consuming model
  (documented limitation).

---

## ADR-0009: MCP as optional adapter, read-only by default

**Date**: 2026-12-08 · **Status**: proposed (implementation M3)

### Context
MCP is the common integration point for Claude Code, Codex, Gemini CLI, Cursor/Grok Build
and others. Write access by autonomous agents is a risk.

### Decision
The MCP server is an optional extra (`pip install ai-devmemory[mcp]`) built on the official
MCP Python SDK (license to be re-verified at M3). It is a thin adapter over the same
service layer as the CLI. It starts **read-only**; writes require an explicit per-project
configuration listing the permitted entry kinds. Every MCP write is logged with the client
name in `event_log`. Clients without MCP (e.g. Ollama prompts) use CLI exports.

### Consequences
- Positive: one code path; least privilege by default.
- Negative: extra setup step to enable writes (intended).

---

## ADR-0010: Verifiable backups and tool-independent exports

**Date**: 2026-12-08 · **Status**: proposed (implementation M1 export, M5 backup)

### Context
Users must be able to move memory between machines and recover it even if the tool is
broken or abandoned.

### Decision
- **Export**: JSON (versioned, `format_version`) and Markdown, human-readable without
  the tool.
- **Backup**: a directory or ZIP containing the JSON export, a SQLite copy made with the
  online backup API, and `manifest.json` with SHA-256 for every file, schema version and
  creation time.
- **Restore**: verify every hash and the schema version, then validate the content, before
  writing anything. Restore into a temporary file, run `PRAGMA integrity_check`, then
  atomically replace. Never overwrite without `--force`; always keep the previous DB.

### Consequences
- Positive: integrity is checkable with standard tools (`sha256sum`).
- Negative: SHA-256 detects corruption, not deliberate tampering by someone who can
  rewrite the manifest. Signing is an open question (OI-06).

---

## ADR-0011: Clean-room policy towards competitors

**Date**: 2026-12-08 · **Status**: accepted

### Decision
No source code is copied from other projects. Ideas and public interface conventions
(AGENTS.md, memory-bank file names) may be used. Projects under AGPL (Basic Memory),
GPL (Serena) or BSL (SAME) are studied only through their public documentation. Any
future reuse of permissively licensed code (MIT/Apache-2.0) requires a license check, a
pinned commit, attribution and an entry in this log.

---

## ADR-0012: English-first documentation, German at M6

**Date**: 2026-12-08 · **Status**: accepted

### Decision
Code, comments, commit messages and primary docs are English to reach the open-source
community. German translations of README and installation guide are delivered in M6.
Status reports to the maintainer may be German.

---

## ADR-0013: ADRs in a single DECISIONS.md

**Date**: 2026-12-08 · **Status**: accepted

### Decision
The brief mandates `docs/DECISIONS.md`. All ADRs live in this file with an index table,
instead of `docs/adr/NNNN-*.md`. If the file grows beyond about 30 ADRs, a later ADR may
split it.

---

## ADR-0014: Toolchain: setuptools, pytest, Ruff, mypy, GitHub Actions

**Date**: 2026-12-08 · **Status**: accepted

### Decision
`pyproject.toml` with the setuptools backend (no extra build tool required), `src/` layout,
pytest (+ pytest-cov), Ruff for lint and format (including the bandit-derived `S` rules),
mypy `--strict`, GitHub Actions matrix Windows/Linux/macOS × Python 3.11/3.12/3.13. Dev
tools are dev-extras only.

### Alternatives Considered
- **hatchling / uv / poetry**. *Why not*: an extra tool to learn; setuptools is enough.
  Contributors may still use `uv` (works with standard `pyproject.toml`).
