"""Offline unit and structural tests for triage_agent."""

import json
import pytest
from types import SimpleNamespace

from agents.triage_agent.agent import app, root_agent
from agents.triage_agent.config import DEFAULT_MODEL, get_model_name
from agents.triage_agent.sub_agents import (
    CHECKLIST_RULE,
    FORMATTING_RULE,
    concept_agent,
    debugging_agent,
    setup_agent,
)
from agents.triage_agent.tools import (
    build_diagnostic_checklist,
    classify_request_priority,
)
from agents.triage_agent.schemas import SpecialistResponse

from google.adk.models.google_llm import Gemini
from google.adk.models.llm_response import LlmResponse
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types


def test_get_model_name_default_and_override(monkeypatch):
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    assert get_model_name() == DEFAULT_MODEL

    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-pro")
    assert get_model_name() == "gemini-2.5-pro"


def test_classify_request_priority_debugging_high_urgency():
    result = classify_request_priority(
        "Production crash with Traceback (most recent call last): KeyError"
    )
    assert result["category"] == "debugging"
    assert result["urgency"] == "high"
    assert "runtime_or_test_failure" in result["signals"]
    assert "blocker_detected" in result["signals"]


def test_classify_request_priority_setup():
    result = classify_request_priority("How do I activate my Python venv and run pip install?")
    assert result["category"] == "setup"
    assert result["urgency"] == "medium"


def test_classify_request_priority_concept_default():
    result = classify_request_priority("Explain the difference between composition and inheritance.")
    assert result["category"] == "concept"
    assert result["urgency"] == "low"


def test_build_diagnostic_checklist_known_and_fallback():
    debug_plan = build_diagnostic_checklist("debugging")
    assert debug_plan["category"] == "debugging"
    assert len(debug_plan["checklist"]) == 3
    assert len(set(debug_plan["checklist"])) == 3

    fallback_plan = build_diagnostic_checklist("unknown_category")
    assert fallback_plan["category"] == "concept"
    assert len(fallback_plan["checklist"]) == 3


def test_root_agent_sub_agents_wiring():
    assert root_agent.name == "triage_coordinator"
    sub_agent_names = {agent.name for agent in root_agent.sub_agents}
    assert sub_agent_names == {"debugging_agent", "concept_agent", "setup_agent"}


def test_specialist_checklist_and_formatting_rules():
    specialists = (debugging_agent, concept_agent, setup_agent)
    for agent in specialists:
        assert CHECKLIST_RULE in agent.instruction
        assert FORMATTING_RULE in agent.instruction


def test_app_and_context_cache_config():
    assert app.name == "triage_agent"
    assert app.root_agent is root_agent
    assert app.context_cache_config is not None
    assert app.context_cache_config.min_tokens == 2048
    assert app.context_cache_config.ttl_seconds == 600
    assert app.context_cache_config.cache_intervals == 5


def test_specialist_response_schema_validation():
    payload = SpecialistResponse(
        category="setup",
        urgency="medium",
        summary="Create and activate .venv before installing packages.",
        checklist_steps=["Verify Python version", "Activate .venv"],
        code_example="python -m venv .venv\n.venv\\Scripts\\activate.bat",
    )
    assert payload.category == "setup"
    assert len(payload.checklist_steps) == 2


def test_tool_context_state_tracking():
    ctx = SimpleNamespace(state={})

    first = classify_request_priority("How do I set up a venv on Windows?", tool_context=ctx)
    checklist = build_diagnostic_checklist(first["category"], tool_context=ctx)
    second = classify_request_priority("Traceback KeyError in my script", tool_context=ctx)

    assert ctx.state["last_category"] == "debugging"
    assert ctx.state["last_urgency"] == "medium"
    assert ctx.state["last_checklist_category"] == "setup"
    assert len(checklist["checklist"]) == 3
    assert len(ctx.state["triage_history"]) == 2


def test_sub_agents_have_output_key():
    for agent in (debugging_agent, concept_agent, setup_agent):
        assert agent.output_key == "specialist_response"


