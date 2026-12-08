# Competitive analysis

**Research date:** 2026-12-08 · **Method:** web research against primary sources (GitHub
READMEs and LICENSE files, PyPI, official docs), carried out by an AI research agent and
spot-checked. Star counts and download numbers are deliberately omitted: they were not
reliably verifiable and are not a quality signal.

**Verification levels used below:**
- **P**: read on a primary source (repo, LICENSE, official docs) during research.
- **S**: secondary source only (review sites, registries, forum posts).
- **X**: independently re-checked by a second search during M0.
- **n/v**: not verified; treat as unknown.

The landscape changes monthly. Re-run this analysis before M3 and before M6
(OPEN_ISSUES OI-01).

## 1. Landscape

| Tool | License | Storage | LLM/embeddings needed to **write**? | MCP | Key idea | Level |
|---|---|---|---|---|---|---|
| claude-mem | Apache-2.0 since v13 (earlier AGPL-3.0) | Local SQLite + FTS5, Chroma | **Yes**: observer LLM (Claude login/API key, Gemini, OpenRouter, hosted trial) | yes | Automatic capture through hooks; LLM-compressed observations | P (license history S) |
| Basic Memory | **AGPL-3.0-or-later** | Markdown files + SQLite index | No | yes | Humans and agents edit the same Markdown; Obsidian-compatible graph | P |
| mem0 / OpenMemory | Apache-2.0 | Vector store | **Yes**: LLM + embeddings (OpenAI default) | via plugins; OpenMemory reportedly deprecated | LLM fact extraction | P / S |
| Graphiti (Zep) | Apache-2.0 | Graph DB (Neo4j, FalkorDB, …) | **Yes**: LLM + embedder | yes | Bi-temporal facts with automatic invalidation | P |
| Letta (formerly MemGPT) | Apache-2.0 | Server DB / cloud | Yes (agent runtime) | n/v | Stateful agents editing their own memory | P |
| MCP reference "memory" server | MIT (moving to Apache-2.0) | One JSONL file | No | yes | Minimal knowledge graph | P |
| Serena | **GPL-3.0-or-later** | `.serena/` memories | No (client writes) | yes | LSP code navigation; memory is secondary | P |
| Cognee | Apache-2.0 | Graph + vector stores | No for local ingestion (local models) | yes | Knowledge graph built by small local models | P |
| Supermemory | MIT | Hosted API or local mode | Yes (hosted or Ollama) | yes | Memory + RAG + connectors | P |
| Pieces LTM | Proprietary | On-device | On-device ML | yes | Passive workflow capture | P |
| memory-bank-mcp / Cline Memory Bank | MIT / convention | Markdown files | No | yes / n/a | Fixed file set (projectbrief, activeContext, progress) | P |
| Claude Code native memory | Proprietary feature | CLAUDE.md, auto memory files | Written by Claude (needs a working session) | n/a | Built into the client; Claude-only | P |
| Codex Memories | Proprietary feature | `~/.codex/memories_v2/` | LLM-generated | n/a | Built into the client; Codex-only; off by default | P |
| AGENTS.md | Open convention | Markdown in repo | No | n/a | Cross-tool instruction file (~20 agents) | P |
| **handoff-mcp** | MIT | Git-backed vault | No (optional embeddings/LLM) | yes | Deterministic, token-budgeted brief; decision supersession | P, X (existence, MIT, hashing backend); "deterministic/budget" claims P only |
| **SAME** (sgx-labs) | **BSL 1.1** → Apache-2.0 on 2030-02-02 | SQLite FTS5 + sqlite-vec, Markdown notes | No | yes | Provenance with SHA-256 of source files, **stale detection**, trust states | P, X |
| passoff | MIT | SQLite + FTS5 | No | yes | Cross-agent handoffs with lineage | P (alpha) |
| Context7 | MIT client, private backend | Hosted | Hosted service | yes | Library docs: **not project memory**, out of scope | P |

