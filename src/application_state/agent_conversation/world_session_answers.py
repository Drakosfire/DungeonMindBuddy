"""Bind a World answer to exact visible quotations in the selected session records."""
from typing import Literal
from uuid import UUID

from pydantic import Field

from .native_statement_input import Strict
from .world_session_records import SessionWitness, visible_record, visible_session_title, witness
from .world_session_selection import WorldSessionRead, catalog, choices


class SessionClaim(Strict):
    kind: Literal["session_record_claim"] = "session_record_claim"
    text: str = Field(min_length=1)
    world_id: str
    read_event_id: UUID
    title: str
    ended_at: str
    source: Literal["scene_note", "closing_reflections", "original_plan", "prepared_roster"]
    support: SessionWitness


class _Selection(Strict):
    kind: Literal["session_record_claim"]
    text: str = Field(min_length=1)
    selection_id: str
    supporting_quote: str = Field(min_length=1, max_length=12000)


def selected_records(execution):
    return tuple(e for e in execution.events if type(e) is WorldSessionRead)


def _project(execution):
    """One projection owns both the provider view and the allowed local references."""
    packet = {"records": [], "truncated": False}
    references = {}
    remaining = 24000
    offered = None
    # Preserve grouping across appended observations, even for identical titles
    # or dates. The provider never needs a run ID or review revision.
    groups = {}

    def group(pointer):
        key = (pointer.run_id, pointer.review_revision)
        return groups.setdefault(key, len(groups) + 1)

    for i, event in enumerate(selected_records(execution)):
        if remaining <= 0 or len(references) >= 64:
            packet["truncated"] = True
            break
        if event.record is None:
            if offered is None:
                offered = choices(catalog(execution.events))
            pointer, kind = offered[event.handle]
            packet["records"].append(dict(session_group=group(pointer), kind=kind, title=visible_session_title(pointer),
                ended_at=pointer.ended_at.isoformat(), status="unavailable", passages=[]))
            continue
        row = visible_record(event.record)
        passages = []
        for passage in row["passages"]:
            if not passage["text"].strip():
                continue
            if remaining <= 0 or len(references) >= 64:
                row["truncated"] = True
                break
            key = f"record{i}.{passage['index']}"
            text = passage["text"][:remaining]
            if len(text) < len(passage["text"]):
                row["truncated"] = True
            references[key] = event, passage, text
            passages.append(dict(selection_id=key, kind=passage["kind"], text=text))
            remaining -= len(text)
        packet["records"].append({**row, "session_group": group(event.record.session), "passages": passages})
    return packet, references


def writer_records(execution):
    return _project(execution)[0]


def claim_projector(execution, *, plan_body_choices=False):
    if execution.policy.action.surface_id != "world":
        raise ValueError("Session claims require World discussion")
    from .session_plan_spans import plan_body_options
    packet, references = _project(execution)
    options = plan_body_options(packet) if plan_body_choices else {}

    def project(raw):
        if isinstance(raw, dict) and raw.get("kind") == "session_plan_body_claim":
            key = raw.get("selection_id")
            if (set(raw) != {"kind", "text", "selection_id"} or not isinstance(key, str)
                    or key not in options):
                raise ValueError("Plan body choice was not offered")
            raw = dict(raw, kind="session_record_claim", supporting_quote=options[key])
        return _bind(references, _Selection.model_validate(raw))

    return project


def _bind(references, selection):
    match = references.get(selection.selection_id)
    if match is None:
        raise ValueError("Session claim lacks an included World passage")
    event, passage, text = match
    record = event.record
    return SessionClaim(text=selection.text, world_id=record.world_id, read_event_id=event.event_id,
        title=visible_session_title(record.session), ended_at=record.session.ended_at.isoformat(),
        source=passage["kind"], support=witness(record, passage["index"], selection.supporting_quote,
                                                visible_chars=len(text)))


def validate_claims(completion, execution):
    claims = [s for s in completion.answer_segments if type(s) is SessionClaim]
    if not claims:
        return
    project = claim_projector(execution)
    reads = {e.event_id: i for i, e in enumerate(selected_records(execution))}
    for claim in claims:
        i = reads.get(claim.read_event_id)
        if i is None or project(dict(kind=claim.kind, text=claim.text,
                selection_id=f"record{i}.{claim.support.passage}", supporting_quote=claim.support.quote)) != claim:
            raise ValueError("Session claim changed its authorized record or quotation")


def _short_context(execution, claim):
    """Use only the original writer projection, never raw or adjacent passages."""
    if claim.source not in ("scene_note", "prepared_roster"):
        return None
    packet, references = _project(execution)
    for index, row in enumerate(packet["records"]):
        key = f"record{index}.{claim.support.passage}"
        match = references.get(key)
        if match is None or match[0].event_id != claim.read_event_id:
            continue
        text = match[2]
        quote = claim.support.quote
        if (not row["truncated"] and len(text) == claim.support.visible_chars
                and len(text) <= 256 and text != quote and quote in text):
            return text
    return None


def _related_indices(segments, execution, index):
    """Return only other validated citation positions, never extra passages."""
    identities = {
        e.event_id: (e.record.world_id, e.record.session.run_id, e.record.session.review_revision)
        for e in selected_records(execution) if e.record is not None
    }
    origin = segments[index]
    target = identities[origin.read_event_id]
    return [
        i for i, other in enumerate(segments)
        if i != index and type(other) is SessionClaim and other.world_id == origin.world_id
        and identities[other.read_event_id] == target
    ]


def open_quote(turn, world_id, turn_id, segment_index, read_id, *, include_context=False,
               include_related=False):
    from .native_completion import SurfaceNativeCompletionV1
    from .types import Turn

    if (not isinstance(turn, Turn) or turn.turn_id != turn_id or turn.world_id != world_id
            or turn.status != "completed" or not isinstance(turn.completion, SurfaceNativeCompletionV1)
            or type(segment_index) is not int or not 0 <= segment_index < len(turn.completion.answer_segments)):
        raise ValueError("Session citation requires the exact completed World answer")
    claim = turn.completion.answer_segments[segment_index]
    if type(claim) is not SessionClaim or claim.read_event_id != read_id or claim.world_id != world_id:
        raise ValueError("Session citation differs from its original answer")
    validate_claims(turn.completion, turn.graph_context_execution)
    result = dict(world_id=world_id, turn_id=str(turn_id), segment_index=segment_index,
                read_id=str(read_id), source=claim.source, title=claim.title, ended_at=claim.ended_at,
                quote=claim.support.quote, record_sha256=claim.support.record_sha256)
    if include_context:
        context = _short_context(turn.graph_context_execution, claim)
        if context is not None:
            result["passage_context"] = context
    if include_related:
        result["related_indices"] = _related_indices(
            turn.completion.answer_segments, turn.graph_context_execution, segment_index)
    return result
