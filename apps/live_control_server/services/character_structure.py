"""Conservative draft from printed structure. Never infer activation or availability."""

from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import re

from apps.live_control_server.services.character_evidence import (
    Extraction,
    ExceptionText,
)
from src.contracts.character_interpretation import (
    CharacterReading,
    Entry,
    Fact,
    Group,
    Interpretation,
    Interpreter,
    Link,
    Span,
    Unresolved,
    View,
    Widget,
)

VERSION = "structure-v1"
HEADING = re.compile(r"={3,}([^=]+)={3,}")
USAGE = re.compile(r"(.{1,100}?)\s*[•·]\s*([0-9]{1,9})\s*/\s*(\S.{0,70})")
METRIC = re.compile(r"([+-]?[0-9]{1,12})")
NAMED = re.compile(r"(.{1,100}?)\s+[-–—]\s+\S")
OPTION = re.compile(r"[^\W\d_][\w'’ -]{0,70}")
BULLET = re.compile(r"\*\s+\S")


def _blocks(text):
    """Yield heading or content boundaries in original Unicode offsets."""
    start = None
    end = offset = 0
    previous_blank = False
    feature = False
    for raw in text.splitlines(keepends=True):
        line = raw.strip()
        left = offset + len(raw) - len(raw.lstrip())
        offset += len(raw)
        if not line:
            previous_blank = True
            continue
        heading = HEADING.fullmatch(line)
        if heading and not heading[1].strip():
            heading = None
        bullet = bool(BULLET.match(line))
        new = (
            heading
            or bullet
            or (
                not feature
                and (USAGE.fullmatch(line) or (previous_blank and NAMED.match(line)))
            )
        )
        if start is not None and new:
            yield None, start, end
            start = None
        if heading:
            yield heading[1].strip(), left, left + len(line)
            feature = False
        else:
            if start is None:
                start = left
                feature = bullet
            end = left + len(line)
        previous_blank = False
    if start is not None:
        yield None, start, end


def _options(text):
    """Only a delimited label or a separate title followed by a list."""
    head = re.match(r"([^\r\n:]{1,80}?)(?::[ \t]*|[ \t]*\r?\n[ \t]*)", text)
    if not head or not head[1].strip():
        return None
    items = []
    for item in re.finditer(r"[^,]+", text[head.end() :]):
        label = item[0].strip()
        if not OPTION.fullmatch(label):
            return None
        pos = head.end() + item.start() + len(item[0]) - len(item[0].lstrip())
        items.append((label, pos))
    if len(items) < 3 or len(items) != text.count(",") + 1:
        return None
    return head[1].strip(), items


def _label(span):
    if isinstance(span.locator, Widget):
        return span.locator.field
    return span.path[-1] if span.path else f"Page {span.page}"


