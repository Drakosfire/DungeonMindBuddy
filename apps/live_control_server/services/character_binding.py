"""Read-only capability projection. The caller must authorize the Players pin."""

from hashlib import sha256
from pathlib import Path
import re
from typing import Literal

from pydantic import Field, model_validator

from apps.live_control_server.services import character_storage
from apps.live_control_server.services.character_review import History, replay
from contracts.character_interpretation import Digest, Name, Record, Source, Widget


class Row(Record):
    name_prefix: Name
    name: Name
    reference_prefix: Name
    reference: Name
    context_prefix: Name
    context_field: Name


class Number(Record):
    field: Name
    scope: Literal["document", "page"]
    minimum: int
    maximum: int


class Support(Record):
    key: Name
    value: int
    context: Name
    requires: dict[Name, Name] = Field(min_length=1)


class Profile(Record):
    format: Literal["sheet-binding.v1"] = Field(alias="schema")
    definition: Digest
    ability: Name
    book: Name
    page: int = Field(gt=0)
    row: Row
    numbers: dict[Name, Number] = Field(min_length=1)
    supported: Support
    choice: Name
    variants: list[Name] = Field(min_length=2)

    @model_validator(mode="after")
    def distinct(self):
        keys = [*self.numbers, self.choice, self.supported.key]
        if len(set(keys)) != len(keys) or len(set(self.variants)) != len(self.variants):
            raise ValueError("Duplicate profile keys")
        if any(n.minimum > n.maximum for n in self.numbers.values()):
            raise ValueError("Invalid numeric bounds")
        return self


class Input(Record):
    value: int
    spans: tuple[Name, ...] = Field(min_length=1)


class Binding(Record):
    source: Source
    version: Digest
    profile: Digest
    definition: Digest
    ability: Name
    book: Name
    page: int
    identity: tuple[Name, ...]
    inputs: dict[Name, Input]
    gaps: dict[Name, Name]
    choices: dict[Name, tuple[Name, ...]]


class Gap(ValueError):
    pass


def _one(items):
    if not items:
        raise Gap("missing")
    if len(items) != 1:
        raise Gap("ambiguous")
    return items[0]


def _id(ref):
    return ref if isinstance(ref, str) else ref[0]


class _Fields:
    def __init__(self, history, reading):
        self.spans = [
            s for s in reading.evidence.spans if isinstance(s.locator, Widget)
        ]
        self.entries = reading.interpretation.entries
        originals = {e.id: e for e in history.original.reading.interpretation.entries}
        self.disputed = {
            _id(ref) for e in self.entries if originals.get(e.id) != e for ref in e.refs
        }
        self.disputed.update(
            _id(ref)
            for issue in reading.interpretation.unresolved
            if issue.reason not in ("Review source wording", "Heading without content")
            for ref in issue.refs
        )

    def field(self, key, page=None):
        s = _one(
            [
                s
                for s in self.spans
                if s.locator.field == key and (page is None or s.page == page)
            ]
        )
        if s.id in self.disputed:
            raise Gap("review")
        if not s.text.strip():
            raise Gap("blank")
        return s

    def identify(self, row):
        pattern = re.compile(re.escape(row.name_prefix) + r"([0-9]+)")
        found = [
            (s, m[1])
            for s in self.spans
            if s.text.strip() == row.name and (m := pattern.fullmatch(s.locator.field))
        ]
        match, index = _one(found)
        page = match.page
        name = self.field(match.locator.field, page)
        reference = self.field(row.reference_prefix + index, page)
        context = self.field(row.context_prefix + index, page)
        header = self.field(row.context_field, page)
        if (
            reference.text.strip() != row.reference
            or context.text.strip() != header.text.strip()
        ):
            raise Gap("conflicting")
        return page, header.text.strip(), (name.id, reference.id, context.id, header.id)

    def number(self, spec, page):
        span = self.field(spec.field, page if spec.scope == "page" else None)
        fact = _one(
            [
                f
                for e in self.entries
                for f in e.facts
                if f.key == "value" and any(_id(r) == span.id for r in f.refs)
            ]
        )
        if (
            fact.state != "known"
            or type(fact.value) is not int
            or fact.printed != span.text.strip()
            or not spec.minimum <= fact.value <= spec.maximum
        ):
            raise Gap("invalid")
        return Input(value=fact.value, spans=(span.id,))

    def capacity(self, spec, page, context, identity):
        if context != spec.context:
            raise Gap("unsupported context")
        refs = list(identity[2:])
        for key, expected in spec.requires.items():
            s = self.field(key, page)
            if s.text.strip() != expected:
                raise Gap("unsupported layout")
            refs.append(s.id)
        return Input(value=spec.value, spans=tuple(refs))


def project(
    history: History, source: Source, version: str, data: bytes, *, trusted_digest: str
):
    """Offline projection for a trusted history and independently reviewed profile."""
    if sha256(data).hexdigest() != trusted_digest:
        raise ValueError("Profile changed")
    profile = Profile.model_validate_json(data)
    reading = replay(history)
    if (
        reading.interpretation.review != "accepted"
        or source.revision is None
        or reading.evidence.source != source
        or reading.interpretation.version != version
    ):
        raise ValueError("Expected the pinned accepted reading")
    fields = _Fields(history, reading)
    inputs, gaps, identity = {}, {}, ()
    try:
        page, context, identity = fields.identify(profile.row)
    except Gap as error:
        gaps["identity"] = str(error)
    else:
        for key, spec in profile.numbers.items():
            try:
                inputs[key] = fields.number(spec, page)
            except Gap as error:
                gaps[key] = str(error)
        supported = profile.supported
        try:
            inputs[supported.key] = fields.capacity(supported, page, context, identity)
        except Gap as error:
            gaps[supported.key] = str(error)
    return Binding(
        source=source,
        version=version,
        profile=trusted_digest,
        definition=profile.definition,
        ability=profile.ability,
        book=profile.book,
        page=profile.page,
        identity=identity,
        inputs=inputs,
        gaps=gaps,
        choices={profile.choice: tuple(profile.variants)} if identity else {},
    )


def load_binding(pin: character_storage.Pin, *, source: Source, version: str):
    """Read the latest accepted interpretation of this exact revision only."""
    if (
        source.managed_world,
        source.native_world,
        source.pc,
        source.revision,
    ) != pin.params()[:4]:
        raise ValueError("Sheet pin mismatch")
    pair = character_storage.load(pin)
    if pair is None:
        raise ValueError("No accepted reading")
    return project(
        pair[0],
        source,
        version,
        Path(__file__).with_name("companion.binding.json").read_bytes(),
        trusted_digest="afdf83400a5ecd31d7f0b90f72e8131bfb5f4f0a50aeac183046d7f20cb66322",
    )
