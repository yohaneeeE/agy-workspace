---
name: new-project
description: >-
  Use this skill when the user asks to create, scaffold, or start a new project
  or AI agent inside agy-workspace.
---

# Scaffold a New Project in `agy-workspace`

Follow these steps whenever the user asks to create a new project or agent in this workspace:

1. **Confirm location**: Place the project under `projects/<kebab-case-name>/`. Do not run `git init` inside the subfolder unless explicitly requested, so the root `GEMINI.md` and `.agents/` remain active.
2. **Create baseline files**:
   - `README.md` with purpose, setup, and run instructions.
   - `.env.example` if the project uses API keys or secrets (never create or commit real secrets without user input).
   - Dependency manifest (`requirements.txt` / `pyproject.toml` for Python, or `package.json` for Node/TypeScript).
3. **Verify**: Check that the created files have valid syntax and run any available linter or smoke test before finishing.
