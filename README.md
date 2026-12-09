# agy-workspace

Your dedicated Documents workspace configured for working with **Antigravity CLI (`agy`)**.

## How to Start

Open PowerShell in this folder and launch `agy`:

```powershell
cd "$HOME\OneDrive\Documents\agy-workspace"
agy
```

Because this folder is initialized as a Git repository and contains `GEMINI.md` and `.agents/`, `agy` automatically loads these workspace rules and skills from here and from any subfolder under `projects/`.

## Folder Structure

```text
agy-workspace/
├── GEMINI.md                     # Always-on workspace rules loaded by agy
├── .agents/
│   └── skills/
│       └── new-project/SKILL.md  # Skill for scaffolding new projects/agents
├── projects/
│   └── starter-agent/            # Minimal Python tool-calling AI agent
└── .gitignore
```
