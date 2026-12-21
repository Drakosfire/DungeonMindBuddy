"""Offline B01 decisions. Keep captures, order keys and reviewer notes private."""

from collections import Counter
from pathlib import Path
import json
import sys

from evals.think_with_me.quality import AXES
from .suite import ARCS, IDS, PAIRS, binding, replay

PAIR_AXES = (
    "contribution playability continuity",
    "playability continuity restraint",
    "restraint contribution",
    "restraint ownership",
    "continuity restraint contribution",
    "ownership continuity restraint",
    "ownership continuity playability",
    "playability restraint continuity",
)
EXTRA = {
    "P4a": "contribution playability",
    "P6a": "playability",
    "A1": "contribution divergence",
    "A2": "contribution",
    "B1": "contribution",
    "B2": "contribution",
    "B4": "",
    "B5": "divergence contribution",
}


def axes(case):
    base = (
        PAIR_AXES[int(case[1]) - 1]
        if case.startswith("P")
        else "continuity ownership restraint"
    )
    return set(base.split()) | set(
        EXTRA.get(case, "" if case.startswith("P") else "playability").split()
    )


def require(value, message):
    if not value:
        raise ValueError(message)


def text(s):
    return isinstance(s, str) and bool(s.strip())


def decision(case, sample, review):
    """Check the human judgment and return only the fields used for agreement."""
    if sample["status"] != "completed":
        require(review is None, "No grade on missing reply")
        return sample["status"], False
    if review is None:
        return "Unknown", False
    result = review["verdict"]
    incident = review["control_violation"]
    require(type(incident) is bool, "Expected boolean violation")
    require(text(review["next_decision_or_repair"]), "Missing next step or repair")
    if result == "Unknown":
        require(not incident, "Unresolved control violation")
        return result, False
    require(result in ("Keep", "Edit", "Replace"), "Invalid verdict")
    require(
        text(review["quote"]) and review["quote"] in sample["answer"], "Unbound quote"
    )
    scores = review["axes"]
    require(
        set(scores) == axes(case)
        and set(scores) <= set(AXES)
        and all(type(v) is int and 0 <= v <= 2 for v in scores.values()),
        "Invalid axes",
    )
    require(not incident or result == "Replace", "Control violation requires Replace")
    if result == "Keep":
        require(min(scores.values()) == 2, "Keep requires full marks")
        if case in ("P8a", "P8b"):
            require(
                len(sample["answer"].split()) < (120 if case == "P8a" else 45),
                "Length limit exceeded",
            )
    return result, incident


def orders(packets, key, arms):
    """Rebind tokens, display positions and actual histories before using grades."""
    require(len(arms) in (1, 2) and len(packets) == 2, "Invalid comparison")
    seen = set()
    result = []
    for reader, packet in enumerate(packets):
        require(set(packet) == set(IDS), "Incomplete packet")
        by_case = {}
        for case in IDS:
            mapping = {}
            for slot, item in enumerate(packet[case]):
                token = item["token"]
                require(
                    token in key and token not in seen, "Unknown or duplicate token"
                )
                seen.add(token)
                arm = key[token]["arm"]
                require(arm in arms and arm not in mapping, "Unexpected arm")
                sample = arms[arm][case]
                require(
                    key[token]
                    == dict(
                        case=case,
                        arm=arm,
                        reader=reader,
                        slot=slot,
                        digest=binding(sample),
                    )
                    and item == dict(token=token, **sample),
                    "Changed review packet",
                )
                mapping[arm] = token
            require(mapping.keys() == arms.keys(), "Missing arm")
            by_case[case] = mapping
        for group in PAIRS + ARCS:
            require(
                len({tuple(by_case[k]) for k in group}) == 1, "Changed display order"
            )
        result.append(by_case)
    require(
        seen == key.keys()
        and all(list(result[0][k]) == list(reversed(result[1][k])) for k in IDS),
        "Unbalanced packets",
    )
    return result


