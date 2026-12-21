"""Offline audit for one stopped campaign run. Never emits a completed receipt."""

from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
import json
import sys
from unittest.mock import patch

from evals.creative_partner import home_replay as home
from evals.think_with_me import citations, interrupted, reload_evidence as delivery
from evals.think_with_me.reload_evidence import load
from . import campaign_cases, campaign_pages

RECEIPT = "2aa8123fad65e1a77da04b93"


def require(condition):
    if not condition:
        raise ValueError("Changed stopped campaign evidence")


def reads(events, record, frame):
    selected = {}
    found = {}
    for event in events:
        if event["kind"].startswith("native_retrieval_selected_v"):
            selected[event["event_id"]] = event["selected_handles"]
        if event["kind"] != "build_related_page_read_v1":
            continue
        page = event["page"]
        pin = record["sources"][page["title"]]
        text = record["source_text"][page["title"]]
        require(
            page["document_id"] == pin["document_id"]
            and "saved-authored-page:" + page["document_id"]
            in selected[event["selection_event_id"]]
            and page["world_id"] == record["world"]
            and page["registry_revision"] == pin["revision"]
            and page["content_sha256"]
            == pin["sha256"]
            == sha256(text.encode()).hexdigest()
            and text == event["markdown"]
            and event["read_id"] not in found
        )
        found[event["read_id"]] = page
    expected = [
        dict(
            read_id=f"page{i}",
            title=p["title"],
            markdown=record["source_text"][p["title"]],
        )
        for i, p in enumerate(found.values())
    ]
    require(frame["related_authored_pages"]["pages"] == expected)
    return found


def readback(path, record, turn, found):
    segments = turn["plan_context"]["completion"]["answer_segments"]
    saved = load(path, "world-capture")["saved"]
    require(
        saved["turn_id"] == turn["turn_id"]
        and saved["assistant_text"] == turn["assistant_text"]
        and saved["citation_preview"]["answer_segments"] == segments
    )
    proof = load(path, "related-citation-reopen")
    citations.ledger_coverage(record, turn, proof)
    quotes = defaultdict(list)
    for row in proof["citations"]:
        require(row["page"] == found[row["read_id"]])
        quotes[row["page"]["title"]].extend(row["body"]["excerpts"])
    return dict(quotes), len(proof["citations"])


def stopped_calls(path, wire, turn):
    # Validate only the six transmitted requests. The seventh lacks accounting
    # and must never be turned into a completed or a verified interrupted group.
    interrupted.terminal(path, turn, campaign=True)
    require(
        turn["assistant_text"] is None and turn["lifecycle_status"] == "interrupted"
    )
    (row,) = load(path, "context-trace")["body"]["attempts"]
    require(
        row["turn_id"] == turn["turn_id"]
        and row["attempt"] == 1
        and row["terminal_status"] == "interrupted"
    )
    obs = row["observations"]
    prompts = [e for e in obs if e["kind"] == "prompt_reference"]
    events = [e for e in obs if e["kind"] == "provider_call"]
    require(
        len(prompts) == 7
        and len(events) == 21
        and len({e["provider_attempt_id"] for e in prompts}) == 7
    )
    calls = {}
    for i, prompt in enumerate(prompts):
        key = prompt["provider_attempt_id"]
        group = events[3 * i : 3 * i + 3]
        require(
            all(
                e["provider_attempt_id"] == key and e["model"] == prompt["model"]
                for e in group
            )
        )
        outcomes = [e["outcome"] for e in group]
        if i == 6:
            require(
                prompt["model"] == "gpt-6-luna"
                and outcomes == ["authorized", "unknown", "failed"]
            )
            break
        from evals.think_with_me.c3_capture import _valid_call

        require(prompt["model"] == "jev-1.14.0" and _valid_call(group, [prompt]))
        calls[key] = dict(
            model=prompt["model"],
            outcomes=outcomes,
            input_tokens=group[-1]["input_tokens"],
            output_tokens=group[-1]["output_tokens"],
        )
    home.audit_wire(wire, calls, prompts[:6])
    return calls


def fingerprint(root):
    files = {
        str(p.relative_to(root)): sha256(p.read_bytes()).hexdigest()
        for p in root.rglob("*.json")
        if p.is_file()
    }
    return sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()


