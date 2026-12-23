"""B05 authoring contracts. This inventory does not authorize execution."""

from hashlib import sha256
import json
import re

from .inventory import EVALS, index, require

PLAN = "e0327a27849a1abd352590c6a971fcd1b329a6eb135e1b78e205cae072f0ce8b"
GROUPS = (
    "semantic-block",
    "PA",
    "initial",
    "DO-IT",
    "conversation-image",
    "long-chat-page",
)
ORIGINS = ("blank-build", "unrelated-build", "world-chat", "adventure-prep", "gm-run")
CONDITIONS = {
    "DO-IT-1": ("named", "unnamed"),
    "DO-IT-2": ("re-anchor",),
    "DO-IT-3": (
        "ambiguous",
        "preview",
        "decline",
        "redirect",
        "stale",
        "revoked",
        "recap-explicit",
        "recap-implicit",
    ),
    "DO-IT-4": ("lost-ack-reload",),
}
SURFACES = {
    "B": "Build",
    "P": "Plan",
    "PL": "Play",
    "I": "Ingest",
    "G": "Graph",
    "H": "Home",
    "C": "Combat Tracker",
    "X": "Build and Plan",
}


def source(group, record):
    path = EVALS.parent / record["source"]
    raw = path.read_bytes()
    digest = PLAN if group in ("PA", "initial", "DO-IT") else record["sha256"]
    require(sha256(raw).hexdigest() == digest, "B05 source drift: " + group)
    return raw.decode()


def inventory():
    history = index("cases")
    result = {}
    for group in GROUPS:
        record = history[group]
        body = source(group, record)
        ids = record["ids"]
        if group in ("conversation-image", "long-chat-page"):
            fixture = json.loads(body)
            require([fixture["id"]] == ids, "B05 journey drift")
            result[group] = {fixture["id"]: fixture}
            continue
        rows = {}
        for line in body.splitlines():
            if not line.startswith("| "):
                continue
            columns = line.strip("| ").split(" | ")
            key = columns[0].split(" — ")[0] if group == "PA" else columns[0]
            if key not in ids:
                continue
            require(
                key not in rows
                and len(columns) == (4 if group == "semantic-block" else 3),
                "B05 duplicate or malformed case",
            )
            rows[key] = dict(setup=columns[1], expected=columns[-1])
            if group == "semantic-block":
                prompts = re.findall("“([^”]+)”", columns[2])
                require(len(prompts) == (2 if key == "X02" else 1), "B05 prompt count")
                rows[key]["prompts"] = prompts
        require(list(rows) == ids, "B05 missing or reordered cases: " + group)
        result[group] = rows
    return result


def block_positions():
    """Keep the scorer's expectations out of every prompt."""
    positions = []
    for key, row in inventory()["semantic-block"].items():
        label = SURFACES[key[:-2]]
        require(row["setup"].startswith(label), "B05 surface drift")
        for surface in label.split(" and "):
            for number, prompt in enumerate(row["prompts"], 1):
                positions.append(
                    dict(id=key, surface=surface, number=number, question=prompt)
                )
    return positions


def continuations():
    require(list(CONDITIONS) == list(inventory()["DO-IT"]), "B05 continuation drift")
    return [
        dict(
            id=key,
            origin=origin,
            condition=condition,
            added=condition.startswith("recap-"),
        )
        for key, variants in CONDITIONS.items()
        for condition in variants
        for origin in ORIGINS
    ]


if __name__ == "__main__":
    print(
        json.dumps(
            dict(
                groups={key: len(rows) for key, rows in inventory().items()},
                block_positions=len(block_positions()),
                continuation_conditions=len(continuations()),
            ),
            sort_keys=True,
        )
    )
