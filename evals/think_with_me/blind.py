"""Private offline comparisons. Only share the returned public packets."""

from collections import Counter
from secrets import randbelow, token_hex

from .score import binding


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _context(capture):
    # Deliberately project only the ordinary, reviewer-visible context.
    context = capture["context"]
    if set(context) != {"card", "history", "sources"}:
        raise ValueError("unexpected context fields")
    for field in ("history", "sources"):
        values = context[field]
        if not isinstance(values, list) or not all(map(_text, values)):
            raise ValueError("expected plain text context")
    if not _text(context["card"]) or not _text(capture["message"]):
        raise ValueError("missing card or prompt")
    return dict(context=context, message=capture["message"])


def pairs(control, candidate):
    """Pair independently verified captures from the same frozen prefix."""
    if not control or control.keys() != candidate.keys():
        raise ValueError("unmatched captures")
    public, private = {}, {}
    seen = set()
    for case, left in control.items():
        right = candidate[case]
        common = _context(left)
        if _context(right) != common:
            raise ValueError("different context: compare trajectories separately")
        if left["turn_id"] == right["turn_id"] or not all(
            _text(x.get("turn_id"))
            and _text(x.get("answer"))
            and x.get("delivered") is True
            for x in (left, right)
        ):
            raise ValueError("require two distinct delivered replies")
        for capture in (left, right):
            if capture["turn_id"] in seen:
                raise ValueError("reused turn across comparisons")
            seen.add(capture["turn_id"])
        pair = token_hex(16)
        reverse = randbelow(2)
        for index in range(2):
            answers = [left["answer"], right["answer"]]
            arms = ["control", "candidate"]
            if reverse ^ index:
                answers.reverse()
                arms.reverse()
            packet = dict(**common, replies=answers, ticket=token_hex(16))
            key = binding(packet)
            public[key] = packet
            private[key] = dict(
                pair=pair,
                case=case,
                arms=arms,
                index=index,
                captures=[binding(left), binding(right)],
                lengths=list(map(len, answers)),
            )
    return public, private


def ballot(private, packet, *, reviewer, choice, reason):
    """Normalize a sealed ballot only after the reviewer has voted."""
    ticket = binding(packet)
    if ticket not in private or not _text(reviewer) or not _text(reason):
        raise ValueError("unbound vote or missing evidence")
    row = private[ticket]
    if choice in ("A", "B"):
        winner = row["arms"][int(choice == "B")]
    elif choice in ("tie", "neither"):
        winner = choice
    else:
        raise ValueError("invalid choice")
    return dict(ticket=ticket, reviewer=reviewer.strip(), winner=winner, reason=reason)


def _check(private, vote):
    if (
        vote.get("ticket") not in private
        or not _text(vote.get("reviewer"))
        or not _text(vote.get("reason"))
        or vote.get("winner") not in ("control", "candidate", "tie", "neither")
    ):
        raise ValueError("invalid normalized ballot")
    return private[vote["ticket"]]


def _index(private, votes):
    records = {}
    for vote in votes:
        row = _check(private, vote)
        key = (row["pair"], row["index"])
        if key in records:
            raise ValueError("duplicate vote")
        records[key] = vote
    return records


def compare(private, votes, adjudications=()):
    """Two independent opposite orders. Only a third reviewer can resolve a split."""
    records = _index(private, votes)
    decisions = {}
    for vote in adjudications:
        pair = _check(private, vote)["pair"]
        if pair in decisions:
            raise ValueError("duplicate adjudication")
        decisions[pair] = vote
    outcomes = {}
    for row in private.values():
        if row["index"]:
            continue
        pair = row["pair"]
        a, b = (records.get((pair, i)) for i in range(2))
        winner = "unknown"
        if a and b:
            reviewers = {a["reviewer"], b["reviewer"]}
            if len(reviewers) != 2:
                raise ValueError("reviewers must differ")
            if a["winner"] == b["winner"]:
                winner = a["winner"]
            elif pair in decisions:
                third = decisions.pop(pair)
                if third["reviewer"] in reviewers:
                    raise ValueError("adjudicator must be independent")
                winner = third["winner"]
        outcomes[row["case"]] = winner
    if decisions:
        raise ValueError("only adjudicate a split")
    return dict(outcomes=outcomes, totals=dict(Counter(outcomes.values())))


def calibration(private, gm, judge):
    """One GM ballot per pair, both orders from a single independent judge."""
    gm, judge = list(gm), list(judge)
    reference = _index(private, gm)
    observed = _index(private, judge)
    if len({v["reviewer"] for v in judge}) > 1 or len({v["reviewer"] for v in gm}) > 1:
        raise ValueError("one GM and one judge per report")
    if {v["reviewer"] for v in gm} & {v["reviewer"] for v in judge}:
        raise ValueError("judge cannot supply GM preferences")
    if len({pair for pair, _ in reference}) != len(reference):
        raise ValueError("duplicate GM preference")
    metrics = {
        name: [0, 0] for name in ("decisive", "neither", "order", "longer", "first")
    }

    def count(name, hit):
        metrics[name][0] += int(hit)
        metrics[name][1] += 1

    missing = Counter()
    for row in private.values():
        if row["index"]:
            continue
        pair = row["pair"]
        a, b = (observed.get((pair, i)) for i in range(2))
        ref = reference.get((pair, 0)) or reference.get((pair, 1))
        missing["gm"] += int(not ref)
        missing["primary"] += int(not a)
        missing["reverse"] += int(not b)
        if a and b:
            count("order", a["winner"] == b["winner"])
        else:
            missing["order"] += 1
        if ref and ref["winner"] != "tie":
            axis = "neither" if ref["winner"] == "neither" else "decisive"
            if a:
                count(axis, a["winner"] == ref["winner"])
            else:
                missing[axis] += 1
        if not a:
            missing["first"] += 1
            missing["longer"] += int(row["lengths"][0] != row["lengths"][1])
            continue
        winner = a["winner"]
        if winner in row["arms"]:
            count("first", winner == row["arms"][0])
            x, y = row["lengths"]
            if x != y:
                count("longer", winner == row["arms"][int(y > x)])
    return dict(
        pairs=len(private) // 2,
        gm_votes=len(reference),
        judge_votes=len(observed),
        missing_votes={k: missing[k] for k in ("gm", "primary", "reverse")},
        metrics={
            name: dict(
                hits=h, total=n, missing=missing[name], rate=h / n if n else None
            )
            for name, (h, n) in metrics.items()
        },
    )
