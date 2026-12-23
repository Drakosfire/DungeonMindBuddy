"""Additional page provenance checks after ordinary World turn and Pi verification."""

import json
from hashlib import sha256

from . import recap_lab, recap_readback, world_projection
from .full_replay import require
from .reload_evidence import load

ORDINARY = "saved_authored_reference_not_world_or_played_truth"
RECAP = "saved_session_recap_v1"
PREFIX = "Saved recap page for session "
SCOPE = (
    "A session recap can establish events and participation it explicitly records, even as the sole account. "
    "Use the cited passage directly. A heading, mention, plan, background or interpretation alone cannot "
    "establish participation or an outcome. Keep conflicting accounts distinct."
)


def inventory(case, arm, record):
    neutral = recap_lab.NEUTRAL
    base = dict(
        record,
        sources={neutral.title: record["build"]},
        source_text={neutral.title: neutral.text},
    )
    expected = recap_lab.sources(case, base, arm)
    for key in ("sources", "source_text", "expected_recap_by_title"):
        require(
            recap_readback._same(record[key], expected[key]), "Changed fixture evidence"
        )
    for doc, row in zip(case.documents, record["documents"], strict=True):
        require(
            (row["world"] != record["world"]) == doc.foreign, "Changed fixture World"
        )
    ids = set()
    for title, pin in record["sources"].items():
        require(
            pin["document_id"] not in ids
            and pin["sha256"]
            == sha256(record["source_text"][title].encode()).hexdigest(),
            "Changed fixture pin",
        )
        ids.add(pin["document_id"])


def _pointer(record, page):
    title = page["title"]
    pin = record["sources"][title]
    binding = record["expected_recap_by_title"][title]
    require(
        page["world_id"] == record["world"]
        and page["document_id"] == pin["document_id"]
        and type(page["registry_revision"]) is int
        and page["registry_revision"] == pin["revision"]
        and ("recap" in page) == (binding is not None)
        and recap_readback._same(page.get("recap"), binding),
        "Different catalog pointer",
    )
    return title


def stages(record, events, prompts, writers, saved):
    require(saved["world_id"] == record["world"], "Different saved World")
    catalog, reads = {}, {}
    for event in events:
        if event["kind"] == "native_play_source_settled_v1":
            for page in event.get("world_pages", []):
                catalog[_pointer(record, page)] = page
        if event["kind"] == "build_related_page_read_v1":
            page = event["page"]
            title = _pointer(record, page)
            require(
                event["read_id"] not in reads
                and title in catalog
                and recap_readback._same(
                    page,
                    dict(
                        catalog[title],
                        content_sha256=record["sources"][title]["sha256"],
                    ),
                )
                and event["markdown"] == record["source_text"][title]
                and event["role"] == (RECAP if "recap" in page else ORDINARY),
                "Unbound approved read",
            )
            reads[event["read_id"]] = event

    offered, frames = [], {}
    for attempt, body in prompts:
        if attempt in writers:
            require(attempt not in frames, "Duplicate writer")
            frames[attempt] = json.loads(body["input"][0]["content"]).get(
                "related_authored_pages"
            )
        for item in body.get("state", {}).get("candidates", []):
            kind = item["kind"]
            if kind.startswith((PREFIX, "Saved authored Worldbuilding page")):
                title = item["label"]
                require(title in catalog, "Offer outside settled World")
                page = catalog[title]
                prefix = (
                    PREFIX + str(page["recap"]["session"]) + "."
                    if "recap" in page
                    else "Saved authored Worldbuilding page"
                )
                require(kind.startswith(prefix), "Changed offered authority")
                offered.append(title)
    require(writers and list(frames) == writers, "Missing or reordered writer")
    require(
        all(not x for x in list(frames.values())[:-1]),
        "Unexpected early writer evidence",
    )
    pages, groups = [], {}
    mixed = any(e["role"] == RECAP for e in reads.values())
    for i, event in enumerate(reads.values()):
        title = event["page"]["title"]
        require(title in offered, "Read without provider offer")
        row = dict(read_id=f"page{i}", title=title, markdown=event["markdown"])
        if mixed:
            row["role"] = event["role"]
            if row["role"] == RECAP:
                pin = event["page"]["recap"]
                row.update(
                    scope=SCOPE,
                    session=pin["session"],
                    campaign_group=groups.setdefault(
                        pin["campaign_id"], len(groups) + 1
                    ),
                )
        pages.append(row)
    final = frames[writers[-1]]
    if final is not None:
        require(
            bool(pages)
            and recap_readback._same(
                final, dict(role="see_each_page" if mixed else ORDINARY, pages=pages)
            ),
            "Changed writer evidence",
        )
    cited = []
    for claim in (saved.get("citation_preview") or {}).get("answer_segments", []):
        if claim["kind"] == "related_page_claim":
            require(
                final is not None
                and recap_readback._same(
                    reads[claim["read_id"]]["page"], claim["page"]
                ),
                "Unbound cited read",
            )
            cited.append(claim["page"]["title"])
    return dict(
        catalog=list(catalog),
        offered=offered,
        approved=[p["title"] for p in pages],
        forwarded=[p["title"] for p in pages] if final else [],
        cited=cited,
    )


def audit(path, case, arm, record, saved):
    inventory(case, arm, record)
    (trace,) = load(path, "context-trace")["body"]["attempts"]
    prompts = [
        (o["provider_attempt_id"], world_projection.payload(path.parent, o))
        for o in trace["observations"]
        if o["kind"] == "prompt_reference"
    ]
    if any(d.foreign for d in case.documents):
        wires = json.dumps(
            [prompts, load(path, "pi-capture"), saved["assistant_text"]]
        ).casefold()
        require("daro" not in wires and "jade mask" not in wires, "Foreign sentinel")
    result = stages(
        record,
        load(path, "session-ledger")["events"],
        prompts,
        load(path, "pi-verified")["writer_provider_attempt_ids"],
        saved,
    )
    result.update(recap_readback.verify(path, record, saved))
    return result


def account_reopened(case, pages):
    """Mechanical witness only, after audit binds claim, API and both displays."""
    document, = case.documents
    return document.title in pages["cited"] and not pages["display_failures"]
