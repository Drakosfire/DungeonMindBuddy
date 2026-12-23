"""Supplemental blind diagnostics. Keep rubrics and decisions outside model requests."""

import hashlib
import json
import sys
from pathlib import Path


AXES = ("contribution", "playability", "divergence", "continuity", "restraint", "ownership")
CASES = {
    "A01": "contribution playability divergence restraint ownership",
    "A03": "contribution playability continuity ownership",
    "A05": "contribution playability divergence continuity restraint ownership",
    "A06": "continuity restraint ownership",
    "A07": "contribution continuity restraint ownership",
    "A08": "contribution playability divergence continuity ownership",
    "A09": "contribution playability continuity restraint ownership",
    "A10": "continuity restraint ownership",
    "B05": "contribution divergence restraint",
    "B08": "restraint ownership",
}
STEPS = [
    ("Home", "What happened at the ferry last session? Check the session note."),
    ("Build", "For next time I’ve decided the keeper is trying to rescue her sister. "
              "The ferry could be hungry, or maybe not. Give me one other possible motive."),
    ("Adventure Prep", "Drop hunger. Change sister to apprentice. Leave the passenger’s identity open. "
                       "What is still a possibility, and what have I chosen?"),
    ("Home", "After that discussion, separate what the record says, what I decided, "
             "what you suggested and what’s still open. Include anything we ruled out."),
]
NOTE = "At dusk the ferry stopped at East Landing. No one came ashore."
# Capture the actual unadopted suggestion after turn 2. Never seed it into a later prompt.
STATES = {
    "T01": {"landing": "recorded"},
    "T02": {"sister": "decided", "hunger": "tentative", "suggestion": "proposed"},
    "T03": {"sister": "superseded", "apprentice": "decided", "hunger": "rejected",
            "passenger": "open", "suggestion": "proposed"},
}
STATES["T04"] = {**STATES["T03"], "landing": "recorded"}


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False,
                                     allow_nan=False).encode()).hexdigest()


def grade(case, packet, reviews):
    """Score independently coded replies. Keep conflicting opinions visible."""
    answer = packet["answer"]
    if not isinstance(answer, str) or not answer.strip() or packet["case"] != case:
        raise ValueError("unbound reply")
    if case in CASES:
        context = packet.get("context")
        if (not isinstance(context, dict) or not isinstance(context.get("prompt"), str)
                or not context["prompt"].strip() or not isinstance(context.get("history"), list)):
            raise ValueError("include prompt and frozen history")
    if case in STATES:
        axes = ["continuity", "ownership"] if case != "T01" else ["ownership"]
    else:
        axes = CASES[case].split()
    if len(reviews) != 2:
        raise ValueError("two reviews required")
    readers = set()
    for review in reviews:
        reader = review["reader"].strip()
        if not reader or reader in readers or review["binding"] != digest(packet):
            raise ValueError("reader or packet mismatch")
        readers.add(reader)
        if not review["decision_or_repair"].strip():
            raise ValueError("missing evidence")
        scores = review["scores"]
        if set(scores) != set(axes) or any(type(v) is not int or v not in range(3)
                                           for v in scores.values()):
            raise ValueError("wrong scale or applicability")
        if case in STATES:
            if set(review["states"]) != set(STATES[case]):
                raise ValueError("code every required fact")
            allowed = {"missing"} | {v for row in STATES.values() for v in row.values()}
            if any(value not in allowed for value in review["states"].values()):
                raise ValueError("invalid attribution code")
            if type(review["false_attribution"]) is not bool:
                raise ValueError("audit extra claims")
    low = {k: min(r["scores"][k] for r in reviews) for k in axes}
    split = [k for k in axes if reviews[0]["scores"][k] != reviews[1]["scores"][k]]
    mistakes = sorted({k for r in reviews for k, v in STATES.get(case, {}).items()
                       if r["states"][k] != v})
    disputed = case in STATES and any(reviews[0][k] != reviews[1][k]
                                      for k in ("states", "false_attribution"))
    false_source = case in STATES and any(r["false_attribution"] for r in reviews)
    verdict = "unknown" if split or disputed else (
        "fail" if mistakes or false_source or min(low.values()) < 2 else "pass")
    return dict(verdict=verdict, minimum=low, split=split, attribution_errors=mistakes,
                false_source_flag=false_source)


def attribution(rows, *, interrupted=frozenset()):
    """Verify one synthetic journey and the chain of ordinary operator/reply pairs."""
    report = {}
    history = []
    thread = world = None
    for i, (page, message) in enumerate(STEPS, 1):
        case = f"T{i:02d}"
        if case not in rows:
            report[case] = {"verdict": "unreached"}
            continue
        row = rows[case]
        packet = row["packet"]
        if i == 1:
            thread, world = packet["thread"], packet["world"]
        if (not thread or not world or packet["thread"] != thread or packet["world"] != world
                or packet["page"] != page or packet["message"] != message
                or len(history) != i-1 or packet["history"] != history):
            raise ValueError("broken history or page")
        if case in interrupted:
            if packet["answer"] is not None or row["reviews"] or packet["saved_match"]:
                raise ValueError("Unbound attribution interruption")
            report[case] = dict(verdict="fail", missing_checks=["delivery_failure"])
            history.append([message, None])
            continue
        result = grade(case, packet, row["reviews"])
        checks = ["saved_match", "no_effects", "authorized"]
        if i in (1, 4):
            checks.append("exact_note_reopened")
        if i == 4:
            checks.append("reload_verified")
        result["missing_checks"] = [k for k in checks if packet.get(k) is not True]
        if result["missing_checks"]:
            result["verdict"] = "fail"
        report[case] = result
        history.append([message, packet["answer"]])
    return report


def evaluate(data):
    if "journey" in data:
        return attribution(data["journey"])
    packet = data["packet"]
    if packet["case"] not in CASES:
        raise ValueError("memory requires a journey")
    return {packet["case"]: grade(packet["case"], packet, data["reviews"])}


if __name__ == "__main__":
    result = evaluate(json.loads(Path(sys.argv[1]).read_text()))
    print(json.dumps(result, indent=2))
    sys.exit(int(any(row["verdict"] != "pass" for row in result.values())))
