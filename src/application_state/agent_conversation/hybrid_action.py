"""Candidate action boundary. Caller supplies the authorized transport, including replay."""

import json
from pydantic import BaseModel, ConfigDict
from types import SimpleNamespace
from copy import deepcopy
from dataclasses import dataclass

from .inventory_answer import InventoryQuery, render

MODEL = "deepseek/deepseek-v4.1-flash-1214"
READ = "Read inside records or rules for facts, events, participation, passages, advice about text, or how a source names or describes something. A supplied title identifies what to investigate. If the answer depends on what a record says, choose this even when the user names a page."
SEARCH = "Choose only when a list of saved page titles and statblock names alone can answer. Check whether a record exists, locate it, or list or count matches by name or kind, including dedicated pages and imported statblocks. The catalog cannot tell what a source calls something."
INSTRUCTIONS = "For search_inventory, return the requested record class (pages, statblocks, or both) and literal names or title fragments to match. Buddy returns both the match count and matching names. Use the latest request, resolving references and relevant spellings from the conversation. Keep multiword names together. Exclude generic request words and superseded subjects. Terms are case-insensitive substring matches joined by OR. Use an empty list for all records. If the target is ambiguous and requires clarification, return only the action and clarify true. For other actions return only the action. Do not answer the question."
FORMAT = {
    "type": "json_schema",
    "json_schema": {
        "name": "resolve_action",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "selection": {
                    "anyOf": [
                        {
                            "type": "object",
                            "properties": {
                                "action": {
                                    "type": "string",
                                    "enum": ["discuss", "read_source"],
                                }
                            },
                            "required": ["action"],
                            "additionalProperties": False,
                        },
                        {
                            "type": "object",
                            "properties": {
                                "action": {
                                    "type": "string",
                                    "enum": ["search_inventory"],
                                },
                                "records": {
                                    "type": "string",
                                    "enum": ["pages", "statblocks", "both"],
                                },
                                "terms": {"type": "array", "items": {"type": "string"}},
                            },
                            "required": ["action", "records", "terms"],
                            "additionalProperties": False,
                        },
                        {
                            "type": "object",
                            "properties": {
                                "action": {
                                    "type": "string",
                                    "enum": ["search_inventory"],
                                },
                                "clarify": {"type": "boolean", "enum": [True]},
                            },
                            "required": ["action", "clarify"],
                            "additionalProperties": False,
                        },
                    ]
                }
            },
            "required": ["selection"],
            "additionalProperties": False,
        },
    },
}
OPTIONS = {
    "model": "deepseek/deepseek-v4.1-flash-1214",
    "provider": {
        "only": ["deepinfra/fp8"],
        "allow_fallbacks": False,
        "data_collection": "deny",
        "require_parameters": True,
    },
    "reasoning": {"effort": "none"},
    "stream": True,
    "stream_options": {"include_usage": True},
    "temperature": 0,
}

READ_ONLY = frozenset(
    (
        "discuss",
        "read_source",
        "read_saved_work",
        "read_saved_work_and_source",
        "read_current_draft",
        "read_draft_and_source",
        "inspect_relationship",
        "different_destination",
        "clarify_request",
    )
)


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def compile_action(domain, request):
    """Use the existing segmented Action request. Never expand authority."""
    work = request["questions"]["requested_work"]
    if not work["instructions"].startswith(f"Requested help: {domain.title()}. "):
        raise ValueError("Domain and menu disagree")
    if domain != "remember":
        return "typesafe", request
    criteria = dict(work["criteria"])
    # No probability ballot on Flash. A gated operation must never appear here.
    criteria.pop("loose_end_opportunities", None)
    if request["state"]["surface"] != "world" or "read_source" not in criteria:
        raise ValueError("Expected World read menu")
    inventory = {"find", "list"} <= criteria.keys()
    if inventory:
        del criteria["find"], criteria["list"]
    if not criteria.keys() <= READ_ONLY:
        raise ValueError("Unexpected authority in Remember")
    fmt = deepcopy(FORMAT)
    props = fmt["json_schema"]["schema"]["properties"]
    branches = props["selection"]["anyOf"]
    branches[0]["properties"]["action"]["enum"] = list(criteria)
    if inventory:
        criteria.update(read_source=READ, search_inventory=SEARCH)
    else:
        props["selection"] = branches[0]
    prompt = work["instructions"] + "\nChoose one action. " + compact(criteria)
    prompt += "\n" + (
        INSTRUCTIONS
        if inventory
        else "Return only the action. Do not answer the question."
    )
    return "openrouter", dict(
        deepcopy(OPTIONS),
        messages=[
            dict(role="system", content=prompt),
            dict(role="user", content=compact(request["state"])),
        ],
        response_format=fmt,
    )


