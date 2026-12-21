"""Freeze selected session evidence for conversation without inferring participation."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, model_validator

from application_state.content.types import sha256_utf8
from application_state.play.session_encounter_types import TemplatePin
from application_state.play.session_evidence import digest

from .model_markdown import project_retained_source_markdown
from .native_context import Digest
from .native_play_source_settlement import WorldSessionPointer
from .native_statement_input import Strict
from .rules_authority_types import canonical_sha256
from .source_quote_binding import unique_quote_span


class ReviewText(Strict):
    kind: Literal["scene_note", "closing_reflections"]
    element_id: str | None = None
    text: str = Field(min_length=1)
    sha256: Digest

    @model_validator(mode="after")
    def exact(self):
        if (self.kind == "scene_note") != bool(self.element_id) or sha256_utf8(self.text) != self.sha256:
            raise ValueError("Session passage differs from its recorded source")
        return self


class Review(Strict):
    kind: Literal["review"] = "review"
    review_sha256: Digest
    passages: tuple[ReviewText, ...]


class OriginalPlan(Strict):
    kind: Literal["plan"] = "plan"
    work_object_id: UUID
    work_revision_id: UUID
    revision_n: int = Field(strict=True, ge=1)
    content_sha256: Digest
    markdown: str

    @model_validator(mode="after")
    def exact(self):
        if sha256_utf8(self.markdown) != self.content_sha256:
            raise ValueError("Original session plan differs from its revision")
        return self


class CapturedRoster(Strict):
    scene_id: str
    template: TemplatePin
    title: str
    names: tuple[str, ...]


class Preparation(Strict):
    kind: Literal["preparation"] = "preparation"
    rosters: tuple[CapturedRoster, ...] | None


class SessionRecord(Strict):
    world_id: str = Field(min_length=1)
    session: WorldSessionPointer
    source: Annotated[Review | OriginalPlan | Preparation, Field(discriminator="kind")]


def read_selected_record(*, world_id, catalog, pointer, kind, authorize):
    """The caller binds Jev's choice. Recheck scope and exact review before releasing text."""
    from application_state.play.campaign_session import read_campaign_session

    if (catalog is None or catalog.world_id != world_id or pointer not in catalog.sessions
            or kind not in ("review", "plan", "preparation")):
        raise ValueError("Session record was not offered in this World")
    if not callable(authorize) or authorize(world_id) is not None:
        raise PermissionError("Session access unavailable")
    record = read_campaign_session(
        world_id=world_id, run_id=pointer.run_id, review_revision=pointer.review_revision,
        include_plan=kind == "plan", include_preparation=kind == "preparation",
    )
    if authorize(world_id) is not None:
        raise PermissionError("Session access changed")
    review = record.review
    if (review["world_id"] != world_id or review["run_id"] != str(pointer.run_id)
            or review["review_revision"] != pointer.review_revision
            or review["title"] != pointer.title
            or digest({k: v for k, v in review.items() if k != "sha256"}) != review["sha256"]
            or datetime.fromisoformat(review["ended_at"]) != pointer.ended_at):
        raise ValueError("Session differs from its selected review")
    if kind == "review":
        source = Review(review_sha256=review["sha256"], passages=tuple(
            ReviewText(kind=item["kind"], element_id=item.get("element_id"),
                       text=item["text"], sha256=item["sha256"])
            for item in review["sources"]))
    elif kind == "plan":
        plan = record.plan
        if plan is None or plan.world_id != world_id:
            raise ValueError("Selected session has no original plan in this World")
        source = OriginalPlan(work_object_id=plan.work_object_id, work_revision_id=plan.work_revision_id,
                              revision_n=plan.revision_n, content_sha256=plan.content_sha256, markdown=plan.markdown)
    else:
        source = Preparation(rosters=None if record.preparation is None else tuple(
            CapturedRoster(scene_id=row.scene_id, template=row.template, title=row.title, names=row.names)
            for row in record.preparation))
    return SessionRecord(world_id=world_id, session=pointer, source=source)


def _passages(source):
    if isinstance(source, Review):
        for passage in source.passages:
            yield passage.kind, passage.text
    elif isinstance(source, OriginalPlan):
        yield "original_plan", source.markdown
    elif source.rosters is not None:
        for roster in source.rosters:
            yield "prepared_roster", "\n".join((roster.title, *roster.names))


# Per selected record. Keep full original text on the host for exact opening.
MAX_VISIBLE_CHARS = 12000


def visible_session_title(pointer):
    # The index clips the heading before Markdown parsing. At its limit
    # an incomplete link can expose a private destination as plain prose.
    if len(pointer.title) >= 240:
        return "Completed session"
    return project_retained_source_markdown(pointer.title).strip() or "Completed session"


def visible_record(record):
    """Expose only the selected record, with local passage numbers and no storage locators."""
    project = project_retained_source_markdown
    source = record.source
    result = dict(kind=source.kind, title=visible_session_title(record.session),
                  ended_at=record.session.ended_at.isoformat(), passages=[], truncated=False)
    if isinstance(source, Preparation):
        result["capture"] = "unknown" if source.rosters is None else "recorded"
    remaining = MAX_VISIBLE_CHARS
    for index, (kind, text) in enumerate(_passages(source)):
        if index >= 64 or remaining <= 0:
            result["truncated"] = True
            break
        projected = project(text)
        if len(projected) > remaining:
            result["truncated"] = True
        result["passages"].append(dict(index=index, kind=kind, text=projected[:remaining]))
        remaining -= len(projected)
    return result


class SessionWitness(Strict):
    record_sha256: Digest
    passage: int = Field(strict=True, ge=0)
    visible_chars: int = Field(strict=True, gt=0, le=12000)
    quote: str = Field(min_length=1)


def witness(record, passage, quote, *, visible_chars=None):
    """Bind a unique visible quote to this record. A quote is not an entailment check."""
    if type(passage) is not int or passage < 0 or not isinstance(quote, str) or not quote.strip():
        raise ValueError("Invalid session passage or quote")
    passages = visible_record(record)["passages"]
    if passage >= len(passages):
        raise ValueError("Session passage was not offered")
    text = passages[passage]["text"]
    if visible_chars is not None:
        if type(visible_chars) is not int or not 0 < visible_chars <= len(text):
            raise ValueError("Invalid visible session passage length")
        text = text[:visible_chars]
    span = unique_quote_span(text, quote)
    if span is None or span[0] == span[1]:
        raise ValueError("Session quote does not locate one visible passage")
    return SessionWitness(record_sha256=canonical_sha256(record), passage=passage,
                          visible_chars=len(text), quote=text[slice(*span)])


def open_witness(record, reference):
    """Reopen the exact visible passage after the caller authorizes the saved turn."""
    if (reference.record_sha256 != canonical_sha256(record)
            or witness(record, reference.passage, reference.quote,
                       visible_chars=reference.visible_chars) != reference):
        raise ValueError("Session citation differs from its selected record")
    view = visible_record(record)
    return {"title": view["title"], "ended_at": view["ended_at"],
            "kind": view["passages"][reference.passage]["kind"], "quote": reference.quote}
