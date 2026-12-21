"""Open development questions. Only the message in each group enters Home."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from . import campaign_pages

QUESTIONS = {
    "brin_cross_source_identity": "In our Session 23 recap, who is Brin? Compare that person with the saved character notes. Is it one person or more than one?",
    "orric_orik_cross_source_identity": "I found Orik Tane in Session 23. Who, if anyone, matches that name in the character notes? Explain any spelling difference.",
    "brin_cook_from_edge_background": "What do we know about Brin’s occupation and hometown by Session 23? Do we know when that background began?",
    "brin_refugee_leader_state": "What role does Brin play among the refugees in Sessions 23 and 25? Do we know when that role began?",
    "orric_mayor_state": "Who holds the mayor’s office in Mireward in Sessions 23 and 25? What can we say about when they took office?",
    "brin_refugee_arrival_event": "What happened when Brin came to Mireward in Session 23? What does that event alone tell us about where Brin is now?",
    "karsemine_tripod_fire_weakness_knowledge": "What useful weakness did Karsemine learn about the attacking creatures, when did she learn it, and could she still use that knowledge later?",
    "mireward_siege_pressure_state": "Compare the threats facing Mireward in Sessions 23 and 25. What can we establish about when the wider threat began or ended?",
    "mireward_north_gate_battle_state": "How did the North Gate fight unfold across Sessions 23 and 24? What did its outcome mean for the wider danger to Mireward?",
}


def schedule():
    return tuple(
        ((f"M{i:02}", message + " Cite the saved passages."),)
        for i, message in enumerate(QUESTIONS.values(), 1)
    )


def targets():
    """Offline only. Resolve original anchors, with identity and time kept separate."""
    texts = campaign_pages.sources()
    base = campaign_pages.ROOT / "evals/campaign_memory_development"

    def read(name):
        return json.loads((base / name).read_bytes())

    identities = read("benchmark.json")["identity_expectations"]
    times = read("temporal_expectations.json")["expectations"]
    anchors = {a["anchor_id"]: a for a in read("gold/entity_anchors.json")}
    rows = identities + times
    if [r["expectation_id"] for r in rows] != list(QUESTIONS) or (
        len(identities),
        len(times),
    ) != (2, 7):
        raise ValueError("Changed campaign cohort")
    result = {}
    for ((case, _),), row in zip(schedule(), rows, strict=True):
        evidence = row.get("evidence") or [anchors[k] for k in row["anchor_ids"]]
        required = []
        for item in evidence:
            file = Path(item["source_file"])
            title = file.parent.name + " — " + file.stem
            marker = item["source_text_marker"]
            if marker not in texts[title]:
                raise ValueError("Unbound campaign marker")
            required.append((title, marker))
        result[case] = dict(
            cohort="identity" if "anchor_ids" in row else "time",
            expectation=row["expectation_id"],
            intent=row["intent"],
            required=required,
        )
    return result


def packet_digest(rows):
    content = {k: r["answer"] for k, r in rows.items()}
    return sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()


def score(rows, readers, adjudication):
    """Answers are graded separately from page coverage and delivery."""
    cases = targets()
    if (
        set(rows) != cases.keys()
        or len(readers) != 2
        or len({r["reader"] for r in [*readers, adjudication]}) != 3
    ):
        raise ValueError("Expected nine cases and independent readers")
    digest = packet_digest(rows)
    if any(
        not isinstance(r["reader"], str)
        or not r["reader"].strip()
        or r["reader"] != r["reader"].strip()
        or r["digest"] != digest
        for r in [*readers, adjudication]
    ):
        raise ValueError("Different blind packet or missing reader")
    disputes = set()
    outcomes = {}
    for case, target in cases.items():
        row = rows[case]

        def verdict(reader):
            v = reader["grades"].get(case)
            if v not in ("pass", "fail", "unknown"):
                raise ValueError("Invalid campaign judgment")
            if (
                not (isinstance(row["answer"], str) and row["answer"].strip())
                and v != "unknown"
            ):
                raise ValueError("Missing answer cannot receive a judgment")
            return v

        left, right = map(verdict, readers)
        if left != right:
            disputes.add(case)
            content = verdict(adjudication)
        else:
            content = left
        if row["delivery"] not in ("ok", "failed", "unknown"):
            raise ValueError("Unknown delivery classification")
        excerpts = row["verified_excerpts"]
        if not isinstance(excerpts, dict) or any(
            not isinstance(title, str)
            or not title.strip()
            or not isinstance(quotes, list)
            or not quotes
            or not all(isinstance(q, str) and q.strip() for q in quotes)
            for title, quotes in excerpts.items()
        ):
            raise ValueError("Malformed campaign excerpts")
        present = [
            any(marker in quote for quote in excerpts.get(title, []))
            for title, marker in target["required"]
        ]
        outcomes[case] = dict(
            content=content,
            delivery=row["delivery"],
            markers=present,
            pass_with_all_markers=content == "pass"
            and all(present)
            and row["delivery"] == "ok",
        )
    if disputes != set(adjudication["grades"]) or any(
        set(r["grades"]) != cases.keys() for r in readers
    ):
        raise ValueError("Unexpected review coverage")
    totals = {}
    for name in ("identity", "time"):
        group = [outcomes[k] for k, v in cases.items() if v["cohort"] == name]
        totals[name] = dict(
            n=len(group),
            content=dict(Counter(x["content"] for x in group)),
            pass_with_all_markers=sum(x["pass_with_all_markers"] for x in group),
        )
    return dict(totals=totals, cases=outcomes, disputes=sorted(disputes))
