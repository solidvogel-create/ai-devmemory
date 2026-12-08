# Proposed architecture

Status: design draft.

A Python CLI and optional MCP adapter will share a service layer and a SQLite repository. Records will contain a stable ID, project ID, type, title, body and UTC timestamps. SQLite full-text search may be used when available, with a portable fallback. Exports will use versioned JSON and Markdown. The core will not contact external services or execute stored instructions. MCP writes will require explicit configuration. Project boundaries, parameterized queries, bounded input and backup validation are mandatory. Stored text is untrusted data, not executable instructions.
