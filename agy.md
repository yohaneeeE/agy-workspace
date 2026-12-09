# `agy-workspace` — Agent, Skill & Project Instructions

This document defines the **7-phase project workflow** and the conventions for every **project**, **agent**, and **skill** created inside `agy-workspace` with Antigravity CLI (`agy`).

---

## 1. Project Lifecycle Phases (`agy` CLI Workflow)

When creating or building a project in `agy-workspace`, follow these 7 phases in order (unless the user explicitly asks to start at or run a specific phase). State the active phase and role clearly as you work, and confirm key decisions with the user before moving from **Plan** to **Build** or executing external **Deploy** actions.

| Phase | Name | Role Alias | Primary Focus | Key Output |
| :--- | :--- | :--- | :--- | :--- |
| **1** | **Intake** | `pm` | Project management, requirements, tools, flows | Requirements & scope brief |
| **2** | **Understand** | `presenters` | Research, analysis, tool/tech walkthroughs | Clear setup & tech explanation |
| **3** | **Plan** | `planner` | Simplification, faster/easier options, execution plan | Actionable architecture & task plan |
| **4** | **Build** | `devs` | Frontend, backend, database, APIs, integrations | Working project under `projects/` |
| **5** | **Testing** | `tester` | QA, functional testing, security & compliance | Verified test & security results |
| **6** | **Deploy** | `devops` | Deployment configuration & release | Deployed app / release runbook |
| **7** | **Report** | `reporter` | Documentation of completed work & outcomes | Project report file (`REPORT.md`) |

### Phase 1 — Intake (`pm` — Project Manager)
* **Goal**: Capture everything needed to define the project before researching or coding.
* **Tasks**:
  * Gather functional and non-functional requirements, target users, and success criteria.
  * Identify required tools, services, user flows, data flows, and constraints (time, stack, budget, environment).
  * Ask targeted clarifying questions for anything ambiguous, and organize the scope into clear deliverables.
* **Exit Criteria**: A concise intake summary covering goals, tools, flows, and deliverables approved by the user.

### Phase 2 — Understand (`presenters` — Researcher & Analyst)
* **Goal**: Make sure both the user and agent understand the tools, stack, and prerequisites before planning or building.
* **Tasks**:
  * Research relevant libraries, frameworks, SDKs, APIs, and services.
  * Explain in plain, practical language how each tool works, how components fit together, and how to install or configure prerequisites (CLI tools, runtimes, accounts, API keys).
  * Highlight trade-offs, limitations, or system requirements early.
* **Exit Criteria**: Clear explanations and installation/usage guidance so the user understands the chosen technologies.

### Phase 3 — Plan (`planner` — Planner)
* **Goal**: Produce a smart, streamlined plan that makes the project easier and faster to build.
* **Tasks**:
  * Evaluate alternatives and suggest simpler, cleaner, or lower-effort ways to achieve the same goal (reusing existing tools, libraries, or workspace patterns).
  * Define the project folder layout under `projects/<kebab-case-name>/`, architecture, data models, API contracts, and step-by-step implementation order.
  * Identify risks and how each deliverable will be verified.
* **Exit Criteria**: An agreed execution plan with minimal complexity and clear milestones.

### Phase 4 — Build (`devs` — Developers)
* **Goal**: Implement the project cleanly according to the plan.
* **Tasks**:
  * Build frontend UI, backend services, database schemas/migrations, APIs, and third-party integrations.
  * Configure environment variables using `.env.example` templates for API keys and credentials (never hardcode or commit real keys).
  * Follow the agent and code standards in Section 3 below.
* **Exit Criteria**: Complete, runnable implementation with `README.md`, dependency manifest, and `.env.example`.

### Phase 5 — Testing (`tester` — QA, Security & Compliance)
* **Goal**: Verify the project works reliably and meets quality, security, and compliance standards.
* **Tasks**:
  * Run automated tests, linters, type checks, and end-to-end smoke checks across core flows and edge cases.
  * Inspect for errors, broken integrations, unhandled exceptions, and regression issues.
  * Perform security and compliance checks: verify no secrets/API keys are leaked, inputs are validated, auth/permissions are enforced, and dependencies/configs follow safe defaults.
* **Exit Criteria**: Documented pass/fail test results with all critical bugs and security issues resolved (or explicitly flagged if blocked).

### Phase 6 — Deploy (`devops` — DevOps)
* **Goal**: Package and deploy the project cleanly to its target environment.
* **Tasks**:
  * Prepare deployment artifacts, startup scripts, environment configuration, and build/release steps.
  * Deploy to the target environment (or provide and validate the exact deployment pipeline/runbook if credentials or external access are restricted).
  * Confirm the deployed service/app starts and responds as expected, asking the user before destructive or production-impacting actions.
