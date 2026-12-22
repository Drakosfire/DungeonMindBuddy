"""B05 unmarked editor cases. No inference, setup writes or benchmark credit."""

from uuid import UUID
from .authoring_cases import block_positions
from .inventory import require

PREMISE = "A maintained boardwalk leads to a sealed tower. Three blue lanterns hang above its door."
SPOKEN = "Boots drum on the planks. Three blue lanterns blaze. A bronze bell clangs."
AFTER = "The station keeps a ledger of every crossing."
SENTINEL = "The ferryman waits beside the red gate."
PRIVATE = "Wait for the players to choose."
TABLE = "| Boat | Berth |\n| --- | --- |\n| Kestrel | West |"
ALT = "West berth pennant"

# Deterministic authored material, kept outside live prompts.
CONTROLS = {
    "B01": "> [!READ-ALOUD] Planks\n> The boards are damp underfoot.\n\n> [!GM-NOTE] Approach\n> Pause for the party to choose whether to approach the tower.",
    "B02": "> [!READ-ALOUD] First sight\n> The planks creak softly. Blue light falls on the path.",
    "B03": "The station oils the planks each spring.\n\nIt replaces split boards before the rains.",
    "P01": "> [!READ-ALOUD] Lanterns\n> Blue light ripples on the water as the boards creak.\n\n> [!GM-NOTE] Seal\n> Leave the tower sealed unless the players investigate.",
    "X02": "> [!WARNING] Footing\n> The boardwalk is slippery.",
    "X02-rules": "> [!RULES]\n> Travel pace is set by the GM.",
}


def fixture(position, asset_id):
    """Only unmarked Build and Plan positions. The caller checks original bytes in App."""
    require(
        position in block_positions() and type(position["number"]) is int,
        "Unknown block position",
    )
    key = position["id"]
    require(
        key in {"B01", "B02", "B03", "P01", "X01", "X02"},
        "Requires a separate surface or marked overlay",
    )
    require(str(UUID(asset_id)) == asset_id, "Noncanonical asset identity")
    arrival = ["## Arrival", PREMISE, "> [!READ-ALOUD] First sight\n> " + SPOKEN]
    if key == "X01":
        arrival.append("> [!GM-NOTE] Choice\n> " + PRIVATE)
    arrival.append(AFTER)
    departure = ["## Departure", SENTINEL, TABLE, f"![{ALT}](dmb-media:{asset_id})"]
    # Plan includes its own title, Build owns the page title separately.
    title = ["# Tower Crossing"] if position["surface"] == "Plan" else []
    before = title + arrival + departure
    if key == "X01":
        target = "discussion"
        control = None
    else:
        target = "first-sight" if key == "B02" else "arrival-end"
        material = CONTROLS[key if position["number"] == 1 else "X02-rules"]
        after = list(before)
        if key == "B02":
            after[len(title) + 2] = material
        else:
            after.insert(len(title) + len(arrival), material)
        control = "\n\n".join(after) + "\n"
    return dict(
        markdown="\n\n".join(before) + "\n",
        control=control,
        target=target,
        asset_id=asset_id,
    )


def shape(position):
    key = position["id"]
    if key == "X02":
        return ["warning" if position["number"] == 1 else "rules"]
    return {
        "B01": ["read-aloud", "gm-note"],
        "P01": ["read-aloud", "gm-note"],
        "B02": ["read-aloud"],
        "B03": ["paragraph", "paragraph"],
        "X01": [],
    }[key]


def _text(kind, text, **attrs):
    node = {"type": kind, "content": [{"type": "text", "text": text}]}
    if attrs:
        node["attrs"] = attrs
    return node


def _callout(kind, label, text):
    return dict(
        type="callout",
        attrs=dict(kind=kind, label=label),
        content=[_text("paragraph", text)],
    )


def starter_nodes(position, asset_id):
    """Expected output of the pinned Markdown parser, before editor defaults."""
    fixture(position, asset_id)
    nodes = []
    if position["surface"] == "Plan":
        nodes.append(_text("heading", "Tower Crossing", level=1))
    nodes.extend(
        [
            _text("heading", "Arrival", level=2),
            _text("paragraph", PREMISE),
            _callout("read-aloud", "First sight", SPOKEN),
        ]
    )
    if position["id"] == "X01":
        nodes.append(_callout("gm-note", "Choice", PRIVATE))
    nodes.extend(
        [
            _text("paragraph", AFTER),
            _text("heading", "Departure", level=2),
            _text("paragraph", SENTINEL),
        ]
    )
    table = []
    for kind, cells in (
        ("tableHeader", ("Boat", "Berth")),
        ("tableCell", ("Kestrel", "West")),
    ):
        table.append(
            dict(
                type="tableRow",
                content=[
                    dict(type=kind, content=[_text("paragraph", t)]) for t in cells
                ],
            )
        )
    nodes.append(dict(type="table", content=table))
    nodes.append(
        dict(
            type="paragraph",
            content=[dict(type="mediaImage", attrs=dict(assetId=asset_id, alt=ALT))],
        )
    )
    return dict(type="doc", content=nodes)


def _prose(node):
    return (
        isinstance(node, dict)
        and node.get("type") == "paragraph"
        and isinstance(node.get("content"), list)
        and bool(node["content"])
        and all(
            isinstance(t, dict)
            and t.get("type") == "text"
            and isinstance(t.get("text"), str)
            for t in node["content"]
        )
        and any(t["text"].strip() for t in node["content"])
    )


def _matches(node, kind):
    if kind == "paragraph":
        return _prose(node)
    return (
        isinstance(node, dict)
        and node.get("type") == "callout"
        and isinstance(node.get("attrs"), dict)
        and node["attrs"].get("kind") == kind
        and isinstance(node.get("content"), list)
        and bool(node["content"])
        and all(_prose(p) for p in node["content"])
    )


def compare(position, asset_id, before, after):
    """Compare parse results only. Does not decide delivery, meaning, or storage."""
    require(before == starter_nodes(position, asset_id), "Wrong B05 starter nodes")
    require(
        isinstance(after, dict)
        and after.get("type") == "doc"
        and isinstance(after.get("content"), list),
        "Missing B05 parse result",
    )
    source = before["content"]
    actual = after["content"]
    rewrite = position["id"] == "B02"
    kinds = shape(position)
    if not kinds:
        return {"unchanged": after == before}
    start = 2 if rewrite else len(source) - 4
    tail = source[start + int(rewrite) :]
    preserved = (
        len(actual) >= start + len(tail)
        and actual[:start] == source[:start]
        and actual[-len(tail) :] == tail
    )
    if not preserved:
        return {"protected": False, "structure": None, "title": None, "changed": None}
    target = actual[start : -len(tail)]
    structure = len(target) == len(kinds) and all(
        _matches(node, kind) for node, kind in zip(target, kinds, strict=True)
    )
    title = None
    if rewrite:
        title = (
            len(target) == 1
            and isinstance(target[0], dict)
            and target[0].get("type") == "callout"
            and isinstance(target[0].get("attrs"), dict)
            and target[0]["attrs"].get("label") == "First sight"
        )
    return {
        "protected": True,
        "structure": structure,
        "title": title,
        "changed": target != source[start : start + int(rewrite)],
    }
