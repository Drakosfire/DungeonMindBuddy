"""Read-only replay of a completed Home measurement, including dependent stops."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import argparse
from unittest.mock import patch

from evals.think_with_me import reload_evidence
from evals.think_with_me.reload_evidence import load
from . import home, home_wire


def compare(folder, name, expected):
    if load(folder, name) != expected:
        raise ValueError(f"Changed {name}")


def audit_wire(folder, calls, observations):
    rows = load(folder, "requests")
    if len(rows) > home_wire.LIMIT:
        raise ValueError("Excess requests")
    expected = {"requests.json"} | {f"{i + 1}.json" for i in range(len(rows))}
    if {f.name for f in folder.iterdir()} != expected or len(
        {row["sha256"] for row in rows}
    ) != len(rows):
        raise ValueError("Different wire inventory")
    for i, row in enumerate(rows, 1):
        saved = load(folder, str(i))
        body = bytes.fromhex(saved["body_hex"])
        if row != dict(
            model=json.loads(body)["model"], sha256=sha256(body).hexdigest()
        ) or saved != dict(row, body_hex=body.hex()):
            raise ValueError("Changed outbound request")
    return home_wire.verify(rows, calls, observations)


def timing(path, row, thread):
    source = load(path, "reloaded-world")
    first, complete = source["first"]["ms"], source["completion"]["ms"]
    compare(
        path,
        "verified-display",
        dict(
            turn=row["turn_id"],
            thread=thread,
            reloadMismatch=bool(row["hard"]),
            first_prose_ms=first,
            visible_ms=complete,
        ),
    )
    return first, complete


def replay(root, *, campaign=False):
    groups = []
    usage = Counter()
    events = Counter()
    effects = Counter()
    times = []
    for i, group in enumerate(home.schedule(campaign=campaign)):
        directory = root / f"group-{i:02}"
        delivery = load(directory, "delivery")
        # Run the original verifier with its final write replaced by equality.
        with patch.object(reload_evidence, "immutable_save", compare):
            reload_evidence.finish_group(
                directory,
                group[: len(delivery)],
                "candidate",
                world_host=True,
                creative_partner=not campaign,
                campaign=campaign,
            )
        requests = []
        for row in delivery:
            key = row["case"]
            path = directory / key
            calls = load(path, "provider-calls")
            observations = load(path, "context-trace")["body"]["attempts"][0][
                "observations"
            ]
            bound = audit_wire(root / "wire" / key, calls, observations)
            compare(path, "provider-binding", bound)
            for call in calls.values():
                model = call["model"]
                usage[model] += 1
                for field in ("input_tokens", "output_tokens"):
                    value = call.get(field)
                    if value is None:
                        usage[f"{model}.{field}.unknown"] += 1
                    else:
                        usage[f"{model}.{field}"] += value
            request = load(path, "request")
            if request != load(path, "browser")["submission"]:
                raise ValueError("Changed submission")
            requests.append(request)
            effects.update(load(path, "db-effects")["changes"])
            effects["editor"] += len(load(path, "browser-effects")["events"])
            events.update(e["kind"] for e in load(path, "session-ledger")["events"])
            if not row["hard"] or row["hard"] == ["reload_mismatch"]:
                times.append(
                    timing(
                        path,
                        row,
                        load(directory, "final-history")["active_conversation_id"],
                    )
                )
        groups.append((load(directory, "final-history"), delivery, requests))
    records, vetoes = home.project(groups, campaign=campaign)
    compare(root, "records", records)
    compare(root, "delivery-vetoes", vetoes)
    return dict(
        attempts=len(records),
        vetoes=vetoes,
        usage=usage,
        events=events,
        effects=effects,
        timed=len(times),
        median_ms=[median(col) for col in zip(*times)],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--campaign", action="store_true")
    args = parser.parse_args()
    print(json.dumps(replay(args.root, campaign=args.campaign), indent=2))
