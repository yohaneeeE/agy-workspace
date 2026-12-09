# Starter AI Agent

A minimal, readable AI agent written in Python using the `google-genai` SDK with an explicit tool-calling loop.

## Prerequisites

- **Python 3.11+** (not yet installed on this machine if `python --version` fails — install from https://www.python.org/downloads/ or via `winget install Python.Python.3.12`)
- A Gemini API key set in `.env`

## Setup & Run

```powershell
cd "$HOME\OneDrive\Documents\agy-workspace\projects\starter-agent"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env and add your GEMINI_API_KEY
python agent.py "What time is it right now, and what is 42 * 19?"
```

## Extending with `agy`

Launch `agy` inside `agy-workspace` and ask it to add new tools (e.g., web search, file helpers, or database queries) to `agent.py`.