Reported market change (S, not re-verified): Cursor was acquired and renamed "Grok Build"
in 2026, and its "Memories" feature was removed in favour of Rules. Integration docs must
name clients by their current product names at M3.

## 2. Use case: the claude-mem outage of 2026-12-07/08

**What happened (observed on the maintainer's machine):** claude-mem reported that it
"can't save memories right now", because its observer could not read the expired Claude
Code login (`loginEnded=tokens cleared`). Capture had been stopped for about 24 h. Only a
banner at session start made it visible.

**Why (P/S, from the claude-mem repo and generated docs):** capture passes tool activity to
an observer LLM that writes the observations. Without a valid login or key, observation
generation pauses. A public issue (#1826) predicted silent failure on this auth path.
Reading old memories (FTS5) still works.

**Lessons that become requirements:**

| Requirement | AI DevMemory answer | ADR |
|---|---|---|
| Local data storage | SQLite file per project in the user's data dir | 0003, 0004 |
| No external login for write or read | Core uses no network, no account, no model | 0002, 0007 |
| Offline capability | All core functions offline; tested without network in CI (M1 AC) | 0007 |
| Durable availability | Synchronous commits; no in-memory queue of unsaved data | 0007 |
| No silent failure | `doctor`, health header in every context pack, last-write age | 0007 |
| Readable without the tool | JSON and Markdown exports; SQLite readable with any client | 0010 |

### Resilience matrix

| Tool | Write deps | Read deps | Offline | If vendor/auth fails | Readable without tool |
|---|---|---|---|---|---|
| claude-mem | LLM + login/key | none (FTS5) | read yes, write only with a local model | **capture stops** | SQLite, LLM-written text |
| mem0 / Graphiti / Letta / Supermemory (hosted) | LLM + embeddings | embeddings | only with local models | writes fail | no (vector/graph DB) |
| Codex Memories | LLM | none | files yes | generation stops | likely yes |
| Claude Code auto memory | a working Claude session | none | files yes | writing stops | yes (Markdown) |
| Basic Memory, memory banks, MCP memory | none | none | yes | unaffected | yes |
| handoff-mcp, SAME, passoff | none | none | yes | unaffected | partly |
| **AI DevMemory (planned)** | **none** | **none** | **yes** | **unaffected; failures reported** | **yes (JSON/MD export)** |

**Critical reading:** being LLM-free on the write path is necessary but **not unique**.
Basic Memory, memory banks, handoff-mcp, SAME and passoff share it.

## 3. Where competitors already cover our plans (no USP)

- Local SQLite + FTS, no API keys: SAME, passoff, claude-mem storage, Basic Memory index.
- Handoffs between sessions/agents: passoff, handoff-mcp, SAME.
- Stale detection via file hashes: **SAME** (BSL, cannot reuse code). We implement the idea
  independently as a parity feature, not a USP.
- Markdown/Obsidian: Basic Memory (AGPL).
- Token-budgeted deterministic brief: handoff-mcp (claim P only).

We do **not** aim to rebuild any of these. Our value must come from the combination
below, and each claim must be backed by a test or acceptance criterion.

## 4. Unique value proposition (hypotheses to prove)

| # | Claim | Closest competitor gap | Proof (acceptance criterion) |
|---|---|---|---|
| U1 | **Typed engineering records with lifecycle**: decisions, tasks, bugs, rules, requirements, dependencies as first-class records with status, supersession and links | Others store free-text notes/observations; bugs and rules are not first-class anywhere we found | AC-M1-02, AC-M2-03 |
| U2 | **Transparent context selection**: every pack has a manifest of included and excluded entries with score and reason; byte-identical for the same input | Competitors rank opaquely (embeddings/LLM); handoff-mcp says "explainable", but we found no per-item audit output | AC-M2-05, AC-M2-06 |
| U3 | **Fail-loud operation**: no async capture queue; `doctor` and health headers expose stale or failed writes | No competitor documents protection against silent capture failure | AC-M1-07, AC-M2-07 |
| U4 | **Verifiable portability**: SHA-256-manifest backups, validate-before-restore, atomic replace, plus exports readable without the tool | No competitor page mentions checksummed backups | AC-M5-01…05 |
| U5 | **One store, many renderers**: the same pack as an AGENTS.md/CLAUDE.md/GEMINI.md section, an MCP resource, or a plain prompt for Ollama and other non-MCP models | Competitors target MCP clients or ship per-tool plugins | AC-M3-04 |
| U6 | **Zero runtime dependencies, MIT**: auditable supply chain, permissive license | SAME is BSL, Basic Memory AGPL, Serena GPL | AC-M0-05 (test exists) |
| U7 | **Security posture**: read-only MCP by default, per-kind write allowlist, stored content marked as untrusted data | Mostly undocumented elsewhere | AC-M3-02, THREAT_MODEL |

**Honest risks to the value proposition**
- A crowded space with many small SQLite MCP memories; discoverability will be hard.
- Native memory in Claude Code and Codex weakens the "the agent forgets" pitch. Our
  answer is to be *cross-tool, structured and reviewable*, and to complement native memory,
  not replace it.
- Without an LLM, capture depends on agents calling the tools or on hooks. Mitigation:
  M3 adds CLI-based hooks that log without any model.

## 5. License compatibility (for an MIT project)

| License | Projects | Code reuse allowed? |
|---|---|---|
| MIT | MCP memory (older parts), memory-bank-mcp, passoff, handoff-mcp, Supermemory | Yes, with copyright notice |
| Apache-2.0 | claude-mem ≥ v13, mem0, Graphiti, Letta, Cognee | Yes, with NOTICE + change marking; check the exact commit |
| AGPL-3.0 / GPL-3.0 | Basic Memory, Serena, claude-mem < v13 | **No** (copyleft) |
| BSL 1.1 | SAME | **No** until the 2030 change date |
| Proprietary | Pieces, Context7 backend, native client memories | No |

Policy: ADR-0011, clean room. **No third-party code was used in M0.**

## 6. Sources

- https://github.com/thedotmack/claude-mem · /blob/main/LICENSE · /blob/main/docs/license.md · /issues/1826
- https://newreleases.io/project/github/thedotmack/claude-mem/release/v13.0.0 (S)
- https://www.greptile.com/grepository/thedotmack/claude-mem/docs/observation-generation-and-provider-runtime (S)
- https://github.com/basicmachines-co/basic-memory · https://pypi.org/project/basic-memory/
- https://github.com/mem0ai/mem0 · https://github.com/mem0ai/mem0-mcp · https://chatforest.com/reviews/mem0-mcp-server/ (S)
- https://github.com/getzep/graphiti · https://help.getzep.com/ce-deprecation-notice
- https://github.com/letta-ai/letta
- https://github.com/modelcontextprotocol/servers/tree/main/src/memory
- https://github.com/oraios/serena
- https://github.com/upstash/context7
- https://github.com/topoteretes/cognee
- https://github.com/supermemoryai/supermemory
- https://docs.pieces.app/products/desktop/long-term-memory
- https://github.com/alioshr/memory-bank-mcp · https://docs.cline.bot/prompting/cline-memory-bank
- https://code.claude.com/docs/en/memory
- https://developers.openai.com/codex/memories
- https://agents.md/
- https://pypi.org/project/handoff-mcp/ · https://github.com/kirill-sviridov/handoff-mcp · https://glama.ai/mcp/servers/kirill-sviridov/handoff-mcp (X) · https://socket.dev/pypi/package/handoff-mcp (X)
- https://github.com/sgx-labs/statelessagent · https://mcpservers.org/zh-TW/servers/sgx-labs/statelessagent (X)
- https://github.com/TheMrGU/passoff
- https://docs.grok.com/build/agents-window/rules · https://forum.cursor.com/t/custom-modes-and-memories-gone-in-2-1/143744 (S) · https://thenewstack.io/spacex-cursor-grok-build/ (S)
