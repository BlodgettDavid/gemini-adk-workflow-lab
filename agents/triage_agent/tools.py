"""Deterministic local Python tools for CS & Software Engineering triage."""

from typing import Literal

from google.adk.tools.tool_context import ToolContext

CategoryType = Literal["debugging", "concept", "setup"]


def classify_request_priority(
    prompt: str,
    tool_context: ToolContext | None = None,
) -> dict[str, str | list[str]]:
    """Classify an incoming engineering request by category and urgency level."""
    text = prompt.lower()
    signals: list[str] = []

    debug_keywords = (
        "traceback",
        "exception",
        "error",
        "bug",
        "failing",
        "assert",
        "crash",
    )
    setup_keywords = (
        "install",
        "pip",
        "venv",
        "git",
        "path",
        "environment",
        "permission",
        "cli",
    )
    concept_keywords = (
        "how does",
        "explain",
        "difference between",
        "architecture",
        "big o",
        "pattern",
    )

    if any(k in text for k in debug_keywords):
        category: CategoryType = "debugging"
        signals.append("runtime_or_test_failure")
    elif any(k in text for k in setup_keywords):
        category = "setup"
        signals.append("environment_or_tooling")
    elif any(k in text for k in concept_keywords):
        category = "concept"
        signals.append("conceptual_inquiry")
    else:
        category = "concept"
        signals.append("general_default")

    if any(k in text for k in ("blocking", "deadline", "production", "cannot start", "crash")):
        urgency = "high"
        signals.append("blocker_detected")
    elif category in ("debugging", "setup"):
        urgency = "medium"
    else:
        urgency = "low"

    if tool_context is not None:
        state = tool_context.state
        state["last_category"] = category
        state["last_urgency"] = urgency
        state["last_signals"] = signals

        history = list(state.get("triage_history", []))
        history.append(
            {
                "category": category,
                "urgency": urgency,
                "signals": signals,
                "prompt_preview": prompt[:120],
            }
        )
        state["triage_history"] = history

    return {
        "category": category,
        "urgency": urgency,
        "signals": signals,
    }


def build_diagnostic_checklist(
    category: str,
    tool_context: ToolContext | None = None,
) -> dict[str, str | list[str]]:
    """Return a canonical, non-duplicated intake checklist for a given triage category."""
    normalized = category.strip().lower()
    checklists: dict[str, list[str]] = {
        "debugging": [
            "Capture the exact exception type and full stack trace.",
            "Identify the minimal reproducible input or failing test case.",
            "Inspect recent changes near the failing line or module.",
        ],
        "concept": [
            "Define the core abstraction or problem constraints.",
            "Compare time/space or architectural trade-offs.",
            "Walk through a concise, concrete code example.",
        ],
        "setup": [
            "Verify active interpreter/runtime version and virtual environment.",
            "Check PATH, working directory, and environment variables.",
            "Run a minimal health-check command to confirm resolution.",
        ],
    }

    steps = checklists.get(normalized, checklists["concept"])
    resolved_category = normalized if normalized in checklists else "concept"

    if tool_context is not None:
        state = tool_context.state
        state["last_checklist_category"] = resolved_category
        state["last_checklist_steps"] = steps

    return {
        "category": resolved_category,
        "checklist": steps,
    }