@pytest.mark.asyncio
async def test_in_memory_session_persists_state_and_output_key(monkeypatch):
    call_count = 0

    async def fake_generate_content_async(self, llm_request, stream=False):
        nonlocal call_count
        call_count += 1

        if call_count == 1:
            yield LlmResponse(
                content=types.Content(
                    role="model",
                    parts=[
                        types.Part.from_function_call(
                            name="transfer_to_agent",
                            args={"agent_name": "setup_agent"},
                        )
                    ],
                )
            )
            return

        if call_count == 2:
            structured_payload = SpecialistResponse(
                category="setup",
                urgency="medium",
                summary="Create and activate .venv before installing packages.",
                checklist_steps=["Verify Python version", "Activate .venv"],
                code_example="python -m venv .venv",
            ).model_dump_json()

            yield LlmResponse(
                content=types.Content(
                    role="model",
                    parts=[types.Part.from_text(text=structured_payload)],
                )
            )
            return

        if call_count == 3:
            yield LlmResponse(
                content=types.Content(
                    role="model",
                    parts=[
                        types.Part.from_function_call(
                            name="transfer_to_agent",
                            args={"agent_name": "debugging_agent"},
                        )
                    ],
                )
            )
            return

        debug_payload = SpecialistResponse(
            category="debugging",
            urgency="high",
            summary="Inspect the dictionary key access where KeyError is raised.",
            checklist_steps=[
                "Capture the exact exception type and full stack trace.",
                "Verify dictionary keys before indexing.",
            ],
            code_example="value = data.get('missing_key')",
        ).model_dump_json()

        yield LlmResponse(
            content=types.Content(
                role="model",
                parts=[types.Part.from_text(text=debug_payload)],
            )
        )

    monkeypatch.setattr(Gemini, "generate_content_async", fake_generate_content_async)

    session_service = InMemorySessionService()
    app_name = "triage_agent"
    user_id = "test_user"
    session_id = "session_iter3_2_turns"

    await session_service.create_session(
        app_name=app_name,
        user_id=user_id,
        session_id=session_id,
        state={
            "triage_history": [
                {"category": "setup", "urgency": "medium", "prompt_preview": "How do I set up a venv on Windows?"}
            ]
        },
    )

    runner = Runner(
        app=app,
        session_service=session_service,
    )

    turn1 = types.Content(
        role="user",
        parts=[types.Part.from_text(text="How do I set up a venv on Windows?")],
    )
    async for _ in runner.run_async(user_id=user_id, session_id=session_id, new_message=turn1):
        pass

    after_turn1 = await session_service.get_session(
        app_name=app_name,
        user_id=user_id,
        session_id=session_id,
    )
    assert after_turn1 is not None
    assert "specialist_response" in after_turn1.state
    turn1_response = SpecialistResponse.model_validate_json(
        after_turn1.state["specialist_response"]
        if isinstance(after_turn1.state["specialist_response"], str)
        else json.dumps(after_turn1.state["specialist_response"])
    )
    assert turn1_response.category == "setup"

    # Append Turn 2 triage history entry and run follow-up debugging turn in same session
    live_session = session_service.sessions[app_name][user_id][session_id]
    updated_history = list(live_session.state.get("triage_history", []))
    updated_history.append(
        {
            "category": "debugging",
            "urgency": "high",
            "prompt_preview": "Traceback KeyError in my script",
        }
    )
    live_session.state["triage_history"] = updated_history

    turn2 = types.Content(
        role="user",
        parts=[types.Part.from_text(text="Traceback KeyError in my script")],
    )
    async for _ in runner.run_async(user_id=user_id, session_id=session_id, new_message=turn2):
        pass

    session = await session_service.get_session(
        app_name=app_name,
        user_id=user_id,
        session_id=session_id,
    )
    assert session is not None
    assert len(session.state["triage_history"]) == 2
    assert session.state["triage_history"][0]["category"] == "setup"
    assert session.state["triage_history"][1]["category"] == "debugging"

    raw_output = session.state["specialist_response"]
    parsed_data = json.loads(raw_output) if isinstance(raw_output, str) else raw_output
    validated = SpecialistResponse.model_validate(parsed_data)
    assert validated.category == "debugging"
    assert validated.urgency == "high"