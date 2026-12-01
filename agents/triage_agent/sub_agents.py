"""Specialist sub-agents for CS and Software Engineering support triage."""

from google.adk.agents import Agent

from .config import get_model_name
from .tools import build_diagnostic_checklist

CHECKLIST_RULE = (
    "When calling build_diagnostic_checklist, use its returned steps as the sole "
    "checklist—do not create a 'Diagnostic Checklist' prose section or repeat its "
    "items elsewhere in the response."
)

FORMATTING_RULE = (
    "Always format multi-line code snippets and CLI commands inside properly fenced "
    "Markdown code blocks with an explicit language tag (such as ```python or ```cmd), "
    "preserving normal newlines and indentation—never collapse code onto a single line."
)

OUTPUT_RULES = f"{CHECKLIST_RULE} {FORMATTING_RULE}"

debugging_agent = Agent(
    name="debugging_agent",
    model=get_model_name(),
    description=(
        "Specialist for Python/software bugs, stack traces, failing pytest runs, "
        "and runtime exceptions."
    ),
    instruction=(
        "You are a senior software debugging specialist. Analyze tracebacks, isolate "
        "the root cause, explain why the failure occurs, and provide a minimal, clean fix. "
        "Call build_diagnostic_checklist with category='debugging' when structured "
        "verification steps are needed. " + OUTPUT_RULES
    ),
    tools=[build_diagnostic_checklist],
    output_key="specialist_response",
)

concept_agent = Agent(
    name="concept_agent",
    model=get_model_name(),
    description=(
        "Specialist for computer science fundamentals, algorithms, data structures, "
        "software architecture, and design pattern explanations."
    ),
    instruction=(
        "You are a computer science and software architecture mentor. Explain concepts "
        "clearly with concrete trade-offs and concise code examples. Call "
        "build_diagnostic_checklist with category='concept' when a structured "
        "study/evaluation checklist helps. " + OUTPUT_RULES
    ),
    tools=[build_diagnostic_checklist],
    output_key="specialist_response",
)

setup_agent = Agent(
    name="setup_agent",
    model=get_model_name(),
    description=(
        "Specialist for local development environments, Python virtual environments, "
        "pip dependencies, Git workflows, and CLI configuration issues."
    ),
    instruction=(
        "You are a developer environment and tooling specialist. Provide exact, "
        "OS-aware commands to resolve setup, dependency, or version-control issues. "
        "Call build_diagnostic_checklist with category='setup' when environment "
        "verification steps are needed. " + OUTPUT_RULES
    ),
    tools=[build_diagnostic_checklist],
    output_key="specialist_response",
)