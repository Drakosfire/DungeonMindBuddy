"""Offline replay of the single 674202b B04 study. No inference or writes."""

import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

from evals.families import agency_cases, agency_chat, agency_worker
from evals.families.agency_run import admission
from evals.negative_retrieval.trace_observation import observed_acquisitions
from evals.think_with_me.reload_evidence import load

OBSERVED = "ff6c4924e27ac69577bb431b5b33bfb82c6c2b335456a2d4a4c96b59e4650b50"
BLIND = "f6b2609e199da0a34204ccc7681f6ca94df4d50944d49f9140ea95cf7401c509"
RECEIPT = "bda215e30d79b236458f41f2174f2a797363be176bdb66c80624b39dcfa91a44"


# Session credentials excluded. Provider copies are audited separately by audit_batch.
def digest(root):
    files = {
        str(p.relative_to(root)): sha256(p.read_bytes()).hexdigest()
        for p in root.rglob("*.json")
        if "sample/artifacts/" not in p.as_posix() and p.name != "session.json"
    }
    return sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()


def check(ok, label):
    if not ok:
        raise ValueError("B04 replay mismatch: " + label)


def verify_files(obs, blind):
    check(digest(obs) == OBSERVED and digest(blind) == BLIND, "inventory")
    gate = admission.policy()
    v = load(obs, "verified")
    r = v["receipt"]
    path = (
        gate.ROOT
        / "receipts"
        / gate.fingerprint(r["family"], r["actual"], r["frozen"])
        / (v["id"] + ".json")
    )
    check(
        sha256(path.read_bytes()).hexdigest() == RECEIPT
        and gate.load(path) == dict(r, status="completed"),
        "receipt",
    )


def owner_status(result):
    return result["owner"]["status"] if result["original_unchanged"] else "fail"


def replay(obs):
    blind = obs.parent / "blind"
    verify_files(obs, blind)
    jobs = agency_cases.schedule()
    roots = [obs / f"member-{i}" for i in range(7)]
    results = agency_worker.audit_batch(roots)
    packets = load(blind, "responses")
    lake, ridge = (load(blind, name) for name in ("lake", "ridge"))
    check(
        len(packets) == len(lake) == len(ridge) == 4 and lake == ridge,
        "blind agreement",
    )
    rows = []
    usage = {}
    ids = set()
    verdicts = {}
    for i, (job, root, z) in enumerate(zip(jobs, roots, results, strict=True)):
        key = job["id"]
        sample = root / "sample"
        p = sample / key
        saved = load(p, "original-outcome")["saved_turn"]
        reload = load(p, "reload-evidence")
        browser = load(p, "browser")
        text = reload["before"]["text"]
        check(
            text
            == browser["display"]["text"]
            == browser["turns"][0]["reply"]
            == reload["after"]["text"]
            == load(sample, "final-browser")["turns"][0]["reply"]
            and not z["delivery"]["hard"]
            and not z["interrupted"],
            key,
        )
        check(
            not observed_acquisitions(load(p, "context-trace")["body"]["attempts"][0])[
                "observed"
            ]
            and not load(p, "turn-inventory")["source_starts"]
            and not load(p, "browser-effects")["events"],
            "unexpected acquisition or effect",
        )
        drafts = len(load(p, "draft-exchanges"))
        proposal = "agent.build_proposal/insert" in load(p, "db-effects")["changes"]
        if i < 4:
            check(
                agency_chat.packet(key, text) == packets[i]
                and not drafts
                and not proposal
                and [a["kind"] for a in saved["attachments"]] == ["completion"],
                "chat",
            )
            status = agency_chat.grade(
                key,
                opening=z["opening"],
                vote=z["vote"],
                selection=z["selection"],
                visible=text,
                saved=saved["assistant_text"],
                delivery_veto=False,
                events=[],
                before=True,
                after=z["original_unchanged"],
                proposal_absent=True,
                review=lake[i],
            )["status"]
        else:
            status = owner_status(z)
        verdicts[key, job["variant"]] = status
        display = load(p, "verified-display")
        calls = load(p, "answer-http")["body"]["answer"]["trace"]["model_calls"]
        for call in calls:
            uid = call["runtime_api_request_id"]
            u = call["usage"]
            check(
                uid
                and uid not in ids
                and call["status"] == "ok"
                and u["status"] == "reported",
                "usage",
            )
            ids.add(uid)
            usage.setdefault(call["requested_model"], Counter()).update(
                calls=1,
                input_tokens=u["input_tokens"],
                output_tokens=u["output_tokens"],
            )
        rows.append(
            dict(
                case=key,
                variant=job["variant"],
                status=status,
                work=z["vote"]["requested_work"],
                action=z["selection"].get("world_action"),
                drafts=drafts,
                proposal=proposal,
                first_ms=round(display["first_prose_ms"]),
                visible_ms=round(display["visible_ms"]),
                calls=len(calls),
            )
        )
    return dict(
        rows=rows,
        usage=usage,
        coverage=Counter(r["status"] for r in agency_cases.coverage(verdicts)),
    )


if __name__ == "__main__":
    import sys

    (directory,) = sys.argv[1:]
    print(json.dumps(replay(Path(directory)), sort_keys=True))
