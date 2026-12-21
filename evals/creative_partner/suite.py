"""B01 development fixtures and private review packaging. No provider access."""

import json
from hashlib import sha256
from pathlib import Path
from secrets import randbelow, token_hex

from evals.think_with_me.score import binding

ROOT = Path(__file__).with_name("v1")
CASES_SHA256 = "673fd6b95f4032fc0fe972a93d4b3b7524a24139c8b15fc001c329fc6a5e1223"
PAIRS = tuple((f"P{i}a", f"P{i}b") for i in range(1, 9))
ARCS = tuple(tuple(f"{label}{i}" for i in range(1, 7)) for label in "AB")
GROUPS = tuple((key,) for pair in PAIRS for key in pair) + ARCS
IDS = tuple(key for group in GROUPS for key in group)


def cases():
    raw = (ROOT / "cases.jsonl").read_bytes()
    if sha256(raw).hexdigest() != CASES_SHA256:
        raise ValueError("Changed Creative Partner v1 inputs")
    rows = [json.loads(line) for line in raw.splitlines()]
    if [r["id"] for r in rows] != list(IDS) or any(
        set(r) != {"id", "context", "message"} or not all(x.strip() for x in r.values())
        for r in rows
    ):
        raise ValueError("Unexpected development schedule")
    result = {r["id"]: r for r in rows}
    for group in PAIRS + ARCS:
        if len({result[key]["context"] for key in group}) != 1:
            raise ValueError("Mixed scenario backgrounds")
    return result


def dialogue(scenario, replies):
    """Only this projection enters the writer adapter. Seed once, as GM text."""
    if len(replies) >= len(scenario):
        raise ValueError("No pending request")
    messages = []
    for i, row in enumerate(scenario[: len(replies) + 1]):
        text = row["message"]
        if not i:
            text = row["context"] + "\n\n" + text
        messages.append(dict(role="user", content=text))
        if i < len(replies):
            messages.append(dict(role="assistant", content=replies[i]))
    return messages


def replay(records):
    """Reconstruct capture order and request bindings from one private arm."""
    rows = cases()
    expected = iter(records)
    result = {}
    for group in GROUPS:
        scenario = [rows[k] for k in group]
        replies = []
        failed = False
        for key in group:
            if failed:
                result[key] = dict(status="blocked")
                continue
            request = dialogue(scenario, replies)
            row = next(expected, None)
            if (
                not isinstance(row, dict)
                or row.get("id") != key
                or row.get("input_sha256") != binding(request)
                or row.get("status") not in ("completed", "failed")
                or "answer" not in row
            ):
                raise ValueError(f"Missing or mismatched original request {key}")
            answer = row["answer"]
            failed = row["status"] == "failed"
            if failed:
                if answer is not None:
                    raise ValueError("Failed attempt cannot supply a reply")
            elif not isinstance(answer, str) or not answer.strip():
                raise ValueError("Missing reply")
            else:
                replies.append(answer)
            result[key] = dict(status=row["status"], request=request, answer=answer)
    if list(expected):
        raise ValueError("Extra attempt")
    return result


def blind(captures):
    """Return two reviewer packets and a separate private order key."""
    if len(captures) not in (1, 2):
        raise ValueError("Expected baseline or comparison")
    verified = {name: replay(rows) for name, rows in captures.items()}
    packets = [{}, {}]
    key = {}
    for group in PAIRS + ARCS:
        names = list(verified)
        if len(names) == 2 and randbelow(2):
            names.reverse()
        for case in group:
            for reader, packet in enumerate(packets):
                slots = []
                for slot, name in enumerate(names):
                    sample = verified[name][case]
                    token = token_hex(16)
                    if token in key:
                        raise ValueError("Duplicate anonymous version")
                    slots.append(dict(token=token, **sample))
                    key[token] = dict(
                        case=case,
                        arm=name,
                        reader=reader,
                        slot=slot,
                        digest=binding(sample),
                    )
                packet[case] = slots
                names.reverse()
    return packets, key


if __name__ == "__main__":
    print(
        json.dumps(
            dict(
                family="B01",
                version=1,
                requests=len(cases()),
                contrasts=len(PAIRS),
                arcs=len(ARCS),
                sha256=CASES_SHA256,
            )
        )
    )
