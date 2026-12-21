"""Offline comparison of the three retained reader records. No scoring or dispatch."""

from hashlib import sha256
import json
from pathlib import Path
import sys

from evals.twm_memory import FAMILY, WRITERS, locate, trace

RECEIPT = "ef85603d29f9e1faa4380eb188b528a5ff610c430b76e67bda5ce9d8b8b8fc82"
RESULTS = (
    "e94b365c47f5ee7851b9f888feb5c1e7a98ad2681efa0c4196020da93278e215",
    "fba352adddceded8b35039e3de4fc41b2c2cb9133b961f0ac6f446b22579974a",
    "f04b5148e094e42089ee6f63d9e64dff28025de7891e7000ef27cd20bf95ff6c",
)


def checked(data, pin):
    if sha256(data).hexdigest() != pin:
        raise ValueError("Retained evidence changed")
    return json.loads(data)


def compare(samples):
    """Only compare exact user spans with identical message and character positions."""
    histories = []
    index = []
    for rows, record in samples:
        histories.append([r["content"] for r in rows if r["role"] == "user"])
        spans = {}
        for entry in record["entries"]:
            for support in entry["support"]:
                turn, start = locate(rows, support)
                if support["speaker"] == "user":
                    key = turn, start, start + len(support["phrase"])
                    spans.setdefault(key, set()).add(entry["status"])
        index.append(spans)
    if (
        len(index) != 3
        or not histories[0]
        or not histories[0] == histories[1] == histories[2]
    ):
        raise ValueError("Expected three matching GM histories")
    shared = sorted(set.intersection(*(set(arm) for arm in index)))
    return [
        dict(
            message=turn + 1,
            start=start,
            end=end,
            labels=[sorted(arm[turn, start, end]) for arm in index],
        )
        for turn, start, end in shared
    ]


def audit(root, receipt):
    meta = checked(receipt.read_bytes(), RECEIPT)
    if meta["family"] != FAMILY or meta["status"] != "completed":
        raise ValueError("Unexpected study")
    samples = []
    evidence = meta["frozen"]["evidence"]
    for i, (pin, writer, result) in enumerate(
        zip(evidence, WRITERS, RESULTS, strict=True), 1
    ):
        d = root / str(i)
        body = json.loads((d / "wire-request.json").read_bytes())["body"].encode()
        packet = checked(body, pin["wire"]["sha256"])
        if pin["original"] != writer or len(body) != pin["wire"]["size"]:
            raise ValueError("Wrong writer or wire")
        rows = json.loads(packet["input"][0]["content"])
        record = json.loads(
            checked((d / "result.json").read_bytes(), result)["raw_text"]
        )
        retained = json.loads((d / "locations.json").read_bytes())
        if json.loads(json.dumps(trace(rows, record))) != retained:
            raise ValueError("Quote audit changed")
        samples.append((rows, record))
    return compare(samples)


if __name__ == "__main__":
    print(json.dumps(audit(*map(Path, sys.argv[1:]))))
