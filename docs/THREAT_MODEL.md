# Threat model

**Status:** M0, 2026-12-08. Review at the end of M3 (MCP) and M5 (backup/restore).
Method: assets → trust boundaries → STRIDE threats → controls → verification.

## 1. Assets

| ID | Asset | Why it matters |
|---|---|---|
| A1 | Project memory database | Decisions, bugs and rules may describe internal systems |
| A2 | Backups and exports | Contain the full memory; travel between machines |
| A3 | Integrity of context packs | Wrong or injected context misleads AI agents |
| A4 | The user's file system | Path bugs could read or overwrite unrelated files |
| A5 | Availability of capture | Silent loss of memory (cf. claude-mem outage, ADR-0007) |

## 2. Actors and trust boundaries

| Actor | Trust |
|---|---|
| Local user at the CLI | Trusted; owns the data |
| AI agent via MCP or hooks | **Semi-trusted**: may be steered by prompt injection from code, web pages or memory content |
| Imported files and backups | **Untrusted** until validated |
| Stored memory content | **Untrusted data** (may contain injection text) |
| Other local users/processes | Out of scope beyond OS file permissions |

Boundaries: (B1) CLI/MCP input → service layer; (B2) import/restore file → service
layer; (B3) context pack → consuming LLM; (B4) service layer → file system.

## 3. Threats and controls

| ID | STRIDE | Threat | Control | Verified by |
|---|---|---|---|---|
| T1 | Tampering | SQL injection through titles, bodies, search terms | Parameterized queries only; FTS input quoted as phrase; no dynamic identifiers | `test_parameterized_query_treats_input_as_data` (M0); M1 fuzz tests |
| T2 | Tampering / Info disclosure | Path traversal via slug, anchor path, export target, backup archive member ("zip slip") | Slug regex; anchor CHECK constraints; central path validator; archive members validated before extraction | `test_invalid_project_slug_rejected`, `test_anchor_path_traversal_rejected` (M0); M1/M5 tests |
| T3 | Info disclosure | Agent of project A reads project B | One DB file per project (ADR-0004); MCP server bound to one project | M1/M3 tests |
| T4 | Elevation | Agent writes without permission | MCP read-only default; per-kind write allowlist; actor logged | M3 tests |
| T5 | Tampering | Prompt injection stored in memory and replayed into a model | Content treated as data; delimited data blocks + preamble; never executed; manifest shows source and author | M2 golden tests; documented limitation |
| T6 | Tampering / DoS | Oversized inputs (huge bodies, millions of tags, zip bombs) | DB CHECK limits; app limits; import size cap 50 MiB; uncompressed size cap | `test_size_limits_enforced` (M0); M5 tests |
| T7 | Tampering | Accidental overwrite of DB on restore/import | Validate first; temp file + integrity_check + atomic replace; `--force` required; previous DB kept | M5 tests |
| T8 | Tampering | Corrupted or modified backup | SHA-256 manifest verified before restore | M5 tests |
| T9 | Repudiation | Unclear who changed a decision | Append-only `entry_revision` and `event_log` with actor | `test_revision_history_is_append_only`, `test_event_log_is_append_only` (M0) |
| T10 | DoS (silent) | Capture stops without notice | Synchronous writes; `doctor`; health header with last-write age | M1/M2 tests |
| T11 | Info disclosure | Secrets pasted into memory and exported | Documentation; secret-pattern warning on write (M1, warn-only); exports are local files | M1 tests |
| T12 | Info disclosure | Private data or credentials committed to this repository | Hygiene test for secrets, e-mails, machine paths and DB files; synthetic fixtures only | `test_no_secrets_private_emails_or_machine_paths`, `test_no_database_files_tracked` (M0) |
| T13 | Supply chain | Compromised dependency | Zero runtime deps; dev deps only in CI; actions pinned (SHA pinning: OI-08) | `test_core_has_no_runtime_dependencies` (M0) |

## 4. Known limitations (accepted)

- **Prompt injection cannot be fully prevented.** Delimiters and preambles reduce risk;
  the consuming model may still follow injected text. Users should review what agents write.
- **SHA-256 detects corruption, not a malicious actor** who can also rewrite the manifest.
  Signatures are an open question (OI-06).
- **No encryption at rest** in the core. The DB inherits OS file permissions. Full-disk
  encryption is recommended. Optional encryption is an open question (OI-09).
- **Local malware** with the user's privileges is out of scope.

## 5. Security requirements (normative)

- SR-01 All SQL uses bound parameters; no string-formatted SQL with user data.
- SR-02 Every user-influenced path passes the central validator; tests cover `..`, absolute,
  drive-letter, UNC, reserved names and symlink escape.
- SR-03 Input limits are enforced in both DB constraints and the service layer.
- SR-04 The core performs no network I/O.
- SR-05 No stored content is ever executed, `eval`ed or passed to a shell.
- SR-06 MCP is read-only unless write is explicitly enabled per project and kind.
- SR-07 Restore and import validate completely before modifying anything; no silent overwrite.
- SR-08 History and audit tables are append-only.
- SR-09 Failures are reported (non-zero exit / MCP error); nothing is dropped silently.
- SR-10 The repository contains only synthetic data and no credentials.
