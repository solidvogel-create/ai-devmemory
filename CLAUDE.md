# CLAUDE.md

The shared agent instructions live in AGENTS.md and apply in full:

@AGENTS.md

## Claude Code specifics

- Use the project virtual environment: `.venv/Scripts/python` (Windows) or
  `.venv/bin/python` (Linux/macOS).
- On Windows keep the checkout at a short path; Git needs `core.longpaths=true` in deep
  directories.
- Before ending a session, update `docs/PROJECT_STATUS.md` with what was done and what is
  next, so the following session (any model or tool) can resume.
