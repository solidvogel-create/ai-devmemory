# AI DevMemory

Local-first, model-independent project memory for AI-assisted software development.

**Status: M0 (foundation). No usable release yet.** The repository contains the design,
the tested draft data model and a package skeleton. See [project status](docs/PROJECT_STATUS.md).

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

## Try the M0 preview (developers)

```
git clone https://github.com/solidvogel-create/ai-devmemory.git
cd ai-devmemory
python -m venv .venv
# Windows: .venv\Scripts\activate   ·   Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"
ai-devmemory env      # checks Python and SQLite capabilities
pytest
```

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
