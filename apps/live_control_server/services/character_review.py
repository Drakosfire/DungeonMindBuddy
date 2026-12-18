"""Owner-reviewed overlays. Call only with an authorized server-generated draft."""

from datetime import datetime
from hashlib import sha256
import json
import re
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    AwareDatetime,
    Field,
    StringConstraints,
    model_validator,
)

from apps.live_control_server.services.character_evidence import (
    ExceptionText,
    Extraction,
)
from apps.live_control_server.services.character_structure import StructureDraft
from src.contracts.character_interpretation import (
    CharacterReading,
    Fact,
    Link,
    Name,
    Record,
    Ref,
    Resolver,
)


def _safe(value):
    if "\0" in value:
        raise ValueError("Invalid control character")
    return value


Text = Annotated[
    str, StringConstraints(pattern=r"\S", max_length=512), AfterValidator(_safe)
]
Key = Annotated[
    str, StringConstraints(pattern=r"\S", max_length=128), AfterValidator(_safe)
]


class Rename(Record):
    kind: Literal["label"]
    target: Key
    replacement: Text


class Relation(Record):
    kind: Literal["relation"]
    target: Key
    origin: Key
    destination: Key
    relationship: Literal[
        "spends", "requires", "grants", "alternate-description", "restores"
    ]
    amount: Text | None = None
    trigger: Text | None = None
    condition: Text | None = None

    @model_validator(mode="after")
    def valid(self):
        if self.relationship == "restores" and (not self.trigger or not self.amount):
            raise ValueError("Recovery requires a trigger and amount")
        if self.relationship == "spends" and not self.amount:
            raise ValueError("Provide the printed cost")
        if self.origin == self.destination and self.relationship != "restores":
            raise ValueError("Choose a different destination")
        return self


class Remove(Record):
    kind: Literal["remove"]
    target: Key


class Correction(Record):
    change: Annotated[Rename | Relation | Remove, Field(discriminator="kind")]
    support: Annotated[tuple[Ref, ...], Field(max_length=24)] = ()
    assertion: Text | None = None

    @model_validator(mode="after")
    def grounded(self):
        if not self.support and not self.assertion:
            raise ValueError("Cite the source or provide an owner assertion")
        return self


class Acceptance(Record):
    author: Name
    timestamp: AwareDatetime
    previous: Name | None
    base: Name
    changes: Annotated[tuple[Correction, ...], Field(max_length=256)]


