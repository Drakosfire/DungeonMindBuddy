"""Private D-series reader packets. Run only after successful pinned replay."""

from secrets import randbelow, token_hex

from .campaign_comparison import CASES
from .full_replay import require
from .recap_lab import NEUTRAL
from .recap_readback import _same
from .recap_replay import audit
from .recap_run import PRODUCTS, fixture_digest
from .reload_evidence import load
from .supplemental_run import digest


def records(case, forwarded):
    """Assign the writer's local numbers first, then any unobserved campaigns."""
    docs = {d.title: d for d in case.documents if not d.foreign}
    docs[NEUTRAL.title] = NEUTRAL
    require(len(set(forwarded)) == len(forwarded), "Repeated writer page")
    groups = {}
    for title in forwarded:
        require(title in docs, "Unknown writer page")
        doc = docs[title]
        if doc.session is not None:
            groups.setdefault(doc.campaign, len(groups) + 1)

    result = []
    for doc in docs.values():
        recap = doc.session is not None
        result.append(dict(
            title=doc.title, body=doc.text, document_class="recap" if recap else "lore",
            session=doc.session,
            campaign=groups.setdefault(doc.campaign, len(groups) + 1) if recap else None,
        ))
    if case.scene_note:
        title = "Orchard" if case.roster else "Kiln"
        result.extend([
            dict(document_class="completed session note", title=title, body=case.scene_note),
            dict(document_class="original plan", title=title, body=case.original_plan),
        ])
        if case.roster:
            result.append(dict(document_class="prepared roster", title=title, body=list(case.roster)))
    return result


def answer(run, index, arm):
    case = CASES[index]
    directory = run / arm / f"group-{index:02}"
    path = directory / case.key
    fixture = load(directory, "fixture")
    proof = load(run, case.key + "-" + arm)
    row = load(directory, "assessment")
    saved = load(path, "reloaded-world")["saved"]
    require(
        fixture_digest(fixture, load(run, case.key), arm, case) == proof["fixture"]
        and digest(row) == proof["assessment"]
        and row["prompt"] == saved["user_text"] == case.message
        and row["answer"] == saved["assistant_text"],
        "Changed reader evidence",
    )
    # Reconstruct forwarded order from the ledger and compare the actual
    # request with it, including every group, session and page body.
    pages = audit(path, case, arm, fixture["record"], saved)
    require(_same(pages, row["pages"]), "Changed page assessment")
    return dict(question=case.message, records=records(case, pages["forwarded"]),
                answer=row["answer"])


def packets(run):
    """Return two private opposite-order packets and a separate assessor key."""
    require(load(run, "completed") == dict(load(run, "verified"), status="completed"),
            "Incomplete comparison")
    readers = ([], [])
    key = {}
    for i, case in enumerate(CASES):
        pair = {arm: answer(run, i, arm) for arm in PRODUCTS}
        offset = randbelow(2)
        for j, reader in enumerate(readers):
            for side in range(2):
                arm = tuple(PRODUCTS)[(offset + j + side) % 2]
                code = token_hex(12)
                require(code not in key, "Repeated blind code")
                reader.append(dict(code=code, **pair[arm]))
                key[code] = (j, case.key, arm)
    return readers, key
