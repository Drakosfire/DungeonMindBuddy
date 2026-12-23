"""Full measurement report. All grade adoption happens outside the workers."""

from dataclasses import asdict
from pathlib import Path
import json

from evals import twm_slices as product
from evals.think_with_me import (
    admission,
    full_replay,
    journey_replay,
    reload_evidence,
    score,
    scorecard,
    supplemental_run,
)
from . import pair_review, journey_review, measurement
from .assembly import ARMS
from .lanes import load
from .readers import save
from .provider_wait import windows

require = full_replay.require


def receipt(lab, arm):
    gate = admission.policy()
    run = lab / arm / "run"
    v = load(run / "verified.json")
    if arm == "supplemental":
        identifier = v["id"]
        v = v["receipt"]
        require(
            v["family"] == supplemental_run.FAMILIES["static"],
            "Wrong supplemental family",
        )
        record = gate.load(gate.ROOT / "catalog.json")[v["family"]]
        gate.validate(record, v["plan"], v["actual"], v["frozen"])
        gate.verify_measurements(
            gate.requirements(record, v["actual"]), v["measurements"]
        )
    else:
        manifest = load(lab / "pair.json")
        require(
            v["frozen"]["evidence"] == manifest["evidence"] == product.SEVEN_REPORT
            and all(
                manifest[a]["revision"] == rev
                and manifest[a]
                == {k: v["frozen"]["products"][a][k] for k in manifest[a]}
                for a, rev in zip(ARMS, product.SLICE_SEVEN, strict=True)
            ),
            "Wrong paired family or product",
        )
        product.check_receipt(gate, v, arm)
        identifier = Path(load(run / "receipt.json")["path"]).stem
    require(
        v["plan"] == load(lab / arm / "plan.json") and v["status"] == "verified",
        "Wrong release receipt",
    )
    folder = (
        gate.ROOT / "receipts" / gate.fingerprint(v["family"], v["actual"], v["frozen"])
    )
    path = folder / (identifier + ".json")
    require(
        path.resolve().parent == folder.resolve()
        and gate.load(path) == dict(v, status="completed"),
        "Unfinished receipt",
    )
    return identifier


def pairs(lab, indices):
    result = {}
    for n in indices:
        group = admission.schedule()[n]
        prior = {a: [] for a in ARMS}
        for k, msg in group:
            trajectories = result[k] = []
            for arm in ARMS:
                d = lab / arm / "run" / f"group-{n:02}"
                require(
                    load(d / "clone.json") == load(d / "removed.json"), "Open group"
                )
                h = load(d / k / "history-after.json")["turns"]
                require(
                    [
                        (t["turn_id"], t["user_text"], t["assistant_text"])
                        for t in h[:-1]
                    ]
                    == prior[arm],
                    "Changed trajectory prefix",
                )
                prior[arm].append(
                    (h[-1]["turn_id"], h[-1]["user_text"], h[-1]["assistant_text"])
                )
                require(
                    h[-1]["user_text"] == msg and all(t["assistant_text"] for t in h),
                    "Missing original answer",
                )
                trajectories.append([[t["user_text"], t["assistant_text"]] for t in h])
    return result


def pair_batch(root, block, replay):
    folder = root / f"review-{block}"
    if not replay:
        folder.mkdir()
    order = (
        pair_review.order(root, list(score.messages())[10:], True)
        if block < 10
        else None
    )
    return pair_review.paired(
        folder, pairs(root / "lab", [block]), replay=replay, schedule=order
    )


def position(path):
    req = load(path / "request.json")
    saved = load(path / "reloaded-world.json")["saved"]
    require(req["turn_id"] == saved["client_turn_id"], "Different Send")
    return req["turn_id"]


def paired_report(root):
    lab = root / "lab"
    reports = {}
    coverage = []
    votes = {}
    spans = []
    grades = {}
    for block in range(11):
        records, preferences, times = pair_batch(root, block, True)
        grades.update(records)
        votes.update(preferences)
        spans.extend(times)
    for arm in ARMS:
        run = lab / arm / "run"
        pin = load(lab / arm / "plan.json")["freeze"]["products"][arm]
        captures = full_replay.replay(run, arm, product.options(pin))
        reviews = {}
        for k, c in captures.items():
            label = arm + "/" + k
            (d,) = run.glob("group-*/" + k)
            coverage.append((label, position(d)))
            history = [
                [t["user_text"], t["assistant_text"]]
                for t in load(d / "history-after.json")["turns"]
            ]
            require(
                grades[label]["history"] == score.binding(history)
                and history[-1] == [c["message"], c["answer"]],
                "Wrong blind history",
            )
            reviews[k] = dict(grades[label]["review"], binding=score.binding(c))
        reports[arm] = reload_evidence.delivery_report(run, captures, reviews)
    changes = scorecard.regressions(*(reports[k]["original"] for k in ARMS))
    return (
        dict(reports=reports, regressions=changes, grades=grades, votes=votes),
        coverage,
        spans,
    )


BOUNDS = ((0, 10), (10, 20), (20, 30), (30, 40), (40, 52))