def _digest(payload):
    return sha256(
        json.dumps(
            payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode()
    ).hexdigest()


class Original(Record):
    reading: CharacterReading
    exceptions: tuple[ExceptionText, ...]

    @classmethod
    def from_draft(cls, draft: StructureDraft):
        return cls(reading=draft.reading, exceptions=draft.exceptions)

    @model_validator(mode="after")
    def validate_input(self):
        r = self.reading
        if r.interpretation.review != "draft" or r.evidence.source.revision is None:
            raise ValueError("Expected a draft for a saved revision")
        if (
            Extraction(r.evidence, self.exceptions).input_digest
            != r.interpretation.input_digest
        ):
            raise ValueError("Source evidence changed")
        return self

    @property
    def base(self):
        return _digest(self.model_dump(mode="json", by_alias=True))


class History(Record):
    original: Original
    decisions: tuple[Acceptance, ...] = ()


def _supported(correction, entries, resolver):
    change = correction.change
    if correction.assertion:
        return
    if not isinstance(change, Relation):
        raise ValueError("Confirm the change as an owner assertion")
    source = entries[change.origin]
    for ref in correction.support:
        if isinstance(ref, str) or not any(
            not isinstance(parent, str)
            and parent[0] == ref[0]
            and parent[1] <= ref[1] < ref[2] <= parent[2]
            for parent in source.refs
        ):
            raise ValueError("Cite the affected entry")
    terms = [change.amount, change.trigger, change.condition]
    if change.origin != change.destination:
        terms.append(entries[change.destination].label)
    for term in terms:
        if not term:
            continue
        pattern = re.compile(
            r"(?<![\w.+-])(?<!\d,)" + re.escape(term) + r"(?!\w|[.,]\d)", re.I
        )
        if not any(
            match.end() <= end
            for span, start, end in correction.support
            for match in pattern.finditer(resolver.spans[span], start)
            if match.start() < end
        ):
            raise ValueError("Cite the printed terms or supply an owner assertion")


def _apply(reading, decision):
    current = reading.interpretation
    entries = {item.id: item for item in current.entries}
    links = {item.id: item for item in current.links}
    resolver = Resolver(reading.evidence)
    groups = list(reading.view.groups)

    def detach(link):
        if link.kind != "contains":
            return
        for i, group in enumerate(groups):
            if group.layout == "list" and link.to in group.entries:
                kept = tuple(x for x in group.entries if x != link.to)
                groups[i] = group.model_copy(update={"entries": kept})
                groups.append(
                    type(group)(
                        id=f"detached-{link.id}",
                        label="Ungrouped",
                        layout="rows",
                        entries=(link.to,),
                    )
                )
                return

    seen = set()
    for correction in decision.changes:
        change = correction.change
        key = change.target
        if key in seen:
            raise ValueError("Conflicting corrections to the same target")
        seen.add(key)
        for ref in correction.support:
            resolver.resolve(ref)
        if not isinstance(change, Relation):
            _supported(correction, entries, resolver)
        if isinstance(change, Rename):
            if key not in entries:
                raise ValueError("Unknown entry")
            old = entries[key].label
            if "collection" in entries[key].roles:
                members = {
                    link.to
                    for link in links.values()
                    if link.kind == "contains" and link.origin == key
                }
                for i, group in enumerate(groups):
                    if group.layout == "list" and members.intersection(group.entries):
                        groups[i] = group.model_copy(
                            update={
                                "label": group.label.removesuffix(old)
                                + change.replacement
                            }
                        )
            entries[key] = entries[key].model_copy(update={"label": change.replacement})
        elif isinstance(change, Remove):
            if key not in links:
                raise ValueError("Unknown link")
            detach(links.pop(key))
        else:
            if change.origin not in entries or change.destination not in entries:
                raise ValueError("Unknown link endpoint")
            _supported(correction, entries, resolver)
            if key not in links and not key.startswith("owner-"):
                raise ValueError("Unknown link")
            if key in links:
                detach(links[key])
            if not correction.assertion and not any(
                resolver.resolve(r).strip() for r in correction.support
            ):
                raise ValueError("A blank field cannot support a relationship")
            # Source refs locate the affected passage. The decision records
            # whether the owner supplied an assertion instead of a quotation.
            refs = correction.support or entries[change.origin].refs
            facts = []
            for name in ("amount", "trigger", "condition"):
                value = getattr(change, name)
                if value is not None:
                    facts.append(
                        Fact(
                            key=name,
                            state="known",
                            value=value,
                            printed=" […] ".join(
                                resolver.resolve(r) for r in correction.support
                            ),
                            refs=refs,
                        )
                    )
            links[key] = Link(
                id=key,
                kind=change.relationship,
                **{"from": change.origin},
                to=change.destination,
                refs=refs,
                facts=tuple(facts),
            )
    payload = decision.model_dump(mode="json", by_alias=True)
    digest = _digest([current.input_digest, payload["changes"]])
    version = _digest([digest, payload])
    data = reading.model_dump(mode="json", by_alias=True)
    data["interpretation"].update(
        version=version,
        review="accepted",
        inputDigest=digest,
        entries=[e.model_dump(mode="json", by_alias=True) for e in entries.values()],
        links=[link.model_dump(mode="json", by_alias=True) for link in links.values()],
    )
    data["view"].update(
        version=version, groups=[g.model_dump(mode="json") for g in groups if g.entries]
    )
    return CharacterReading.model_validate_json(json.dumps(data))


def replay(history: History) -> CharacterReading:
    reading = history.original.reading
    previous = None
    base = history.original.base
    for decision in history.decisions:
        if decision.previous != previous or decision.base != base:
            raise ValueError("Review is stale or the underlying draft changed")
        reading = _apply(reading, decision)
        previous = reading.interpretation.version
    return reading


def accept(
    history: History,
    *,
    author: str,
    when: datetime,
    expected: str | None,
    base: str,
    changes: tuple[Correction, ...],
) -> tuple[History, CharacterReading]:
    decision = Acceptance(
        author=author, timestamp=when, previous=expected, base=base, changes=changes
    )
    updated = History(
        original=history.original, decisions=(*history.decisions, decision)
    )
    return updated, replay(updated)
