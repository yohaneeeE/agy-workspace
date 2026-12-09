# agy-workspace Rules

Everything inside this folder is developed with Antigravity (`agy`).

@[agy.md](./agy.md)

## Workspace Organization
- Place each standalone app, experiment, or agent under `projects/<project-name>/`.
- Keep each subproject self-contained with its own `README.md` and dependency file (`requirements.txt`, `pyproject.toml`, or `package.json`).
- Do **not** initialize nested `.git` repositories inside `projects/` unless a subproject needs its own remote; keeping this folder as the single Git root ensures `agy` automatically loads these rules and `.agents/` customizations from every subdirectory.

## Working Practices
- Never commit API keys, tokens, or `.env` files. Always provide a `.env.example` template instead.
- Explain changes concisely, verify commands or tests before reporting success, and ask before performing destructive actions.
- Prefer small, single-purpose files and clear error handling in agent tools so models can self-correct when a tool fails.