def unique(items):
    if len(items) != len(dict(items)):
        raise ValueError("Duplicate field")
    return dict(items)


@dataclass(frozen=True)
class Choice:
    action: str
    query: InventoryQuery | None = None
    clarify: bool = False


def resolve(request, raw):
    result = json.loads(raw, object_pairs_hook=unique)
    if (
        type(result) is not dict
        or set(result) != {"selection"}
        or type(result["selection"]) is not dict
    ):
        raise ValueError("Invalid selection")
    fields = result["selection"]
    action = fields.pop("action", None)
    menu = request["questions"]["requested_work"]["criteria"]
    if action in READ_ONLY and action in menu and not fields:
        return Choice(action)
    if action != "search_inventory" or not {"find", "list"} <= set(menu):
        raise ValueError("Unbound action")
    if set(fields) == {"clarify"} and fields["clarify"] is True:
        return Choice(action, clarify=True)
    if set(fields) != {"records", "terms"} or type(fields["terms"]) is not list:
        raise ValueError("Invalid search arguments")
    return Choice(action, InventoryQuery(**fields, output="names"))


def dispatch(domain, request, *, jev, flash, inventory, execute):
    """Callbacks receive only the active wire. Inventory is read lazily after selection."""
    provider, wire = compile_action(domain, request)
    if provider == "typesafe":
        return jev(wire), None
    choice = resolve(request, flash(compact(wire).encode()))
    if choice.clarify:
        return choice, "Which name should I look for?"
    if choice.query:
        return choice, render(
            execute(choice.action, choice.query, inventory(choice.query.records))
        )
    return choice, None


IDENTITY = ("openrouter", MODEL, "chat_completions")


def eligible(parent, link):
    return (
        getattr(link, "selected", None) == "remember"
        and getattr(parent, "world_opening_version", None) == "v4"
        and getattr(parent, "inventory_menu", None)
        and getattr(parent, "revision_objective", None) is None
    )


def is_flash(event):
    return (
        getattr(event, "kind", None) == "native_retrieval_authorized_v1"
        and getattr(event.domain_step, "selected", None) == "remember"
        and (event.provider, event.model, event.api_mode) == IDENTITY
        and event.serializer_version == "canonical-json-utf8-v1"
    )


def ballot(request):
    (work,) = (q for q in request.questions if q.name == "requested_work")
    return dict(
        state=request.state,
        questions=dict(
            requested_work=dict(
                instructions=work.question,
                criteria={k: work.option_descriptions[k] for k in work.options},
            )
        ),
    )


def body(request):
    return compact(compile_action("remember", ballot(request))[1]).encode()


class FlashResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    raw: str
    response_model: str
    input_tokens: int
    output_tokens: int
    transport: str

    @property
    def observation(self):
        return self

    @property
    def choice(self):
        return resolve(
            {
                "questions": {
                    "requested_work": {"criteria": READ_ONLY | {"find", "list"}}
                }
            },
            self.raw,
        )

    @property
    def answers(self):
        vote = self.choice
        work = vote.action
        if work == "search_inventory":
            work = "find" if vote.clarify or vote.query.terms else "list"
        return {"requested_work": SimpleNamespace(selected=work, probabilities=None)}

    def validate_menu(self, request):
        if decode(self.transport) != self:
            raise ValueError("Flash result differs from retained stream")
        resolve(ballot(request), self.raw)


def decode(wire):
    pieces = []
    usage = None
    stopped = False
    if not wire.rstrip().endswith("data: [DONE]"):
        raise ValueError("Incomplete Flash stream")
    for line in wire.splitlines():
        if not line.startswith("data: ") or line == "data: [DONE]":
            continue
        chunk = json.loads(line[6:])
        if (
            "error" in chunk
            or chunk.get("model") != MODEL
            or chunk.get("provider") != "DeepInfra"
        ):
            raise ValueError("Unexpected Flash response")
        for choice in chunk["choices"]:
            if (
                choice["index"] != 0
                or choice.get("finish_reason") not in (None, "stop")
                or (
                    stopped
                    and (
                        not chunk.get("usage")
                        or choice["delta"].get("content")
                        or choice.get("finish_reason") != "stop"
                    )
                )
            ):
                raise ValueError("Invalid Flash completion")
            pieces.append(choice["delta"].get("content") or "")
            stopped = choice.get("finish_reason") == "stop"
        usage = chunk.get("usage") or usage
    if not stopped or not usage:
        raise ValueError("Incomplete Flash result")
    return FlashResult(
        raw="".join(pieces),
        response_model=MODEL,
        input_tokens=usage["prompt_tokens"],
        output_tokens=usage["completion_tokens"],
        transport=wire,
    )
