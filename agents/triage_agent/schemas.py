import json
from typing import Any, Literal
from pydantic import BaseModel, Field

TriageCategory = Literal["debugging", "setup", "concept"]
UrgencyLevel = Literal["high", "medium", "low"]


class SpecialistResponse(BaseModel):
    category: TriageCategory = Field(
        description="Triage domain handling the request."
    )
    urgency: UrgencyLevel = Field(
        description="Request urgency level matching the specialist."
    )
    summary: str = Field(
        description="Concise root-cause diagnosis, setup assessment, or conceptual answer."
    )
    checklist_steps: list[str] = Field(
        default_factory=list,
        description="Ordered diagnostic or verification steps without duplicate prose items.",
    )
    code_example: str | None = Field(
        default=None,
        description="Optional multi-line code or shell command block preserving indentation.",
    )


def parse_specialist_response(raw: str | dict[str, Any]) -> SpecialistResponse:
    """Validate a JSON string or mapping into a SpecialistResponse."""
    payload = json.loads(raw) if isinstance(raw, str) else raw
    return SpecialistResponse.model_validate(payload)