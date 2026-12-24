"""Exact source witnesses, not an entailment judge or citation repair."""

from copy import deepcopy
import re

POLICY = "exact_source_quote_binding_v1"
CURRENT_POLICY = "layout_whitespace_source_quote_binding_v2"
FORMAT = "build_working_draft_answer_v4"
KEY = "source_quote_binding_policy"
WITNESS_KEY = "related_page_quote_policy"
WITNESS_POLICY = "same_read_multiple_quotes_v1"
FORMAT_SUFFIX = "_quotes_v2"
CURRENT_FORMAT_SUFFIX = "_quotes_v3"
KINDS = {
    "SavedFact": ("saved_source_claim", "section_read_ids"),
    "PassageFact": ("source_passage_claim", "passage_handles"),
    "RelatedPageDraftClaim": ("related_page_claim", "read_id"),
}


def enabled(packet):
    value = packet.get(KEY)
    if KEY in packet and value not in (POLICY, CURRENT_POLICY):
        raise ValueError("Unknown source quote binding policy")
    if (
        value in (POLICY, CURRENT_POLICY)
        and packet.get("connected_page_review_policy")
        != "typed_connected_page_review_v1"
    ):
        raise ValueError("Quoted source output requires its frozen Build profile")
    if WITNESS_KEY in packet and (packet[WITNESS_KEY] != WITNESS_POLICY or value not in (POLICY, CURRENT_POLICY)):
        raise ValueError("Unknown or unadmitted related-page quote policy")
    return value in (POLICY, CURRENT_POLICY)


def related_witnesses(packet):
    return enabled(packet) and WITNESS_KEY in packet


def format_suffix(packet):
    enabled(packet)
    if packet.get(KEY) == CURRENT_POLICY:
        return CURRENT_FORMAT_SUFFIX
    return FORMAT_SUFFIX if related_witnesses(packet) else ""


def format_name(name, packet):
    return name + format_suffix(packet)


# Unicode 17 White_Space, exactly 25 code points; Python str.split also drops
# non-White_Space controls U+001C..U+001F. Keep those significant.
# https://www.unicode.org/Public/17.0.0/ucd/PropList.txt
_LAYOUT_WHITESPACE = re.compile(
    "[\u0009-\u000d\u0020\u0085\u00a0\u1680\u2000-\u200a"
    "\u2028\u2029\u202f\u205f\u3000]+"
)


def _fold_layout(value):
    return _LAYOUT_WHITESPACE.sub(" ", value).strip(" ")


def unique_quote_span(text, quote):
    """Locate a verified quote in the original text without guessing between repeats."""
    words = _fold_layout(quote).split(" ")
    pattern = re.compile(_LAYOUT_WHITESPACE.pattern.join(map(re.escape, words)))
    match = pattern.search(text)
    if match is None or pattern.search(text, match.start() + 1) is not None:
        return None
    return match.span()


def projected_page_quote(text, quote):
    """Restore a sentence initial only for a unique whole phrase on this page."""
    if not isinstance(quote, str) or not quote or not "A" <= quote[0] <= "Z":
        return quote
    if len(_fold_layout(quote).split()) < 2 or _fold_layout(quote) in _fold_layout(text):
        return quote
    span = unique_quote_span(text, quote[0].lower() + quote[1:])
    if span is None:
        return quote
    start, end = span
    if start and (text[start - 1].isalnum() or text[start - 1] == "_"):
        return quote
    if end < len(text) and (text[end].isalnum() or text[end] == "_"):
        return quote
    return text[start:end]