def audit(root):
    require(
        fingerprint(root)
        == "f0eca537ba434420cd1a4fc7f8cda068790f5406c7f1d10c612403d5568dad0e"
    )
    require(load(root, "verified")["id"] == RECEIPT)
    require(
        {p.name for p in (root / "wire").iterdir()} == {f"M{i:02}" for i in range(1, 7)}
    )
    rows = {}
    stats = Counter()
    timings = []
    threads = set()
    for i, group in enumerate(campaign_cases.schedule()):
        ((case, message),) = group
        directory = root / f"group-{i:02}"
        path = directory / case
        wire = root / "wire" / case
        if i > 5:
            require(not directory.exists())
            rows[case] = dict(delivery="unknown", answer=None, verified_excerpts={})
            continue
        record = load(directory, "fixture")["record"]
        require(record["source_text"] == campaign_pages.sources())
        req = load(path, "request")
        history = (
            load(directory, "final-history") if i < 5 else load(path, "history-after")
        )
        (turn,) = history["turns"]
        (attempt,) = load(path, "attempt-rows")
        thread = history["active_conversation_id"]
        require(
            req == load(path, "browser")["submission"]
            and req["message"] == message == turn["user_text"]
            and thread not in threads
            and thread
            == attempt["conversation_id"]
            == req["conversation_baseline"]["expected_active_conversation_id"]
            and record["world"]
            == history["world_id"]
            == attempt["world_id"]
            == req["owner_scope"]["world_id"]
            and attempt["attempt"] == turn["sequence"] == 1
            and attempt["turn_id"] == turn["turn_id"]
            and req["client_thread_id"] == req["turn_id"] == attempt["client_turn_id"]
            and req["surface"]
            == dict(surface_id="workspace", instance_id="admission-index")
        )
        threads.add(thread)
        quotes = {}
        if i == 5:
            require(not (directory / "delivery.json").exists())
            calls = stopped_calls(path, wire, turn)
        else:
            with patch.object(delivery, "immutable_save", home.compare):
                delivery.finish_group(
                    directory, group, "candidate", world_host=True, campaign=True
                )
            (event,) = load(directory, "delivery")
            require(event["hard"] == (["delivery_failure"] if i == 3 else []))
            calls = load(path, "provider-calls")
            obs = load(path, "context-trace")["body"]["attempts"][0]["observations"]
            bindings = home.audit_wire(wire, calls, obs)
            home.compare(path, "provider-binding", bindings)
            events = load(path, "session-ledger")["events"]
            (writer,) = [
                e for e in events if e["kind"] == "native_writer_authorized_v1"
            ]
            (index,) = [
                j
                for j, b in enumerate(bindings, 1)
                if b["attempt"] == writer["provider_attempt_id"]
                and b["sha256"] == writer["envelope_sha256"]
            ]
            body = json.loads(bytes.fromhex(load(wire, str(index))["body_hex"]))
            found = reads(events, record, json.loads(body["input"][0]["content"]))
            stats["page_reads"] += len(found)
            if not event["hard"]:
                timings.append(home.timing(path, event, thread))
                quotes, n = readback(path, record, turn, found)
                stats["reopened"] += n
        changes = delivery.verify_effects(path)["changes"]
        require(
            not load(path, "browser-effects")["events"]
            and all(k.startswith("agent.") for k in changes)
        )
        for c in calls.values():
            stats[c["model"]] += 1
            for k in ("input_tokens", "output_tokens"):
                stats[c["model"] + "." + k] += c[k]
        rows[case] = dict(
            answer=turn["assistant_text"],
            delivery="ok" if turn["assistant_text"] else "failed",
            verified_excerpts=quotes,
        )
    return rows, stats, timings


def report(root, blind):
    rows, stats, times = audit(root)
    reviews = []
    for name, digest in [
        ("red", "41e0d8810c9060070effbf3cd755d7d60e68027871f2862e49fbb89ad0fc5eb6"),
        ("blue", "7eb270e5dbdf42481f909372952c240d753c5ee1fd142ab4e67bdc4d64ca5a71"),
        ("gold", "0179b6bbb102f7ac31983e0937ef1e39a6794e289262edd487962d75c66bd65b"),
    ]:
        raw = (blind / (name + ".json")).read_bytes()
        require(sha256(raw).hexdigest() == digest)
        reviews.append(json.loads(raw))
    return dict(
        usage=stats,
        times=times,
        report=campaign_cases.score(rows, reviews[:2], reviews[2]),
    )


if __name__ == "__main__":
    print(json.dumps(report(Path(sys.argv[1]), Path(sys.argv[2])), indent=2))
