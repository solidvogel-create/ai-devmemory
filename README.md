# AI DevMemory

Local-first, model-independent project memory for AI-assisted software development.

**Status: M1 (functional core), pre-alpha. No release yet.** The command-line tool can
create projects, store, change, search, export and import typed entries, and check the
health of a project. Sessions, context packs and the MCP adapter follow in M2 and M3.
See [project status](docs/PROJECT_STATUS.md).

## Why

AI coding assistants lose project context between sessions, machines and models. Built-in
memories are tied to one tool. Many memory add-ons need an LLM, an account or a cloud
service just to *save* something, and stop working when that dependency fails.

AI DevMemory is designed to be the opposite:

- **Structured:** decisions, tasks, bugs, rules, requirements, dependencies and handoffs
  as typed records with status and history, not free-text notes.
- **Independent:** no network, no account, no model and no paid API needed to write or read.
- **Transparent:** every context pack lists what was included, what was left out, and why.
- **Fail-loud:** health checks make a stalled memory visible instead of failing silently.
- **Portable and verifiable:** exports readable without the tool; SHA-256-checked backups.
- **Cross-tool:** one store for Claude Code, Codex, Gemini CLI, Cursor/Grok Build, Ollama
  and other MCP clients.

How this differs from existing tools, including where they are ahead, is documented
honestly in the [competitive analysis](docs/COMPETITIVE_ANALYSIS.md).

## Try it (developers)

```
git clone https://github.com/solidvogel-create/ai-devmemory.git
cd ai-devmemory
python -m venv .venv
# Windows: .venv\Scripts\activate   ·   Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"
ai-devmemory env      # checks Python and SQLite capabilities
pytest
```

## Usage (M1)

```
ai-devmemory init demo --name "Demo project"
ai-devmemory add decision "Use SQLite" --body "One file per project" --tag storage -p demo
ai-devmemory add task "Write parser tests" --priority 1 -p demo
ai-devmemory list -p demo
ai-devmemory update 3f2a9c1e --status accepted --note "agreed in review" -p demo
ai-devmemory search sqlite -p demo
ai-devmemory export -p demo --format markdown --output demo.md
ai-devmemory export -p demo --output demo.json
ai-devmemory import demo.json --as demo-copy
ai-devmemory doctor -p demo --max-age-hours 48
```

- **Kinds:** requirement, decision, task, bug, rule, dependency, status, handoff, note.
  Each kind has its own statuses; `add` prints the id of the new entry.
- **Ids:** every command accepts the full id or a unique prefix of at least 8 characters.
- **Project:** `-p SLUG` or the environment variable `AI_DEVMEMORY_PROJECT`.
- **Data location:** `AI_DEVMEMORY_HOME`, otherwise the per-user data directory of the
  operating system, in `projects/<slug>/memory.db`.
- **Nothing is deleted:** `delete` hides an entry and `restore` brings it back; every
  change is kept in the history; `init --force` and `import` never overwrite data.
- **Scripts:** `--json` prints machine-readable output; exit codes are listed in the
  [architecture document](docs/ARCHITECTURE.md#7-command-line-interface-m1).
- `ai-devmemory <command> --help` shows all options.

## Documentation

| Topic | Document |
|---|---|
| Plan | [ROADMAP.md](ROADMAP.md) · [Acceptance criteria](docs/ACCEPTANCE_CRITERIA.md) |
| Design | [Architecture](docs/ARCHITECTURE.md) · [Decisions (ADRs)](docs/DECISIONS.md) |
| Security | [SECURITY.md](SECURITY.md) · [Threat model](docs/THREAT_MODEL.md) |
| Quality | [Test strategy](docs/TEST_STRATEGY.md) · [Test report](docs/TEST_REPORT.md) |
| Status | [Project status](docs/PROJECT_STATUS.md) · [Open issues](docs/OPEN_ISSUES.md) · [Changelog](CHANGELOG.md) |
| Contributing | [CONTRIBUTING.md](CONTRIBUTING.md) · [AGENTS.md](AGENTS.md) for AI agents |

## Privacy

The core is local-first with no telemetry, no cloud service and no API key. Do not commit
private project records, memory databases or credentials. The repository contains
synthetic data only.

## License

[MIT](LICENSE).