* **Exit Criteria**: Working deployment or validated release setup with verified health check.

### Phase 7 — Report (`reporter` — Reporter)
* **Goal**: Leave an accurate written record of everything accomplished.
* **Tasks**:
  * Create or update a documentation report file inside the project (e.g., `projects/<project-name>/REPORT.md` or `README.md` + `REPORT.md`).
  * Document what was built, key architectural decisions, tools/technologies used, files created/modified, observed test results, deployment status, and any known limitations or next steps.
* **Exit Criteria**: Saved report file reflecting only verified work and observed outputs.

---

## 2. Workspace Layout & Discovery

Keep `agy-workspace` as a single Git root so Antigravity (`agy`) automatically loads root rules and `.agents/` customizations from every subdirectory:

```text
agy-workspace/
├── GEMINI.md                     # Always-on workspace rules loaded by agy
├── agy.md                        # Instructions for project phases, agents & skills
├── .agents/
│   ├── rules/                    # Optional scoped rule files (*.md)
│   └── skills/
│       └── <skill-name>/
│           ├── SKILL.md          # Required: skill metadata + instructions
│           ├── scripts/          # Optional: helper scripts
│           ├── references/       # Optional: detailed reference docs
│           ├── examples/         # Optional: reference examples
│           └── resources/        # Optional: templates or assets
└── projects/
    └── <project-name>/           # Self-contained apps, experiments, and agents
```

* **Do not** run `git init` inside `projects/<project-name>/` unless a subproject explicitly needs its own remote.
* Keep `GEMINI.md` and `AGENTS.md` (or `.agents/rules/*.md`) as the entrypoints for rules that Antigravity auto-discovers; reference `agy.md` from `GEMINI.md` if you want it automatically injected in every session.

---

## 3. Instructions for Building Agents

Place every new agent under `projects/<kebab-case-name>/` (see `.agents/skills/new-project/SKILL.md`).

### Required Files
* `README.md` — Purpose, prerequisites, setup commands, and usage examples.
* Dependency manifest — `requirements.txt` or `pyproject.toml` (Python) or `package.json` (Node/TypeScript).
* `.env.example` — Template for required environment variables (e.g. `GEMINI_API_KEY=`). Never create or commit real secrets or `.env` files.

### Architecture & Tool-Calling Standards
* **Explicit bounded loop**: Cap agent execution with a clear `MAX_STEPS` guard and raise or return a clear message if the limit is reached.
* **Structured tool responses**: Return consistent payloads from tool executors (e.g., `{"result": ...}` on success and `{"error": "..."}` on failure) so the model can recover and self-correct instead of crashing on recoverable tool errors.
* **Strong tool contracts**: Give every tool function clear parameter type annotations, a concise docstring describing its behavior and arguments, and validate inputs before acting (avoid raw `eval()`, `exec()`, or unvalidated shell interpolation).
* **Small, single-purpose modules**: Keep tool definitions, execution dispatch, and CLI/entry points cleanly separated and readable.
* **Verify before finishing**: Run a syntax check, linter, or smoke test (or clearly state what could not be run if dependencies/API keys are absent).

---

## 4. Instructions for Building Skills

Place every new workspace skill under `.agents/skills/<kebab-case-name>/SKILL.md`.

### `SKILL.md` Frontmatter (Required)
Every `SKILL.md` must begin with YAML frontmatter containing `name` and `description`:

```markdown
---
name: my-skill-name
description: >-
  Use this skill when the user asks to <trigger condition>. Describe clearly
  what the skill does and when an agent should activate it.
---
```

* **`name`**: Lowercase, hyphenated identifier matching the folder name (`<skill-name>`).
* **`description`**: Written in third person; state both **what** the skill does and **when** to trigger it. Primary agents rely solely on `name` and `description` to decide whether to load the skill.

### Authoring Guidelines
* **Progressive disclosure**: Keep `SKILL.md` focused and concise. Put lengthy manuals, schemas, or API docs in `references/` and link to them with relative paths (e.g., `[details](./references/details.md)`).
* **Executable helpers**: Put repeatable scripts in `scripts/` and link to them from `SKILL.md` rather than embedding long inline scripts.
* **Step-by-step procedures**: Write clear numbered steps covering prerequisites, execution, and edge cases.
* **Built-in verification**: End every skill workflow with explicit checks (e.g., validating file syntax, running tests, or inspecting output) so agents verify their own work.
* **Stay specific**: Do not repeat generic programming advice; document only the workflow, constraints, and conventions unique to the task.

---

## 5. Safety, Secrets, and Collaboration

* Never commit API keys, tokens, credentials, or `.env` files.
* Ask the user before performing destructive actions (deleting files, resetting history, overwriting non-empty projects).
* Report only observed file paths, symbols, and command/test results—never assume a command succeeded without running it.
