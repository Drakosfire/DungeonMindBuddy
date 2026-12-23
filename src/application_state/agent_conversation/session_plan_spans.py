"""Optional exact quotations derived from an already authorized writer projection."""

import re

from .source_quote_binding import unique_quote_span

FORMAT = "surface_native_evidence_selectors_v14"

_STRUCTURE = re.compile(
    r"#{1,6} [^\n]+|<!-- dmb-playable-element:v2 kind=(?:beat|scene) id=[\w:-]+ -->"
)


def plan_body_options(packet: dict) -> dict[str, str]:
    """Map local passage IDs to sole short body lines. Never repair a submitted quote.

    Callers must derive the packet from the original execution and bind a selected
    line through the usual record witness. These IDs have no cross-turn authority.
    """
    options = {}
    for index, row in enumerate(packet["records"]):
        if row["kind"] != "plan" or row.get("truncated") is not False or "status" in row:
            continue
        if len(row["passages"]) != 1:
            continue
        passage = row["passages"][0]
        key = f"record{index}.0"
        if passage["kind"] != "original_plan" or passage["selection_id"] != key:
            continue
        text = passage["text"]
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        body = [line for line in lines if not _STRUCTURE.fullmatch(line)]
        if len(body) != 1 or body[0].startswith(("#", "<")) or len(body[0]) > 256:
            continue
        span = unique_quote_span(text, body[0])
        if span and text[slice(*span)] == body[0]:
            options[key] = body[0]
    return options


def world_version(work, rules, evidence, execution, *, direct, retained=False, actual=None):
    """Retained v2 stays literal. Revision offers take precedence over new choices."""
    from .revision_offer import enabled

    if (direct or rules.lookups or not work.get("completed_sessions")
            or (retained and actual != FORMAT) or enabled(work, rules, evidence, execution)):
        return 2
    return 14 if plan_body_options(work["completed_sessions"]) else 2