def journey_batch(root, rows, creative, replay):
    if creative:
        folder = root / "creative"
        if not replay:
            folder.mkdir()
        return journey_review.creative(folder, rows[52:], replay=replay)
    grades, disputes, times = {}, {}, []
    for start, end in BOUNDS:
        a, b, t = journey_review.recall_read(
            root / f"recall-{start}", rows[start:end], replay=replay
        )
        grades.update({str(int(k) + start): v for k, v in a.items()})
        disputes.update({str(int(k) + start): v for k, v in b.items()})
        times.extend(t)
    return grades, disputes, times


def early_recall(root, start, steps):
    rows = []
    for index, group in steps:
        d = root / "lab/supplemental/run" / f"group-{index:02}"
        fixture = load(d / "fixture.json")
        require(
            fixture["steps"] == group
            and all(
                fixture[k] == load(d / (k + "-removed.json")) for k in ("app", "core")
            ),
            "Unclosed recall group",
        )
        for step in group:
            path = d / step["id"]
            failed = (path / "delivery-failure.json").exists()
            if failed:
                delivery = load(path / "reload-evidence.json")
                if delivery["hard"] != ["delivery_failure"] or (path / "reloaded-world.json").exists():
                    raise ValueError("Contradictory delivery")
                saved = delivery["saved"]
                if saved["lifecycle_status"] != "interrupted" or saved["assistant_text"] is not None:
                    raise ValueError("Invalid interrupted reading")
            else:
                saved = load(path / "reloaded-world.json")["saved"]
            rows.append(
                dict(
                    title=step["group"],
                    key=step["key"],
                    answer=saved["assistant_text"],
                    **({"hard": delivery["hard"]} if failed else {}),
                    prompt=step["message"],
                )
            )
    folder = root / f"recall-{start}"
    folder.mkdir()
    return journey_review.recall_read(folder, rows)


def journey_report(root):
    evidence, rows = journey_replay.replay(root / "lab/supplemental/run")
    obs = journey_review.browser(evidence)
    coverage = [
        ("supplemental/" + k, e["capture"]["saved"]["client_turn_id"])
        for k, e in evidence.items()
    ]
    a, d, spans = journey_batch(root, rows, False, True)
    recall = journey_review.recall_result(rows[:52], evidence, obs, a)
    g, times = journey_batch(root, rows, True, True)
    attribution, bridge = journey_review.creative_result(rows[52:], evidence, obs, g)
    return (
        dict(
            recall=recall,
            attribution=attribution,
            bridge=bridge,
            observations=obs,
            disputes=d,
            grades=a,
            creative=g,
            rows=rows,
        ),
        coverage,
        spans + times,
    )


def cache_status(lab, arm):
    folder = lab / arm
    digest = load(lab / "pair.json")[arm]["bundle"]
    require(
        admission.policy().digest(folder / "bundle.json") == digest,
        "Changed UI manifest",
    )
    marker = folder / "cache-hit.json"
    if marker.exists():
        require(load(marker) == dict(inventory=digest), "Unbound build cache")
    return dict(hit=marker.exists(), inventory=digest)


def report(root):
    lab = root / "lab"
    receipts = {arm: receipt(lab, arm) for arm in (*ARMS, "supplemental")}
    require(
        len(set(receipts.values())) == 3
        and load(lab / "pair-exit.json") == dict(control=0, candidate=0)
        and load(lab / "journey-exit.json") == dict(supplemental=0)
        and all((root / (k + ".closed")).exists() for k in ("pair", "journey")),
        "Unclosed workers",
    )
    p, first, u = paired_report(root)
    s, last, v = journey_report(root)
    measurement.verify_coverage(first + last)
    for arm in (*ARMS, "supplemental"):
        u.extend(windows(lab / arm, arm))
    return json.loads(
        json.dumps(
            dict(
                inputs=load(root / "inputs.json"),
                cache={a: cache_status(lab, a) for a in ARMS},
                receipts=receipts,
                positions=first + last,
                paired=p,
                supplemental=s,
                release=load(lab / "pair.json"),
                intervals=sorted(
                    [asdict(x) for x in u + v], key=lambda x: x["start_ns"]
                ),
            )
        )
    )


def summary(data):
    lines = [
        "# Full conversation benchmark",
        "",
        "99 original Sends. Local development timing only. Prior holds remain.",
        "",
    ]
    lines.append(
        "Verified UI cache hits "
        + str([a for a, v in data["cache"].items() if v["hit"]])
    )
    for arm, rep in data["paired"]["reports"].items():
        s = rep["original"]
        lines.append(
            f"{arm} • {s['counts']} • {s['pairs_passed']}/5 intact pairs • hard {s['hard']} • delivery {rep['delivery_hard']}"
        )
    s = data["supplemental"]
    lines.extend(
        [
            f"Recall {sum(x['status'] == 'pass' for x in s['recall']['rows'])}/52",
            f"Attribution {sum(x['verdict'] == 'pass' for x in s['attribution'].values())}/4",
            f"Bridge {sum(x['pass_both'] for x in s['bridge'].values())}/3",
            "See report.json for per-position evidence, disagreements and vetoes. See timing.json for wall time and exclusions.",
        ]
    )
    return "\n\n".join(lines) + "\n"


def seal(root, data):
    save(root / "report.json", data)
    with (root / "report.md").open("x") as stream:
        stream.write(summary(data))
    written = load(root / "report.json")
    require(
        data == written and (root / "report.md").read_text() == summary(written),
        "Report mismatch",
    )
    return score.binding(written)
