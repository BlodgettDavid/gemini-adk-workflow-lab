# Gemini ADK Workflow Lab

A portable, local-first multi-agent workflow built with the Google Agent Development Kit (ADK) implementing an Orchestrator–Specialist pattern for CS and software engineering request triage.

## Architecture

- **Root Orchestrator (`triage_coordinator`):** Classifies incoming prompts using `classify_request_priority` and routes requests by category and urgency (`debugging`, `setup`, `concept`).
- **Specialist Agents (`agents/triage_agent/sub_agents.py`):**
  - `debugging_agent` (high urgency): Root-cause analysis, minimal fixes, and diagnostic checklists via `build_diagnostic_checklist(category="debugging")`.
  - `setup_agent` (medium urgency): Environment, tooling, and Windows/venv troubleshooting with `build_diagnostic_checklist(category="setup")`.
  - `concept_agent` (low urgency): Conceptual explanations, trade-offs, and concise code examples with `build_diagnostic_checklist(category="concept")`.
- **Structured Outputs & Multi-Turn State (`agents/triage_agent/schemas.py`, `agents/triage_agent/tools.py`, `agents/triage_agent/sub_agents.py`):**
  - **Structured Response Schema:** Defines `SpecialistResponse` (`category`, `urgency`, `summary`, `checklist_steps`, `code_example`) in `schemas.py` and binds specialist sub-agents with `output_key="specialist_response"`.
  - **Stateful Triage & Session Persistence:** `classify_request_priority` and `build_diagnostic_checklist` accept `ToolContext` to track `last_category`, `last_urgency`, `last_signals`, `triage_history`, `last_checklist_category`, and `last_checklist_steps` across turns with `InMemorySessionService` / `Runner`.
- **Refinements & App Context Caching (`agents/triage_agent/agent.py`, `agents/triage_agent/tools.py`):**
  - **Checklist Deduplication:** `build_diagnostic_checklist` serves as the single source of deterministic checklist steps, paired with `CHECKLIST_RULE` so specialists do not repeat identical checklist items in prose.
  - **Code & Command Formatting:** `FORMATTING_RULE` instructs specialist agents to preserve multi-line indentation and line breaks inside fenced Markdown code blocks (` ```python `, ` ```cmd `, etc.).
  - **App & Context Caching:** Wraps `root_agent` in an ADK `App(name="triage_agent", ...)` configured with `ContextCacheConfig(min_tokens=2048, ttl_seconds=600, cache_intervals=5)` to reduce redundant prompt/instruction overhead on multi-turn/agent-transfer flows while avoiding cache overhead on short triage turns (note: `ContextCacheConfig` is experimental in ADK).

## Prerequisites

- Python 3.11+
- A Google AI Studio API key (`GOOGLE_API_KEY`)

## Local Setup

1. Create and activate a virtual environment:
  - Windows `cmd.exe`:
     ```cmd
     python -m venv .venv
     .venv\Scripts\activate.bat
     pip install -r requirements.txt
     ```
  - PowerShell:
     ```powershell
     python -m venv .venv
     .\.venv\Scripts\Activate.ps1
     pip install -r requirements.txt
     ```

2. Create your local environment file from the template (`.env` is gitignored; ensure `.gitignore` has no UTF-8 BOM):
   ```cmd
   copy agents\triage_agent\.env.example agents\triage_agent\.env
   ```

3. Configure `GOOGLE_GENAI_USE_ENTERPRISE`, `GOOGLE_API_KEY`, and `GEMINI_MODEL` in `.env` (see **Model Configuration** below).

### Model Configuration

Iteration 2 standardizes on `gemini-3.5-flash-lite` in `.env`:

```env
GOOGLE_GENAI_USE_ENTERPRISE=0
GOOGLE_API_KEY=your-google-ai-studio-api-key
GEMINI_MODEL=gemini-3.5-flash-lite
# GEMINI_MODEL=gemini-3.8-flash
# GEMINI_MODEL=gemini-3.5-flash
```

- **Why `gemini-3.5-flash-lite` is the default:** It provides fast response times and low per-token cost for routine agentic workflows, routing/triage checks, and repeated smoke testing without paying heavier capability costs on every run.
- **Why `gemini-3.8-flash` is commented out:** `gemini-3.8-flash` offers higher capability for complex reasoning, coding, and multi-step agent loops at higher token cost; uncomment it temporarily when you want a heavier spot-check.
- **Why `gemini-3.5-flash` is commented out:** Kept as an inactive fallback/reference option in `.env` rather than the active default.

## Running & Testing

From the repository root with `.venv` active:

- **Interactive CLI (in-memory session):**
  ```cmd
  adk run --in_memory agents/triage_agent
  ```
- **Web UI & Event Trace (`http://127.0.0.1:8000`):**
  ```cmd
  adk web agents
  ```
  Use this when you want full event timelines, tool payloads, or session state traces. On Windows, ADK automatically forces `--no-reload` so subprocess/tool execution works cleanly.
- **Unit & Integration Tests (`tests/test_triage_workflow.py`):**
  ```cmd
  pytest -v
  ```
  Covers schema validation, `ToolContext` state tracking, `output_key` wiring, and multi-turn `InMemorySessionService` / `Runner` state persistence.

### Troubleshooting Model Errors

- **Transient `503 UNAVAILABLE` or `429 RESOURCE_EXHAUSTED` quota limits:** You can override the model for a single `cmd.exe` session without editing `.env` (for example, `set GEMINI_MODEL=gemini-3.8-flash`, then `set GEMINI_MODEL=` to clear it). An active `GEMINI_MODEL` shell variable overrides `.env` until cleared.