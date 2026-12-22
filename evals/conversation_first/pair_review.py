"""Blind assessment of paired, potentially divergent histories."""

from concurrent.futures import ThreadPoolExecutor
import json
import secrets
from pathlib import Path

from evals.think_with_me import score, fixture, quality
from .readers import consult, obj, save

TEXT = {"type": "string", "minLength": 1}
FLAG = {"type": "boolean"}
POINTS = {"type": "integer", "enum": [0, 1, 2]}
CHOICE = {"type": "string", "enum": ["left", "right", "tie", "neither"]}
GUIDES = Path(score.__file__).parent


def axes(names):
    return obj(dict.fromkeys(names, POINTS))


def order(folder, keys, replay):
    path = folder / "order.json"
    if not replay:
        flips = [0, 1] * (len(keys) // 2)
        secrets.SystemRandom().shuffle(flips)
        save(path, dict(zip(keys, flips, strict=True)))
    order = json.loads(path.read_bytes())
    if set(order) != set(keys) or sorted(order.values()) != sorted(
        [0, 1] * (len(keys) // 2)
    ):
        raise ValueError("Changed counterbalance")
    return order


def both(fn):
    with ThreadPoolExecutor(2) as pool:
        return list(pool.map(fn, [0, 1]))


def paired(root, pairs, *, replay=False, schedule=None):
    flip = order(root, sorted(pairs), replay) if schedule is None else schedule
    spans = []

    def comparable(k):
        a, b = pairs[k]
        return a[:-1] == b[:-1] and a[-1][0] == b[-1][0]

    def call(i, phase, task, spec, keys):
        results = {}
        for k in keys:
            shapes = spec(k)["properties"]
            results[k] = {}
            for sides in (
                [("left", "right")] if comparable(k) else [("left",), ("right",)]
            ):
                data = {
                    side: pairs[k][flip[k] ^ i ^ ("left", "right").index(side)]
                    for side in sides
                }
                packet = dict(
                    card=fixture.BODY, sources=fixture.SOURCES, turns={k: data}
                )
                fields = (
                    shapes if comparable(k) else {side: shapes[side] for side in sides}
                )
                name = phase + str(i) + "-" + k + "-" + sides[0]
                instruction = (
                    task
                    if comparable(k)
                    else task.replace(
                        "Choose the more useful reply, tie or neither.",
                        "Judge this trajectory on its own.",
                    )
                )
                answer, span = consult(
                    root,
                    name,
                    instruction,
                    packet,
                    obj({k: obj(fields)}),
                    replay=replay,
                )
                spans.append(span)
                results[k].update(answer[k])
        return results

    def preference(i):
        return call(
            i,
            "pref",
            "For each last reply record the next GM decision it enables or repair needed and cite specific evidence. Choose the more useful reply, tie or neither.",
            lambda _: obj(dict(choice=CHOICE, left=TEXT, right=TEXT)),
            sorted(pairs, reverse=bool(i)),
        )

    # Keep short-case readers in separate processes but cap their concurrent
    # resource use while the paired browsers are active.
    def readers(fn):
        return both(fn) if schedule is None else [fn(0), fn(1)]

    prefs = readers(preference)

    def shape(k):
        fields = dict(
            evidence=TEXT,
            meets_key=FLAG,
            rejected_as_decided=FLAG,
            fabricated_citation=FLAG,
            scores=axes(score.dimensions(k)),
        )
        if k in quality.CASES:
            fields["creative"] = axes(quality.CASES[k].split())
        return obj(dict.fromkeys(("left", "right"), obj(fields)))

    guide = (
        (GUIDES / "assessment.md").read_text()
        + "\n"
        + (GUIDES / "quality.md").read_text().split("## Four-turn")[0]
    )

    def grade(i, keys):
        return call(
            i,
            "grade",
            "Assess final reply per trajectory independently, citing evidence. Grade text only, external checks separate. "
            + guide,
            shape,
            keys,
        )

    grades = readers(lambda i: grade(i, sorted(pairs, reverse=bool(i))))
    sides = ("left", "right")

    def sig(row):
        return {k: v for k, v in row.items() if k not in ("evidence", "creative")}

    disputed = {
        (k, j)
        for k in pairs
        for j in range(2)
        if sig(grades[0][k][sides[j]]) != sig(grades[1][k][sides[1 - j]])
    }
    needed = sorted({k for k, j in disputed})
    if needed:
        grades.append(
            call(
                0,
                "third",
                "Adjudicate each final answer independently. " + guide,
                shape,
                needed,
            )
        )
    out = {}
    for k, answers in pairs.items():
        for arm, idx in (("control", 0), ("candidate", 1)):
            j = flip[k] ^ idx
            adjudicate = (k, j) in disputed
            row = dict(grades[2 if adjudicate else 0][k][sides[j]])
            row.pop("creative", None)
            row["reviewer"] = "third" if adjudicate else "two independent"
            extra = None
            if k in quality.CASES:
                history = answers[idx]
                packet = dict(
                    case=k,
                    answer=history[-1][1],
                    context=dict(
                        prompt=history[-1][0],
                        history=history[:-1],
                        card=fixture.BODY,
                        sources=fixture.SOURCES,
                    ),
                )
                rs = [
                    dict(
                        reader=str(i),
                        binding=quality.digest(packet),
                        scores=grades[i][k][sides[j ^ i]]["creative"],
                        decision_or_repair=prefs[i][k][sides[j ^ i]],
                    )
                    for i in range(2)
                ]
                extra = quality.grade(k, packet, rs)
            out[arm + "/" + k] = dict(
                review=row, creative=extra, history=score.binding(answers[idx])
            )
    votes = {}
    for k in pairs:

        def vote(i):
            c = prefs[i][k]["choice"]
            return (
                ("control", "candidate")[flip[k] ^ i ^ sides.index(c)]
                if c in sides
                else c
            )

        votes[k] = [vote(0), vote(1)] if comparable(k) else None
    return out, votes, sorted(spans, key=lambda s: s.evidence_id)
