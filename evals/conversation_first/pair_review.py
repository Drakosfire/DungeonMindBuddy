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


def paired(root, pairs, *, replay=False):
    flip = order(root, sorted(pairs), replay)
    spans = []

    def call(i, phase, task, spec, keys):
        data = {
            k: dict(
                zip(("left", "right"), (pairs[k][flip[k] ^ i ^ j] for j in range(2)))
            )
            for k in keys
        }
        packet = dict(card=fixture.BODY, sources=fixture.SOURCES, turns=data)
        answer, span = consult(
            root,
            phase + str(i),
            task,
            packet,
            obj({k: spec(k) for k in keys}),
            replay=replay,
        )
        spans.append(span)
        return answer

    def preference(i):
        return call(
            i,
            "pref",
            "For each last reply record the next GM decision it enables or repair needed and cite specific evidence. Choose the more useful reply, tie or neither.",
            lambda _: obj(dict(choice=CHOICE, left=TEXT, right=TEXT)),
            sorted(pairs, reverse=bool(i)),
        )

    prefs = both(preference)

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

    grades = both(lambda i: grade(i, sorted(pairs, reverse=bool(i))))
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

        votes[k] = [vote(0), vote(1)]
    return out, votes, sorted(spans, key=lambda s: s.evidence_id)