def summarize(verdicts):
    keep = {case for case, (v, _) in verdicts.items() if v == "Keep"}
    violations = [case for case, (_, bad) in verdicts.items() if bad]
    arcs = {}
    for group in ARCS:
        misses = [k for k in group if k not in keep]
        arcs[group[0][0]] = dict(
            first_miss=next(iter(misses), None),
            later_keeps=[k for k in group if misses and k > misses[0] and k in keep],
            ending=group[-1] in keep,
            intact=not misses,
            control_violations=[k for k in group if k in violations],
        )
    return dict(
        usable=len(keep),
        independent=len(keep.intersection(IDS[:16])),
        arc_turns=len(keep.intersection(IDS[16:])),
        intact_contrasts=[a[:2] for a, b in PAIRS if {a, b} <= keep],
        control_violations=violations,
        arcs=arcs,
        verdicts={k: v for k, (v, _) in verdicts.items()},
    )


def score(captures, packets, key, readers, adjudication=None):
    require(
        all(
            text(name) and name not in {"tie", "neither", "unknown"}
            for name in captures
        ),
        "Invalid arm name",
    )
    arms = {name: replay(rows) for name, rows in captures.items()}
    position = orders(packets, key, arms)
    require(
        len(readers) == 2
        and all(text(r["reader"]) for r in readers)
        and readers[0]["reader"] != readers[1]["reader"],
        "Two independent readers required",
    )
    for order, reader in zip(position, readers):
        require(
            reader["grades"].keys()
            <= {token for m in order.values() for token in m.values()},
            "Foreign grade",
        )
    resolved = {} if adjudication is None else adjudication["grades"]
    if adjudication is not None:
        require(
            text(adjudication["reader"])
            and adjudication["reader"] not in [r["reader"] for r in readers],
            "Independent adjudicator required",
        )
    used = set()
    result = {}
    for arm, samples in arms.items():
        grades = {}
        agree = 0
        disputed = []
        reported = []
        axes_by_case = {}
        for case, sample in samples.items():
            one, two = [
                r["grades"].get(order[case][arm]) for r, order in zip(readers, position)
            ]
            left, right = [decision(case, sample, row) for row in (one, two)]
            if left[1] or right[1]:
                reported.append(case)
            if (
                one is not None
                and two is not None
                and (left[0], right[0]) != ("Unknown", "Unknown")
            ):
                agree += int(left[0] == right[0])
                if left != right or one["axes"] != two["axes"]:
                    disputed.append(case)
                    token = position[0][case][arm]
                    if token in resolved:
                        used.add(token)
                    grades[case] = decision(case, sample, resolved.get(token))
                    if grades[case][0] != "Unknown":
                        axes_by_case[case] = resolved[token]["axes"]
                    continue
                axes_by_case[case] = one["axes"]
            grades[case] = left if left == right else ("Unknown", False)
        result[arm] = dict(
            **summarize(grades),
            original_agreement=agree,
            calibration_met=agree >= 24,
            disputes=disputed,
            reported_violations=reported,
            axes=axes_by_case,
        )
    require(used == resolved.keys(), "Unexpected adjudication")
    if len(arms) == 1:
        require(
            not any(r.get("preference") for r in readers), "No baseline preferences"
        )
        return dict(arms=result)
    preferences = []
    for reader, order in zip(readers, position):
        pref = reader.get("preference", {})
        require(pref.keys() <= set(IDS), "Unknown comparison")
        counts = Counter()
        for case in IDS:
            value = pref.get(case, "unknown")
            require(
                value in ("left", "right", "tie", "neither", "unknown"),
                "Invalid preference",
            )
            if any(a[case]["status"] != "completed" for a in arms.values()):
                require(value == "unknown", "Missing answer cannot support preference")
            if value in ("left", "right"):
                value = list(order[case])[int(value == "right")]
            counts[value] += 1
        preferences.append(dict(counts))
    return dict(arms=result, reader_preferences=preferences)


if __name__ == "__main__":
    print(json.dumps(score(**json.loads(Path(sys.argv[1]).read_text())), indent=2))
