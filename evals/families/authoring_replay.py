"""Read the closed B05 prefix only. No product requests, model access or quality credit."""

from collections import Counter
from pathlib import Path
from hashlib import sha256
import argparse
import json

from evals.buddy_benchmark.artifacts import immutable_save
from evals.think_with_me.reload_evidence import load
from . import (
    authoring_cohort as cohort,
    authoring_reader as reader,
    authoring_run as run,
)
from .inventory import require
from . import authoring_editor as editor

PLAN = "908c574b5e50d16bae3c9ca66abf24a9064e87939a76cf6cf9e286b96fb6e470"


def closed(obs):
    gate = run.admission.policy()
    v = load(obs, "verified")
    record = v["receipt"]
    actual, frozen = record["actual"], record["frozen"]
    require(
        record["family"] == run.FAMILY
        and record["status"] == "verified"
        and frozen["schedule"] == run.suite.binding(cohort.schedule())
        and frozen["cases"] == run.suite.binding(cohort.matrix())
        and sha256(
            (json.dumps(record["plan"], sort_keys=True, indent=2) + "\n").encode()
        ).hexdigest()
        == PLAN,
        "Unexpected B05 registration",
    )
    require(
        frozen == record["plan"]["freeze"]
        and actual
        == dict(run.BASE, **{k: v["to"] for k, v in record["plan"]["changes"].items()}),
        "B05 configuration mismatch",
    )
    path = (
        gate.ROOT
        / "receipts"
        / gate.fingerprint(run.FAMILY, actual, frozen)
        / (v["id"] + ".json")
    )
    terminal = gate.load(path)
    status = terminal["status"]
    require(
        status in ("completed", "failed") and terminal == dict(record, status=status),
        "Unclosed B05 receipt",
    )
    roots = prefix(obs, status)
    return status, roots, cohort.audit_batch(roots) if roots else []


def prefix(obs, status):
    members = set(obs.glob("member-*"))
    roots = [obs / f"member-{i}" for i in range(len(members))]
    require(set(roots) == members and 0 < len(roots) <= 54, "B05 schedule gap")
    if status == "completed":
        require(len(roots) == 54, "Incomplete B05 completion")
    elif not (roots[-1] / "closure.json").exists():
        roots.pop()
    require(
        all(
            (r / "closure.json").is_file() and (r / "released").is_file() for r in roots
        ),
        "Missing closed B05 attempt",
    )
    return roots


def readable(row):
    return row["decision"]["status"] in {"review", "no_suggestion", "discussion"}


def pairs(roots, results):
    for i, (root, result) in enumerate(zip(roots, results, strict=True)):
        if readable(result):
            job = load(root, "assignment")
            asset, docs = reader.documents(root, job["position"], job["choice"])
            yield str(i), job["position"], asset, docs


def capture(obs, ui):
    """Under the shared frontend lock, render retained documents in offline Chromium."""
    _, roots, results = closed(obs)
    inputs = list(pairs(roots, results))
    packets = {}
    for start in range(0, len(inputs), 8):
        batch = inputs[start : start + 8]
        pages = reader.render(ui, [doc for _, _, _, docs in batch for doc in docs])
        require(len(pages) == 2 * len(batch), "Incomplete reader batch")
        for i, (key, _, _, _) in enumerate(batch):
            packets[key] = pages[2 * i : 2 * i + 2]
    immutable_save(obs.parent, "reader-packets", packets)


def preview(position, nodes):
    kinds = editor.shape(position)
    require(bool(kinds) and isinstance(nodes, list), "Unexpected review nodes")
    return dict(
        kinds=[
            (node.get("attrs") or {}).get("kind")
            if node["type"] == "callout"
            else node["type"]
            for node in nodes
        ],
        structure=len(kinds) == len(nodes)
        and all(editor._matches(n, k) for n, k in zip(nodes, kinds, strict=True)),
        title=(
            len(nodes) == 1
            and nodes[0]["type"] == "callout"
            and (nodes[0].get("attrs") or {}).get("label") == "First sight"
        )
        if position["id"] == "B02"
        else None,
    )


def usage(path, seen):
    result = {}
    for uid, row in load(path, "provider-calls").items():
        require(uid and uid not in seen, "Repeated B05 provider attempt")
        seen.add(uid)
        model = row["model"]
        totals = result.setdefault(model, Counter())
        totals.update(calls=1)
        for name in ("input_tokens", "output_tokens"):
            count = row.get(name)
            if count is None:
                totals.update([name + "_unknown"])
            else:
                require(type(count) is int and count >= 0, "Invalid B05 usage")
                totals[name] += count
    return result


def measurements(path, turn, decision):
    result = dict(
        delivery=decision["delivery"],
        effects=decision["changes"],
        browser_events=decision["events"],
    )
    if turn["interrupted"]:
        return dict(result, first_ms=None, visible_ms=None)
    display = load(path, "verified-display")
    browser = load(path, "browser")
    saved = load(path, "reload-evidence")["saved"]
    require(
        display["turn"] == saved["turn_id"] == turn["delivery"]["turn_id"]
        and display["thread"] == saved["conversation_id"]
        and display["reloadMismatch"] is ("reload_mismatch" in decision["delivery"])
        and display["first_prose_ms"] == browser["first"]["ms"]
        and display["visible_ms"] == browser["completion"]["ms"]
        and 0 <= display["first_prose_ms"] <= display["visible_ms"],
        "Unbound B05 display",
    )
    return dict(
        result, first_ms=display["first_prose_ms"], visible_ms=display["visible_ms"]
    )


def replay(obs):
    status, roots, results = closed(obs)
    packets = load(obs.parent, "reader-packets")
    rendered = {}
    for key, pos, asset, docs in pairs(roots, results):
        require(key in packets and len(packets[key]) == 2, "Missing B05 reader pair")
        rendered[key] = reader.replay(pos, asset, docs[-1], *packets[key])
    require(set(packets) == set(rendered), "Unexpected B05 reader pair")
    rows = []
    seen = set()
    for i, (root, result) in enumerate(zip(roots, results, strict=True)):
        job = load(root, "assignment")
        turn = load(root, "verified-turn")
        closure = load(root, "closure")
        decision = result["decision"]
        require(
            closure["job"] == job and closure["status"] == decision["status"],
            "B05 closure mismatch",
        )
        pos = job["position"]
        path = root / "sample" / pos["id"]
        proposal = None
        if result["review"] and "checks" in result["review"]:
            proposal = preview(
                pos, load(root / "sample", "opening")["preview"]["content"]
            )
        rows.append(
            dict(
                case=pos["id"],
                surface=pos["surface"],
                number=pos["number"],
                repetition=job["repetition"],
                choice=job["choice"],
                status=decision["status"],
                work=turn["vote"]["requested_work"],
                result=turn["vote"].get("requested_result"),
                action=turn["selection"].get("world_action"),
                draft=turn["draft"],
                **measurements(path, turn, decision),
                review=result["review"],
                proposal=proposal,
                reader=rendered.get(str(i)),
                usage=usage(path, seen),
            )
        )
    require(
        status != "completed" or not cohort.stopped(results[-1]),
        "B05 stop marked complete",
    )
    return dict(
        status=status, planned=54, closed=len(rows), unclosed=54 - len(rows), rows=rows
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("observed", type=Path)
    parser.add_argument("--capture-ui", type=Path)
    args = parser.parse_args()
    if args.capture_ui:
        capture(args.observed, args.capture_ui)
    else:
        print(json.dumps(replay(args.observed), sort_keys=True))