class _Draft:
    def __init__(self):
        self.entries = []
        self.groups = []
        self.links = []
        self.issues = []
        self.blanks = []

    def add(self, label, refs, role, facts=()):
        item = Entry(
            id=f"e{len(self.entries)}",
            label=label,
            roles=(role,),
            refs=refs,
            facts=facts,
        )
        self.entries.append(item)
        return item

    def group(self, label, layout, ids):
        if not ids:
            return
        self.groups.append(
            Group(
                id=f"g{len(self.groups)}",
                label=label,
                layout=layout,
                entries=tuple(ids),
            )
        )

    def flag(self, reason, entry):
        self.issues.append(
            Unresolved(reason=reason, refs=entry.refs, candidates=(entry.id,))
        )

    def block(self, span: Span, start, end, options, section=None):
        text = span.text[start:end]
        refs = ((span.id, start, end),)
        first = text.splitlines()[0].strip()
        if METRIC.fullmatch(text):
            value = Fact(
                key="value", state="known", printed=text, value=int(text), refs=refs
            )
            return self.add(_label(span), refs, "statistic", (value,))
        if options:
            label, items = options
            parent = self.add(label, refs, "collection")
            ids = []
            for name, pos in items:
                option = self.add(
                    name, ((span.id, start + pos, start + pos + len(name)),), "option"
                )
                ids.append(option.id)
                self.links.append(
                    Link(
                        id=f"l{len(self.links)}",
                        kind="contains",
                        **{"from": parent.id},
                        to=option.id,
                        refs=option.refs,
                        facts=(),
                    )
                )
            self.group(f"{section} / {label}" if section else label, "list", ids)
            return parent
        usage = USAGE.fullmatch(first)
        if usage and usage[1].strip():
            fact = Fact(
                key="printed_usage",
                state="known",
                printed=first[usage.start(2) :],
                refs=((span.id, start + usage.start(2), start + len(first)),),
            )
            item = self.add(usage[1].strip(), refs, "passage", (fact,))
            self.flag("Remaining uses and recovery require review", item)
            return item
        if BULLET.match(first):
            title = first[1:].split("•", 1)[0].strip()
            item = self.add(title or first, refs, "trait")
        elif match := NAMED.match(first):
            item = self.add(match[1].strip(), refs, "passage")
        else:
            item = self.add(_label(span), refs, "passage")
        self.flag(
            "Incomplete text"
            if "..." in text or "…" in text
            else "Review source wording",
            item,
        )
        return item

    def read(self, span):
        if not span.text.strip():
            blank = Fact(key="value", state="blank", printed=span.text, refs=(span.id,))
            item = self.add(_label(span), (span.id,), "statistic", (blank,))
            self.blanks.append(item.id)
            return
        group = " / ".join(span.path) or _label(span)
        if METRIC.fullmatch(span.text.strip()):
            start = len(span.text) - len(span.text.lstrip())
            entry = self.block(span, start, len(span.text.rstrip()), None)
            self.group(group, "metrics", [entry.id])
            return
        ids = []
        section = " / ".join(span.path)
        title = None
        for heading, start, end in _blocks(span.text):
            if heading:
                if title:
                    self.issues.append(
                        Unresolved(
                            reason="Heading without content",
                            refs=(title,),
                            candidates=(),
                        )
                    )
                self.group(group, "rows", ids)
                section = group = heading
                ids = []
                title = (span.id, start, end)
                continue
            title = None
            # A collection owns its own list and must not reorder prior rows.
            text = span.text[start:end]
            first = text.splitlines()[0].strip()
            options = (
                None
                if BULLET.match(first) or USAGE.fullmatch(first)
                else _options(text)
            )
            if options:
                self.group(group, "rows", ids)
                ids = []
            entry = self.block(span, start, end, options, section)
            if "collection" not in entry.roles:
                ids.append(entry.id)
        self.group(group, "rows", ids)
        if title:
            self.issues.append(
                Unresolved(
                    reason="Heading without content", refs=(title,), candidates=()
                )
            )


@dataclass(frozen=True)
class StructureDraft:
    reading: CharacterReading
    exceptions: tuple[ExceptionText, ...]


def interpret(extraction: Extraction) -> StructureDraft:
    draft = _Draft()
    for span in extraction.evidence.spans:
        draft.read(span)
    draft.group("Blank fields", "metrics", draft.blanks)
    labels = Counter(
        e.label.casefold()
        for e in draft.entries
        if "passage" in e.roles or "trait" in e.roles
    )
    for item in draft.entries:
        if labels[item.label.casefold()] > 1 and (
            "passage" in item.roles or "trait" in item.roles
        ):
            draft.flag("Repeated label, identity unconfirmed", item)
    digest = extraction.input_digest
    settings = sha256(VERSION.encode()).hexdigest()
    version = sha256((settings + digest).encode()).hexdigest()
    reading = Interpretation(
        schema="interpretation/v1",
        source=extraction.evidence.source,
        inputDigest=digest,
        interpreter=Interpreter(
            method="structure", version=VERSION, settings_digest=settings
        ),
        version=version,
        review="draft",
        entries=tuple(draft.entries),
        links=tuple(draft.links),
        unresolved=tuple(draft.issues),
    )
    result = CharacterReading(
        evidence=extraction.evidence,
        interpretation=reading,
        view=View(schema="view/v1", version=version, groups=tuple(draft.groups)),
    )
    return StructureDraft(result, extraction.unresolved)
