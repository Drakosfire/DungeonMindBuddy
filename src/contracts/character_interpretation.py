"""Private, revision-scoped character evidence. No game rules or persistence."""

from collections import Counter
from graphlib import TopologicalSorter
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Name = Annotated[str, StringConstraints(pattern=r"\S")]
Digest = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
Index = Annotated[int, Field(ge=0)]
Ref = Name | tuple[Name, Index, Index]
Refs = Annotated[tuple[Ref, ...], Field(min_length=1)]


class Record(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, serialize_by_alias=True
    )


class Source(Record):
    managed_world: Name
    native_world: Name
    pc: Name
    sha256: Digest
    revision: Annotated[int, Field(gt=0)] | None = None
    draft: Name | None = None

    @model_validator(mode="after")
    def pinned(self) -> Self:
        if (self.draft is None) == (self.revision is None):
            raise ValueError("Expected either a revision or a draft")
        return self


class Extractor(Record):
    method: Name
    version: Name


class Widget(Record):
    field: Name
    occurrence: Index


class Region(Record):
    rectangle: tuple[float, float, float, float]

    @model_validator(mode="after")
    def bounds(self) -> Self:
        x, y, width, height = self.rectangle
        if not (0 <= x < x + width <= 1 and 0 <= y < y + height <= 1):
            raise ValueError("Invalid page rectangle")
        return self


class Span(Record):
    id: Name
    page: Annotated[int, Field(gt=0)]
    path: tuple[Name, ...]
    ordinal: Index
    text: str
    locator: Widget | Region


def unique(values):
    seen = set()
    for value in values:
        if value in seen:
            raise ValueError("Duplicate local identity")
        seen.add(value)
    return seen


class Evidence(Record):
    schema_id: Literal["evidence/v1"] = Field(alias="schema")
    source: Source
    extractor: Extractor
    spans: tuple[Span, ...]

    @model_validator(mode="after")
    def ordered(self) -> Self:
        unique(span.id for span in self.spans)
        unique((span.page, span.locator) for span in self.spans)
        counts = Counter()
        for span in self.spans:
            if isinstance(span.locator, Widget):
                key = span.page, span.locator.field
                if span.locator.occurrence != counts[key]:
                    raise ValueError("Unexpected widget occurrence")
                counts[key] += 1
        for a, b in zip(self.spans, self.spans[1:]):
            if a.ordinal >= b.ordinal or a.page > b.page:
                raise ValueError("Out of order spans")
        return self


class Resolver:
    def __init__(self, evidence: Evidence):
        self.spans = {span.id: span.text for span in evidence.spans}

    def resolve(self, ref: Ref) -> str:
        key = ref if isinstance(ref, str) else ref[0]
        if key not in self.spans:
            raise ValueError("Foreign span")
        text = self.spans[key]
        if isinstance(ref, str):
            if text.strip():
                raise ValueError("Only blank fields support locator-only references")
            return text
        _, start, end = ref
        if not 0 <= start < end <= len(text):
            raise ValueError("Invalid evidence range")
        return text[start:end]


class Expression(Record):
    expression: Name


class Fact(Record):
    key: Name
    state: Literal["known", "blank", "unknown", "inapplicable", "conflicting"]
    printed: str
    refs: Refs
    value: int | Name | Expression | None = None
    unit: Name | None = None

    @model_validator(mode="after")
    def typed(self) -> Self:
        if self.state != "known" and self.value is not None:
            raise ValueError("Only known facts can carry values")
        return self


Role = Literal[
    "statistic",
    "resource",
    "capability",
    "trait",
    "collection",
    "option",
    "reference",
    "passage",
]


class Entry(Record):
    id: Name
    label: Name
    roles: Annotated[tuple[Role, ...], Field(min_length=1)]
    refs: Refs
    facts: tuple[Fact, ...]

    @model_validator(mode="after")
    def distinct_roles(self) -> Self:
        unique(self.roles)
        return self


class Link(Record):
    id: Name
    kind: Literal[
        "contains", "grants", "spends", "restores", "requires", "alternate-description"
    ]
    origin: Name = Field(alias="from")
    to: Name
    facts: tuple[Fact, ...]
    refs: Refs

    @model_validator(mode="after")
    def separate_recovery(self) -> Self:
        if self.kind == "restores":
            keys = unique(f.key for f in self.facts)
            if not {"amount", "trigger"} <= keys:
                raise ValueError(
                    "Each recovery requires its own trigger and amount state"
                )
        return self


class Unresolved(Record):
    reason: Name
    refs: Refs
    candidates: tuple[Name, ...]


class Interpreter(Extractor):
    settings_digest: Digest


class Interpretation(Record):
    schema_id: Literal["interpretation/v1"] = Field(alias="schema")
    source: Source
    input_digest: Digest = Field(alias="inputDigest")
    interpreter: Interpreter
    version: Name
    review: Literal["draft", "accepted", "superseded"]
    entries: tuple[Entry, ...]
    links: tuple[Link, ...]
    unresolved: tuple[Unresolved, ...]

    @model_validator(mode="after")
    def local(self) -> Self:
        ids = unique(e.id for e in self.entries)
        unique([*ids, *(link.id for link in self.links)])
        graph = TopologicalSorter()
        for link in self.links:
            if link.origin not in ids or link.to not in ids:
                raise ValueError("Dangling link")
            if link.kind == "contains":
                graph.add(link.to, link.origin)
        graph.prepare()
        for issue in self.unresolved:
            if not unique(issue.candidates) <= ids:
                raise ValueError("Foreign candidate")
        return self


class Group(Record):
    id: Name
    label: Name
    entries: tuple[Name, ...]
    layout: Literal["list", "rows", "metrics", "detail", "prose"]


class View(Record):
    schema_id: Literal["view/v1"] = Field(alias="schema")
    version: Name
    groups: tuple[Group, ...]


class CharacterReading(Record):
    evidence: Evidence
    interpretation: Interpretation
    view: View

    @model_validator(mode="after")
    def references(self) -> Self:
        reading = self.interpretation
        if (
            reading.source != self.evidence.source
            or self.view.version != reading.version
        ):
            raise ValueError("Mismatched source or version")
        ids = {entry.id for entry in reading.entries}
        unique(group.id for group in self.view.groups)
        for group in self.view.groups:
            if not unique(group.entries) <= ids:
                raise ValueError("Foreign view entry")

        resolver = Resolver(self.evidence)
        remaining = set(resolver.spans)

        def check(refs: Refs):
            for ref in refs:
                resolver.resolve(ref)
                remaining.discard(ref if isinstance(ref, str) else ref[0])

        for item in (*reading.entries, *reading.links):
            check(item.refs)
            for fact in item.facts:
                check(fact.refs)
        for issue in reading.unresolved:
            check(issue.refs)
        if remaining:
            raise ValueError("Unreferenced source spans")
        return self
