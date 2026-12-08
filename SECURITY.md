# Security policy

## Supported versions

The project is in early development (M0) and has **no supported release yet**.

## Reporting a vulnerability

Please use GitHub private vulnerability reporting for this repository if it is enabled.
Otherwise open an issue that only asks for a private contact channel, without technical
details. Do not include real personal data, credentials or private project content in any
report. We aim to acknowledge reports within 7 days (best effort, volunteer project).

## Security design

The design and its limits are documented in [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md).
Key principles:

- Local-first: the core makes no network connections and needs no account or API key.
- One database file per project (project isolation).
- Parameterized SQL only; strict validation of every path derived from input.
- Input size limits enforced in the database and in the application.
- Stored content is **untrusted data**: it is never executed and is marked as data when
  handed to AI models. Prompt injection can be reduced, not fully prevented.
- MCP access is read-only by default; writes need explicit per-project permission.
- Restores validate SHA-256 manifests before writing anything.

## For users

- Do not store secrets (passwords, tokens, keys) in memory entries.
- Memory databases live outside your repository by default. Do not commit them.
- Use full-disk encryption if your project notes are sensitive. Encryption at rest is not
  part of the core yet.
