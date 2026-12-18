"""Offline extraction for already authorized, size-limited player PDFs.

Annotation order is source order, never evidence of a sentence continuation.
A region review supplies its own reading order within each page. Keep malformed
but readable passages outside the set of citable spans.
"""

from collections import Counter
from dataclasses import asdict, dataclass
from hashlib import sha256
from io import BytesIO
import json

import pypdf
from pypdf.generic import ArrayObject, DictionaryObject, TextStringObject

from src.contracts.character_interpretation import (
    Evidence,
    Extractor,
    Name,
    Record,
    Region,
    Source,
    Span,
    Widget,
)


class ReviewedRegion(Record):
    page: int
    path: tuple[Name, ...]
    text: str
    locator: Region


class VisualReview(Record):
    source: Source
    regions: tuple[ReviewedRegion, ...]


@dataclass(frozen=True)
class ExceptionText:
    page: int | None
    reason: str
    text: str = ""


@dataclass(frozen=True)
class Extraction:
    evidence: Evidence
    unresolved: tuple[ExceptionText, ...]

    @property
    def input_digest(self):
        payload = self.evidence.model_dump(mode="json", by_alias=True)
        payload["unresolved"] = [asdict(item) for item in self.unresolved]
        raw = json.dumps(
            payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        )
        return sha256(raw.encode()).hexdigest()


def _field(widget):
    """Resolve inherited values and fully qualified field names, child first."""
    names = []
    value = kind = options = None
    invalid = False
    seen = set()
    node = widget
    while True:
        if (
            not isinstance(node, DictionaryObject)
            or id(node) in seen
            or len(seen) >= 64
        ):
            invalid = True
            break
        seen.add(id(node))
        if "/T" in node:
            name = node["/T"]
            if not isinstance(name, TextStringObject) or not name.strip():
                invalid = True
            names.append(str(name))
        if value is None and "/V" in node:
            value = node["/V"]
        if kind is None and "/FT" in node:
            kind = node["/FT"]
        if options is None and "/Opt" in node:
            options = node["/Opt"]
        if "/Parent" not in node:
            break
        node = node["/Parent"]
    return (() if invalid else tuple(reversed(names))), kind, value, options


def _readable(value, options):
    values = value if isinstance(value, ArrayObject) else [value]
    parts = [str(v) for v in values if isinstance(v, TextStringObject)]
    if isinstance(options, ArrayObject):
        for option in options:
            if (
                isinstance(option, ArrayObject)
                and len(option) == 2
                and option[0] in values
                and isinstance(option[1], TextStringObject)
            ):
                parts.append(str(option[1]))
    return "\n".join(parts)


def _span(page, ordinal, path, locator, text):
    identity = json.dumps([page, locator.model_dump()], sort_keys=True)
    return Span(
        id=sha256(identity.encode()).hexdigest(),
        page=page,
        ordinal=ordinal,
        path=path,
        locator=locator,
        text=text,
    )


def _widget_spans(page, number, spans, issues):
    counts = Counter()
    annotations = page["/Annots"] if "/Annots" in page else []
    if not isinstance(annotations, (list, ArrayObject)):
        raise ValueError("Invalid annotations")
    for ref in annotations:
        raw = ""
        try:
            item = ref.get_object()
            if item.get("/Subtype") != "/Widget":
                continue
            if "/V" in item and isinstance(item["/V"], TextStringObject):
                raw = str(item["/V"])
            names, kind, value, options = _field(item)
            raw = _readable(value, options)
            if not names:
                issues.append(ExceptionText(number, "malformed-widget", raw))
                continue
            if kind != "/Tx" or (
                value is not None and not isinstance(value, TextStringObject)
            ):
                issues.append(ExceptionText(number, "unsupported-widget", raw))
                continue
            field = ".".join(names)
            locator = Widget(field=field, occurrence=counts[field])
            spans.append(
                _span(
                    number,
                    len(spans),
                    names[:-1],
                    locator,
                    "" if value is None else str(value),
                )
            )
            counts[field] += 1
        except Exception:
            # Broken indirect objects can raise parser-specific exceptions.
            # Do not forward parser messages or discard the next annotation.
            issues.append(ExceptionText(number, "malformed-widget", raw))


def extract_evidence(
    pdf: bytes, source: Source, *, review: VisualReview | None = None
) -> Extraction:
    """Use reviewed regions as an alternative transcription of the entire PDF."""
    if sha256(pdf).hexdigest() != source.sha256 or (
        review is not None and review.source != source
    ):
        raise ValueError("Mismatched evidence source")
    spans = []
    issues = []
    try:
        if not pdf.startswith(b"%PDF-"):
            raise ValueError("Invalid PDF header")
        reader = pypdf.PdfReader(BytesIO(pdf), strict=True)
        total = len(reader.pages)
    except Exception:
        total = 0
    if not total:
        issues.append(ExceptionText(None, "unreadable-pdf"))
    if review is not None:
        seen = set()
        for region in review.regions:
            key = (region.page, region.locator)
            if (
                not 1 <= region.page <= total
                or key in seen
                or (spans and region.page < spans[-1].page)
            ):
                issues.append(
                    ExceptionText(
                        region.page, "invalid-region-order-or-location", region.text
                    )
                )
                continue
            seen.add(key)
            spans.append(
                _span(region.page, len(spans), region.path, region.locator, region.text)
            )
        represented = {s.page for s in spans}
        for number in range(1, total + 1):
            if number not in represented:
                issues.append(ExceptionText(number, "needs-visual-review"))
    else:
        for number in range(1, total + 1):
            before = len(spans)
            try:
                page = reader.pages[number - 1]
                try:
                    _widget_spans(page, number, spans, issues)
                except Exception:
                    issues.append(ExceptionText(number, "malformed-annotations"))
                if not any(s.text.strip() for s in spans[before:]):
                    issues.append(
                        ExceptionText(
                            number, "needs-visual-review", page.extract_text() or ""
                        )
                    )
            except Exception:
                issues.append(ExceptionText(number, "unreadable-page"))
    evidence = Evidence(
        schema="evidence/v1",
        source=source,
        extractor=Extractor(
            method="reviewed-regions" if review is not None else "widgets",
            version=f"1/pypdf-{pypdf.__version__}",
        ),
        spans=tuple(spans),
    )
    return Extraction(evidence, tuple(issues))
