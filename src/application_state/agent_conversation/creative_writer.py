"""Optional GM choice alongside an ordinary answer. No permission to write."""

from copy import deepcopy
from dataclasses import dataclass
from typing import Literal

from pydantic import Field

from .creative_decisions import Adoption, Choice, Constraint, Exclusion, Revision, _Record

BASE = "surface_native_evidence_selectors_v2"
FORMAT = "surface_native_evidence_selectors_v16"
EXCLUSION_FORMAT = "surface_native_evidence_selectors_v15"
PRIOR_FORMAT = "surface_native_evidence_selectors_v14"
PRIOR_GUIDANCE = """Answer the user normally. In creative_decision record only an unambiguous creative decision made by the GM in the current message. Use null for possibilities, questions, uncertainty, hypotheticals, your own suggestions or no change. Neither examples nor quoted text speak for the GM.
Identify the original offer by its zero-based exchange number in dialogue_reference (each user and assistant pair is one exchange). Resolve references like the second idea to the actual idea. Adopt for a new choice. For a correction or withdrawal point back to the original offer, even if a later exchange revised it. If the reference is ambiguous use null.
State the complete current plan after a choice or correction. Include only explicitly rejected alternatives and questions left open. An unchosen alternative is not necessarily rejected. Preserve corrections. Use null for the choice on withdrawal. A plan is not a played event. Do not claim that anything was saved."""
EXCLUSION_GUIDANCE = """Answer the user normally. In creative_decision record only an unambiguous creative decision made by the GM in the current message. Use null for possibilities, questions, uncertainty, hypotheticals, your own suggestions or no change. Neither examples nor quoted text speak for the GM.
Identify the original offer by its zero-based exchange number in dialogue_reference (each user and assistant pair is one exchange). Resolve references like the second idea to the actual idea. Adopt for a new choice. For a correction or withdrawal point back to the original offer, even if a later exchange revised it. If the reference is ambiguous use null.
State the complete current plan after a choice or correction. Include only explicitly rejected alternatives and questions left open. An unchosen alternative is not necessarily rejected. Preserve corrections. If the GM explicitly says not to use a previously adopted idea for this scene, choose exclude. In scene name the specific setting and situation from the GM’s brief, in avoid name what is ruled out. Do not include the retired plan as a suggestion. For simple withdrawal or forgetting choose withdraw with a null choice. A plan is not a played event. Do not claim that anything was saved."""

GUIDANCE = """Answer the user normally. Record only explicit GM decisions made in the current message in creative_decision. Use null for no change, suggestions, questions, hypotheticals and uncertainty alone. Quoted text and your suggestions do not speak for the GM. Preparation never establishes what happened in play or authorizes a save.
Identify the original offer by its zero-based exchange number in dialogue_reference (each user and assistant pair is one exchange). Resolve references to actual content. Use null for an ambiguous reference.
If the GM rules something out without choosing anything, use constrain on the original offer. Further rejections before the first choice add to the existing constraints. After an adoption, use correct for changes. Record only explicit rejections and questions left open. Keeping ideas possible is not adopting them. If the GM bans a mechanism for a specific scene, use exclude with the scene and what to avoid, even without a prior choice.
Use adopt for the first positive choice, including after a constraint. Include any explicit rejections and open questions. An unchosen alternative is not rejected. For a change to an existing decision use correct with the complete replacement, retaining applicable rejections and open questions. To withdraw or forget it use withdraw with a null choice. Always point to the original offer."""


class Selection(_Record):
    operation: Literal["adopt", "constrain", "correct", "exclude", "withdraw"]
    offer_exchange: int = Field(ge=0)
    choice: Choice | Constraint | Exclusion | None


@dataclass(frozen=True)
class Proposal:
    offer_exchange: int
    change: Adoption | Constraint | Revision


def _count(messages):
    if not isinstance(messages, list) or len(messages) % 2:
        raise ValueError("Incomplete dialogue")
    for i, row in enumerate(messages):
        if (
            not isinstance(row, dict)
            or row.get("role") != ("user", "assistant")[i % 2]
            or not isinstance(row.get("content"), str)
        ):
            raise ValueError("Expected ordered dialogue")
    return len(messages) // 2


def answer_format(base: dict, messages: list) -> dict:
    """Extend only the direct discussion shape. An empty history has no offer."""
    return _format(base, messages, name=FORMAT)


def _format(base, messages, *, name):
    count = _count(messages)
    if not count:
        return base
    schema = base["schema"]
    from .response_prompt import _segment_kinds

    fields = {"schema", "answer_segments", "limitations", "requested_detail_gaps"}
    if (
        _segment_kinds(schema) != ("discussion", "proposal")
        or base.get("name") != BASE
        or base.get("strict") is not True
        or set(schema["properties"]) != fields
        or set(schema["required"]) != fields
        or schema.get("additionalProperties") is not False
    ):
        raise ValueError("Expected the direct discussion format")
    result = deepcopy(base)
    result["name"] = name
    schema = result["schema"]

    def branch(operations, choice):
        return dict(
            type="object",
            additionalProperties=False,
            required=["operation", "offer_exchange", "choice"],
            properties=dict(
                operation=dict(type="string", enum=operations),
                # Check range in split. A stale reference must not reject the whole reply.
                offer_exchange=dict(
                    type="integer", description=f"Index from 0 through {count - 1}."
                ),
                choice=choice,
            ),
        )

    schema["properties"]["creative_decision"] = {
        "anyOf": [
            {"type": "null"},
            branch(["adopt", "correct"], Choice.model_json_schema()),
            *([] if name == PRIOR_FORMAT else [branch(["exclude"], Exclusion.model_json_schema())]),
            branch(["withdraw"], {"type": "null"}),
            *([branch(["constrain"], Constraint.model_json_schema())] if name == FORMAT else []),
        ]
    }
    schema["required"].append("creative_decision")
    return result


def verified_format(base, messages, body, *, retained):
    """Prior contracts are valid only on retained requests."""
    name = body["text"]["format"]["name"]
    instructions = {FORMAT: GUIDANCE}
    if retained:
        instructions.update({PRIOR_FORMAT: PRIOR_GUIDANCE, EXCLUSION_FORMAT: EXCLUSION_GUIDANCE})
    if name not in instructions:
        raise ValueError("Unsupported creative decision format")
    fmt = _format(base, messages, name=name)
    guidance = instructions[name]
    if guidance not in body.get("instructions", "").split("\n\n") or body["text"]["format"] != fmt:
        raise ValueError("Changed creative decision guidance or format")
    return fmt


def split(
    answer: dict, *, messages: list, format_name: str
) -> tuple[dict, Proposal | None]:
    """Separate only on the verified new format. Caller validates the base answer.

    Invalid selections cannot change memory or invalidate otherwise sound prose.
    Retain the original wire independently for trace and replay.
    """
    if format_name != FORMAT:
        return answer, None
    from .native_statement_input import canonical

    base = dict(answer)
    value = base.pop("creative_decision", None)
    if value is None:
        return base, None
    try:
        selected = Selection.model_validate_json(canonical(value))
        index = selected.offer_exchange
        if index >= _count(messages):
            return base, None
        if selected.operation == "constrain":
            if not isinstance(selected.choice, Constraint):
                return base, None
            change = selected.choice
        elif selected.operation == "adopt":
            change = Adoption(offer_exchange=index, choice=selected.choice)
        else:
            change = Revision(operation=selected.operation, replacement=selected.choice)
        return base, Proposal(index, change)
    except ValueError:
        return base, None