def sources(packet):
    from .build_draft_context import resolve_body_aliases

    packet = resolve_body_aliases(packet)
    saved = {}
    rows = [
        *packet.get("exposure", {}).get("saved_sections", []),
        *packet.get("artifact_under_edit", {}).get("sections", []),
    ]
    for row in rows:
        key, body = str(row["read_id"]), row["text"]
        if key in saved and saved[key] != body:
            raise ValueError("Ambiguous saved source quote identity")
        saved[key] = body
    return {
        "saved_source_claim": saved,
        "source_passage_claim": {
            r["handle"]: r["text"] for r in packet.get("opened_passages", [])
        },
        "related_page_claim": {
            str(r["read_id"]): r["markdown"]
            for r in packet.get("related_authored_pages", {}).get("pages", [])
        },
    }


def augment(schema, packet):
    """The raw contract retains familiar claim kinds but requires source witnesses."""
    if not enabled(packet):
        return schema
    for name, (kind, selector) in KINDS.items():
        if name not in schema["$defs"]:
            continue
        definition = schema["$defs"][name]
        definition["properties"]["supporting_quotes"] = {
            "type": "array",
            "items": {"type": "string", "minLength": 1},
            "description": "Exact nonblank contiguous quotes, one per selected source in selector order. Copy from that source only; never from another page.",
        }
        if kind == "related_page_claim" and related_witnesses(packet):
            definition["properties"]["supporting_quotes"].update(minItems=1, description="One or more exact nonblank contiguous quotes from this single selected related page. Every quote must occur in that read_id body; never quote another page.")
        if packet.get(KEY) == CURRENT_POLICY:
            definition["properties"]["supporting_quotes"]["description"] += (
                " Whitespace layout may differ: Unicode whitespace runs match one space. "
                "All other characters, including case, punctuation and hyphens, must remain exact."
            )
        definition["required"].append("supporting_quotes")
        labels = (
            "The current saved page only. Other authored pages require related_page_claim."
            if kind == "saved_source_claim"
            else "Opened World source passages only."
            if kind == "source_passage_claim"
            else "Separately read saved authored pages: "
            + "; ".join(
                str(r["read_id"]) + " = " + r["page"]["title"]
                for r in packet.get("related_authored_pages", {}).get("pages", [])
            )
        )
        definition["properties"][selector]["description"] = labels
    return schema


def validate_and_project(body, packet):
    """Verify exact producer input; never reselect, guess, or edit a citation."""
    if not enabled(packet):
        return body
    if not isinstance(body, dict) or not isinstance(body.get("answer_segments"), list):
        raise ValueError("Quoted source answer requires typed segments")
    projected = deepcopy(body)
    material = sources(packet)
    selectors = {kind: selector for kind, selector in KINDS.values()}
    for segment in projected["answer_segments"]:
        if not isinstance(segment, dict) or segment.get("kind") not in selectors:
            continue
        kind = segment["kind"]
        selected = segment.get(selectors[kind])
        selected = [selected] if kind == "related_page_claim" else selected
        quotes = segment.get("supporting_quotes")
        multiple = kind == "related_page_claim" and related_witnesses(packet)
        validate_selected_quotes(selected,quotes,material[kind],policy=packet.get(KEY),multiple=multiple)
        del segment["supporting_quotes"]
    return projected


def validate_selected_quotes(selected, quotes, material, *, policy, multiple=False):
    """One exact/layout quote rule over the actual selected owner bodies."""
    if policy not in (POLICY,CURRENT_POLICY):
        raise ValueError('Unknown source quote binding policy')
    if (
        not isinstance(selected, list)
        or not selected
        or not isinstance(quotes, list)
        or not quotes
        or not multiple and len(selected) != len(quotes)
    ):
        raise ValueError(
            "Source claim requires one exact quote per selected source"
        )
    identities = [selected[0]] * len(quotes) if multiple else selected
    for identity, quote in zip(identities, quotes):
        text = material.get(identity) if isinstance(identity, str) else None
        if (
            not isinstance(quote, str)
            or not quote.strip()
            or text is None
            or (_fold_layout(quote) not in _fold_layout(text)
                if policy == CURRENT_POLICY else quote not in text)
        ):
            raise ValueError(
                "Source claim quote is absent from its selected source"
            )
