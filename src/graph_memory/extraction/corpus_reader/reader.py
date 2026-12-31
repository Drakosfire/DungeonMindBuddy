"""Run the corpus reader for already authorized, immutable source revisions."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
import hashlib
import json

from graph_memory.graph_reference_text import corpus_source_lines

from . import admission, profiles

MODEL = "gpt-6.1-terra"
REFERENCE_HISTORY_BYTES = 32 * 1024


@dataclass(frozen=True)
class Source:
    world: str
    campaign: str | None
    document: str
    revision: str
    digest: str
    ordinal: int
    recap: bool
    markdown: str


@dataclass(frozen=True)
class Passage:
    source: Source
    start: int
    end: int
    text: str


@dataclass(frozen=True)
class Result:
    active: Source
    passages: dict[str, Passage]
    admission: admission.Admission
    responses: tuple[dict, ...]


def _lines(s: Source):
    raw = s.markdown.encode()
    if (
        not all((s.world, s.document, s.revision))
        or hashlib.sha256(raw).hexdigest() != s.digest
        or type(s.ordinal) is not int
        or s.ordinal < 1
        or type(s.recap) is not bool
        or s.recap
        and not s.campaign
    ):
        raise ValueError("Invalid source revision")
    alias = str(s.ordinal) if s.recap else f"W{s.ordinal}"
    lines = {}
    offset = 0
    for i, text in enumerate(corpus_source_lines(s.markdown), 1):
        end = offset
        while end < len(raw) and raw[end] not in (10, 13):
            end += 1
        if text.strip():
            lines[f"{alias}.{i}"] = Passage(s, offset, end, text)
        offset = end + (2 if raw[end : end + 2] == b"\r\n" else 1)
    if not lines:
        raise ValueError("No source content")
    return lines


def _display(passages):
    return {k: v.text for k, v in passages.items()}


def _section(lines):
    return "".join(f"{k} {p.text}\n" for k, p in lines.items())


def _history(active: Source, earlier: Sequence[Source]):
    seen = {active.document}
    limit = active.ordinal
    sections = []
    remaining = REFERENCE_HISTORY_BYTES
    for prev in sorted(earlier, key=lambda p: p.ordinal, reverse=True):
        if (
            (prev.world, prev.campaign, prev.recap)
            != (active.world, active.campaign, active.recap)
            or prev.ordinal >= limit
            or prev.document in seen
        ):
            raise ValueError("Duplicate or out-of-scope history")
        limit = prev.ordinal
        seen.add(prev.document)
        lines = _lines(prev)
        if not active.recap:
            size = len(_section(lines).encode())
            if size > remaining:
                continue
            remaining -= size
        sections.append(lines)
    return {k: v for block in reversed(sections) for k, v in block.items()}


def reference_window(active, candidates):
    """Input order is oldest first. Pin only selected documents with compact request aliases."""
    if active.recap:
        raise ValueError("Expected Worldbuilding input")
    ordered = []
    for item in candidates:
        if (item.world, item.campaign, item.recap) != (
            active.world,
            active.campaign,
            False,
        ):
            raise ValueError("Foreign reference")
        if any(line.strip() for line in corpus_source_lines(item.markdown)):
            ordered.append(replace(item, ordinal=len(ordered) + 1))
    history = _history(replace(active, ordinal=len(ordered) + 1), ordered)
    selected = {p.source.document for p in history.values()}
    compact = [
        replace(item, ordinal=n)
        for n, item in enumerate((s for s in ordered if s.document in selected), 1)
    ]
    return replace(active, ordinal=len(compact) + 1), compact


def _request(instructions, data, schema=None):
    fmt = (
        {"type": "json_object"}
        if schema is None
        else {"type": "json_schema", "name": "recap", "strict": True, "schema": schema}
    )
    return dict(
        model=MODEL,
        reasoning={"effort": "low"},
        store=False,
        instructions=instructions,
        input=data
        if isinstance(data, str)
        else json.dumps(data, ensure_ascii=False, separators=(",", ":")),
        text={"format": fmt},
    )


def read(
    active: Source, earlier: Sequence[Source], *, respond: Callable[[dict], dict]
) -> Result:
    """The owner supplies authorized earlier sources and retains each request and reply before proceeding."""
    current = _lines(active)
    history = _history(active, earlier)
    responses = []

    def ask(*args):
        raw = respond(_request(*args))
        responses.append(raw)
        return admission.decode(raw, MODEL)

    if active.recap:
        visible = _display(current)
        needs = ask(profiles.QUESTIONS, {"current": visible}, profiles.QUESTION_SCHEMA)
        data = {
            "current": visible,
            "history": _display(history),
            "questions": admission.cues(needs, current),
        }
        answer = ask(profiles.RECAP, data, profiles.RECAP_SCHEMA)
        result = admission.recap(answer, current, history)
    else:
        prompt = profiles.REFERENCE + "\n" + json.dumps(profiles.REFERENCE_SCHEMA)
        data = (
            "Return one JSON object.\nEarlier documents\n"
            + _section(history)
            + "\nCurrent document\n"
            + _section(current)
        )
        answer = ask(prompt, data)
        result = admission.reference(answer, current, history)
    return Result(active, {**history, **current}, result, tuple(responses))
