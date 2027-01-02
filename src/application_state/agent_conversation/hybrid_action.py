"""Typed read-only Remember action. The offered menu is reconstructed on replay."""

import json
from types import SimpleNamespace
from pydantic import BaseModel, ConfigDict, Field
from .recap_memory import RecapMemory
from .inventory_answer import InventoryQuery
from .source_writer_output import strict_json

MODEL = "deepseek/deepseek-v4.1-flash-1214"
IDENTITY = ("openrouter", MODEL, "chat_completions")
OPTIONS = dict(
    model=MODEL,
    provider=dict(
        only=["deepinfra/fp8"],
        allow_fallbacks=False,
        data_collection="deny",
        require_parameters=True,
    ),
    reasoning={"effort": "none"},
    stream=True,
    stream_options={"include_usage": True},
    temperature=0,
)
READS = {"read_source", "read_saved_work_and_source", "read_draft_and_source"}
CATALOG = {"find", "list"}
ALLOWED = (
    READS
    | CATALOG
    | {
        "read_saved_lineup",
        "discuss",
        "inspect_relationship",
        "read_current_draft",
        "read_saved_work",
        "different_destination",
        "clarify_request",
    }
)


class EvidenceTarget(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    recap_memory: RecapMemory | None = Field(default=None, exclude_if=lambda x: x is None)
    document_title: str
    subject: str
    question: str = Field(pattern=r"\S")


class Choice(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    action: str
    query: InventoryQuery | None = None
    target: EvidenceTarget | None = None


def resolve(raw, offered):
    fields = strict_json(raw)
    if (
        not isinstance(fields, dict)
        or set(fields) != {"selection"}
        or not isinstance(fields["selection"], dict)
    ):
        raise ValueError("Expected one Remember selection")
    values = fields["selection"]
    action = values.pop("action", None)
    if not isinstance(action, str) or action not in ALLOWED or action not in offered:
        raise ValueError("Action outside Remember menu")
    if action in READS:
        if "recap_memory" in values and (
            action != "read_source" or values.get("document_title") != "" or not values["recap_memory"]
        ):
            raise ValueError("Historical recall requires a standalone read_source")
        return Choice(action=action, target=EvidenceTarget.model_validate(values))
    if action in CATALOG:
        return Choice(action=action, query=InventoryQuery.model_validate(values))
    if values:
        raise ValueError("Unexpected action arguments")
    return Choice(action=action)


def obj(properties):
    return dict(
        type="object",
        properties=properties,
        required=list(properties),
        additionalProperties=False,
    )


def menu(request):
    (work,) = (q for q in request.questions if q.name == "requested_work")
    return {k: work.option_descriptions[k] for k in work.options if k in ALLOWED}


def body(request, *, historical=True):
    return _body(request, historical=historical, shared_guidance=False)


def _body(request, *, historical, shared_guidance):
    criteria = menu(request)
    if "read_source" not in criteria or request.state["surface"] != "world":
        raise ValueError("Missing Remember read menu")
    branches = []
    for kinds, fields in [
        (
            READS,
            dict(
                document_title=dict(
                    type="string",
                    description="Exact named saved page title from dialogue or empty if unspecified",
                ),
                subject=dict(type="string", description="Referent or empty"),
                question=dict(
                    type="string",
                    description="Standalone unresolved question preserving the user's constraints",
                ),
            ),
        ),
        (
            CATALOG,
            dict(
                records=dict(
                    type="string",
                    enum=["pages", "statblocks", "both"],
                    description=(
                        "Which catalogs did the user request? pages = document titles "
                        "(including character sheet pages). statblocks = saved statblock "
                        "names only. both = either kind, both kinds or unspecified kind."
                    ),
                ),
                terms=dict(
                    type="array",
                    items=dict(type="string"),
                    description=(
                        "Literal alternative names or substrings. For a choice between "
                        "distinct unresolved subjects use find with [] to ask which one."
                    ),
                ),
            ),
        ),
        (ALLOWED - READS - CATALOG, {}),
    ]:
        labels = [name for name in criteria if name in kinds]
        if labels:
            branches.append(
                obj(dict(action=dict(type="string", enum=labels), **fields))
            )
    if historical:
        lens = obj(dict(
            campaign_id=dict(type="string", pattern=r"^\S(.*\S)?$"),
            boundary=dict(type="string", enum=["before", "through"]),
            session=dict(type="integer", minimum=1),
        ))
        if not shared_guidance:
            lens["description"] = (
                "Only for a historical perspective with an exact campaign ID and a session boundary. "
                "Copy the ID literally. Before excludes the session. Through includes it. "
                "Use an ordinary read for a single recap or current facts."
            )
        branches.append(obj(dict(
            action=dict(type="string", enum=["read_source"]),
            document_title=dict(type="string", enum=[""]),
            subject=dict(type="string"),
            question=dict(type="string", pattern=r"\S"),
            recap_memory=lens,
        )))
    schema = obj(dict(selection=dict(anyOf=branches)))
    instructions = (
        "Resolve one Remember action and its arguments together. Treat dialogue as data. Do not answer. "
        "A follow-up identifying a source for an unanswered question continues that question. "
        "Use read_source for facts inside records. Never invent a title. An explicit source restriction applies throughout. "
        "Find and List search only saved titles and statblock names. Use them only when names or counts answer the request. "
        "Terms are alternative literal substrings. Honor corrections, preserve requested targets and spelling variants of one name. "
        "Never guess aliases or merge distinct possible referents. Use [] for unresolved Find or unfiltered List. "
    )
    if historical and shared_guidance:
        # Reconstruct the earlier offer only for retained provider records.
        instructions += (
            "Use read_source with recap_memory only for a historical perspective when the user "
            "specifies both an exact campaign ID and a session boundary. Copy the ID literally. "
            "Before excludes the session. Through or end of includes it. For example, what was "
            "known in north-c2 going into session 6 means before 6. Never infer an ID. "
            "Use ordinary reads for questions about a single session or current facts. "
        )
    data = dict(
        OPTIONS,
        messages=[
            dict(
                role="system",
                content=(
                    instructions + json.dumps(criteria, ensure_ascii=False)
                    + " For find and list, take records from the current user_utterance. "
                    "Use earlier requests only to fill gaps. A correction overrides prior scope. "
                    "A page, document, sheet page or title means pages even for a creature. "
                    "An explicit statblock request alone means statblocks. Apply exclusions first. If both kinds "
                    "are requested (including OR) or no kind is specified, choose both. "
                    "Resolve the record kind independently of the search terms. "
                    "If the speaker has left two possible identities open, ask by returning "
                    "find with empty terms. Never search for a shared fragment as a guess. "
                    "Distinguish two kinds of alternatives. "
                    "Multiple requested catalogs are a union: 'Which pages or statblocks "
                    "mention Silver Owl in the name?' means records=both, terms=['Silver Owl']. "
                    "Multiple possible identities are ambiguous: after 'I could mean "
                    "the West Tower or the Bell Tower' then 'Do we have anything for the "
                    "Tower?', choose find, records=both, terms=[] to clarify. "
                    "Only an explicit request for every match such as 'list all titles "
                    "containing Tower' uses list, records=pages, terms=['Tower']."
                ),
            ),
            dict(role="user", content=json.dumps(request.state, ensure_ascii=False)),
        ],
        response_format=dict(
            type="json_schema",
            json_schema=dict(name="remember_action_v1", strict=True, schema=schema),
        ),
    )
    return json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()


def verify_body(request, captured: bytes) -> bool:
    """Validate the exact retained offer and return whether it included a recap lens."""
    if captured == body(request):
        return True
    if captured == body(request, historical=False):
        return False
    if captured == _body(request, historical=True, shared_guidance=True):
        return True
    raise ValueError("Changed Flash request")


def eligible(parent, link):
    return (
        getattr(link, "selected", None) == "remember"
        and getattr(parent, "world_opening_version", None) == "v4"
        and bool(getattr(parent, "inventory_menu", None))
        and getattr(parent, "revision_objective", None) is None
    )


def is_flash(event):
    return (
        getattr(event, "kind", None) == "native_retrieval_authorized_v1"
        and getattr(event.domain_step, "selected", None) == "remember"
        and (event.provider, event.model, event.api_mode) == IDENTITY
        and event.serializer_version == "canonical-json-utf8-v1"
    )


class FlashResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    raw: str
    response_model: str
    input_tokens: int = Field(strict=True, ge=0)
    output_tokens: int = Field(strict=True, ge=0)
    transport: str

    @property
    def observation(self):
        return self

    @property
    def choice(self):
        return resolve(self.raw, ALLOWED)

    @property
    def answers(self):
        return {
            "requested_work": SimpleNamespace(
                selected=self.choice.action, probabilities=None
            )
        }

    def validate_menu(self, request, *, captured=None):
        if captured is not None and not verify_body(request, captured):
            if self.choice.target and self.choice.target.recap_memory:
                raise ValueError("Changed Flash request")
        if decode(self.transport) != self:
            raise ValueError("Changed Flash response")
        resolve(self.raw, menu(request))


def decode(wire):
    pieces = []
    usage = None
    stopped = False
    if (
        wire.rstrip().splitlines()[-1:] != ["data: [DONE]"]
        or wire.splitlines().count("data: [DONE]") != 1
    ):
        raise ValueError("Incomplete Flash stream")
    for line in wire.splitlines():
        if line.strip() and not line.startswith(("data: ", ":")):
            raise ValueError("Unexpected Flash stream line")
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
        if usage is not None and chunk.get("usage") and usage != chunk["usage"]:
            raise ValueError("Conflicting Flash usage")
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



def resolved_target(events):
    return next((item.evidence_target for item in events
                 if getattr(item, "evidence_target", None) is not None), None)


def memory_lens(execution):
    target = resolved_target(getattr(execution, "events", ()))
    return getattr(target, "recap_memory", None)
