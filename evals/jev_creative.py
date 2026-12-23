"""Private, one-shot diagnostic. No product imports of this module."""

import argparse
import asyncio
from hashlib import sha256
import importlib.metadata as md
import json
import os
from pathlib import Path
import subprocess
import time

from evals.srd_research import policy
from evals.think_with_me.optional_read import offered, SCHEDULER

CASES = "A01 A03 A05 A06 A07 A08 A09 A10 B05 B08".split()
LIVE = "A01 A05 A06 A07 A08 B05".split()
ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "evals/think_with_me/pi-optional-seven-2026-12-22.md"
REPORT = "044b4e0b3429a893643fd5e949f563b5eab99075634b96ae2c63b3eaa5e2c4d7"
URL = "https://api.openai.com/v1/responses"


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def save(path, data):
    with path.open("x") as f:
        json.dump(data, f, sort_keys=True, ensure_ascii=False, allow_nan=False)


def hash_bytes(data):
    return sha256(data).hexdigest()


def schedule():
    return [
        (n, case, arm)
        for n in (0, 1)
        for i, case in enumerate(LIVE)
        for arm in (["offer", "empty"] if (n + i) % 2 == 0 else ["empty", "offer"])
    ]


def inputs(lab, g):
    worker = lab / "lab/candidate-src/apps/pi-worker/dist/worker.mjs"
    need(g.digest(worker) == SCHEDULER, "worker")
    need(g.load(lab / "timing.json")["report"] == REPORT, "report identity")
    ge = md.distribution("generationengine")
    commit = json.loads(ge.read_text("direct_url.json"))["vcs_info"]["commit_id"]
    need(
        commit == "0b37528eb774f8ed410b68fc55c76023339ddffd"
        and md.version("openai") == "2.24.0",
        "environment",
    )
    frozen = {
        "adapter": g.digest(__file__),
        "worker": SCHEDULER,
        "report": g.digest(lab / "report.json"),
        "openai": md.version("openai"),
        "ge": commit,
        "lock": g.digest(ROOT / "uv.lock"),
        "schedule": hash_bytes(json.dumps(schedule()).encode()),
    }
    for name in (
        "jev-creative-isolation.md",
        "quality.py",
        "quality.md",
        "optional_read.py",
        "turns.tsv",
    ):
        frozen[name] = g.digest(REF.parent / name)
    cases = {}
    for case in CASES:
        (folder,) = (lab / "lab/candidate/run").glob("group-*/" + case)
        trace = g.load(folder / "context-trace.json")["body"]
        obs = trace["attempts"][0]["observations"]
        (ref,) = [
            x
            for x in obs
            if x["kind"] == "prompt_reference" and x["api_mode"] == "responses"
        ]
        original = (
            folder.parent
            / "artifacts/out/agent_request_evidence"
            / (ref["evidence_id"] + ".json")
        )
        need(
            g.digest(original) == ref["payload_sha256"]
            and original.stat().st_size == ref["payload_utf8_bytes"],
            "prompt",
        )
        pins = [
            g.digest(folder / (s + ".json"))
            for s in ("pi-verified", "pi-capture", "context-trace", "request")
        ]
        frozen[case] = hash_bytes("".join(pins + [ref["payload_sha256"]]).encode())
        cases[case] = (folder, original, ref, obs)
    return frozen, cases, worker


def replay(worker, rows, opening):
    frames = [json.loads(row["wire"]) for row in rows]
    frames[1]["result"] = opening
    for i in range(1, 4):
        frames[i]["sequence"] = i
    p = subprocess.run(
        ["node", str(worker)],
        input="".join(
            json.dumps(f, ensure_ascii=False, separators=(",", ":")) + "\n"
            for f in frames
        ),
        capture_output=True,
        text=True,
        timeout=15,
        check=True,
        env={"PATH": os.environ["PATH"]},
    )
    events = [json.loads(line) for line in p.stdout.splitlines()]
    need(
        [x["event"] for x in events] == ["world", "context", "write", "complete"],
        "unexpected Pi path",
    )
    for x, y in zip(events, rows, strict=True):
        need(x.get("digest") == y["digest"], "worker digest")
    return events[2]["input"]


def assemble(g, case, files, worker):
    folder, original, ref, obs = files
    capture = g.load(folder / "pi-capture.json")
    proof = g.load(folder / "pi-verified.json")
    req = g.load(folder / "request.json")
    rows = capture["events"]
    need(
        proof["client"] == req["turn_id"]
        and proof["writer_provider_attempt_ids"] == [ref["provider_attempt_id"]]
        and proof["invocation_count"] == 1
        and proof["work"] == "discuss"
        and proof["scheduler"] == SCHEDULER,
        "identity",
    )
    initial = proof["opening_provider_attempt_id"]
    (vote,) = [
        json.loads(m["text"])["answers"]
        for e in obs
        if e["kind"] == "context_snapshot" and e.get("stage") == "after"
        for m in e["materials"]
        if m["item_id"] == "unvalidated-native-retrieval-result:" + initial
    ]
    need(
        vote["requested_work"]["selected"] == "discuss"
        and offered(vote) == (case in LIVE),
        "vote",
    )
    voted = dict(work=vote["requested_work"]["selected"], revision=False)
    if offered(vote):
        voted["research"] = True
    fixture = dict(work="discuss", revision=False)
    if case in LIVE:
        fixture["research"] = True
    need(voted == fixture == rows[1]["result"], "opening")
    messages = json.loads(rows[0]["wire"])["messages"]
    body = g.load(original)
    need(
        body["model"] == "gpt-6-luna"
        and body["service_tier"] == "fast"
        and body["stream"] is True
        and body["store"] is False
        and body["parallel_tool_calls"] is False,
        "settings",
    )
    from application_state.agent_conversation.first_read import tools

    need(body["tools"] == (tools() if case in LIVE else []), "tools")
    a, b = [replay(worker, rows, x) for x in (voted, fixture)]
    need(a == b == body["input"] == rows[2]["input"], "changed projection")
    work, rules, q = [json.loads(x["content"]) for x in a]
    need(
        work == dict(requested_work="discuss", dialogue_reference=messages[:-1])
        and q == {"user_question": req["message"]}
        and messages[-1]["content"] == req["message"]
        and not rules["lookups"]
        and not rules["supports"],
        "prefix mismatch",
    )
    return [dict(body, input=entries) for entries in (a, b)]


def first_prose(deltas):
    from pydantic_core import from_json

    partial = ""
    for elapsed, text in deltas:
        partial += text
        try:
            value = from_json(partial, allow_partial="trailing-strings")
        except ValueError:
            continue
        if isinstance(value, dict) and any(
            isinstance(s, dict) and str(s.get("text", "")).strip()
            for s in value.get("answer_segments") or []
        ):
            return elapsed
    return None


async def send(body, network=None, *, first_prose=first_prose):
    from generationengine.tool_turn import (
        AnswerFormat,
        Message,
        ToolTurn,
        ToolDefinition,
        generate_tool_turn,
    )
    from generationengine.text_dispatch import TextDispatchGate
    from application_state.agent_conversation.first_read import READ
    from generationengine import GenerationEngineError
    import httpx

    fmt = body["text"]["format"]
    turn = ToolTurn(
        model=body["model"],
        instructions=body["instructions"],
        tools=(ToolDefinition(**READ),) if body["tools"] else (),
        messages=tuple(Message(**m) for m in body["input"]),
        answer_format=AnswerFormat(name=fmt["name"], parameters=fmt["schema"]),
        max_output_tokens=body.get("max_output_tokens"),
        reasoning_effort=body["reasoning"]["effort"],
        service_tier="fast",
    )
    seen = []
    events = []

    async def admit(r):
        need(
            not seen
            and r.method == "POST"
            and r.url == URL
            and json.loads(r.body) == body,
            "wire mismatch",
        )
        seen.append(r.body)
        if network is not None:
            save(network[2], dict(attempt=r.attempt_id, digest=r.body_sha256))
        if network is None:
            return False
        return r.body == network[0]

    async def record(e):
        events.append(e.outcome)
        return True

    async def denied(_):
        raise RuntimeError("no egress")

    deltas = []

    def note(text):
        deltas.append((time.monotonic() - start, text))

    start = time.monotonic()
    try:
        result = await generate_tool_turn(
            turn,
            gate=TextDispatchGate(admit, record),
            on_delta=note,
            transport=None if network else httpx.MockTransport(denied),
            api_key=network[1] if network else "offline",
        )
    except GenerationEngineError as exc:
        if network is not None:
            save(
                network[2].with_suffix(".interrupted.json"),
                dict(
                    events=events,
                    first_seconds=first_prose(deltas),
                    seconds=time.monotonic() - start,
                    usage=exc.observation.model_dump(mode="json")
                    if exc.observation
                    else None,
                ),
            )
        if network is not None or len(seen) != 1:
            raise
        return seen[0]
    need(network and len(seen) == 1, "unexpected response")
    return dict(
        first_seconds=first_prose(deltas),
        output=result.output
        if isinstance(result.output, str)
        else result.output.model_dump(),
        usage=result.observation.model_dump(mode="json"),
        events=events,
        seconds=time.monotonic() - start,
    )


def register(g, frozen, stage):
    live = stage == "visibility"
    key = "tool_menu" if live else "opening"
    before = "optional" if live else "retained_vote"
    after = "paired_optional_empty" if live else "matched_fixture"
    family = "buddy-creative-" + stage + "-seven"
    base = dict(writer="slice7", **{key: before})
    actual = dict(base, **{key: after})
    record = dict(
        baseline="Slice 7 creative reply " + stage,
        evidence_sha256=g.digest(REF),
        freeze=frozen,
        capabilities=base,
        known=[],
        construction=dict(
            writer={"slice7": ["original_wires", "equal_bypass"]},
            **{
                key: {
                    before: ["original_wires"],
                    after: ["changed_tools", "empty_guards"]
                    if live
                    else ["equal_bypass"],
                }
            },
        ),
    )
    plan = dict(
        baseline=record["baseline"],
        evidence_sha256=g.digest(REF),
        mode="comparison",
        question="Does tool visibility change creative replies?"
        if live
        else "Can bypass alone change the direct writer input?",
        prior_work="Slice 6 stronger creative reference. Slice 7 optional lookups unused. Full release comparison confounded.",
        decision="Consider a broader comparison only. No promotion.",
        success="Four stable wins, no guard loss" if live else "Ten equal SDK bodies",
        inherit=["writer"],
        changes={key: dict(to=after, why="Isolate " + key)},
        freeze=frozen,
        repeat_reason="Two passes to detect reversals in six fixed prompts. No identical guard dispatch.",
    )
    return family, record, plan, actual


def construct(g, cases, worker, live):
    jobs = {}
    for case, files in cases.items():
        a, b = assemble(g, case, files, worker)
        wire = asyncio.run(send(a))
        need(wire == files[1].read_bytes() == asyncio.run(send(b)), "SDK equality")
        jobs[case, "offer"] = wire
        if live:
            stripped = asyncio.run(send(dict(b, tools=[])))
            menu = (
                b'"tools":'
                + json.dumps(
                    json.loads(wire)["tools"], ensure_ascii=False, separators=(",", ":")
                ).encode()
            )
            need(
                wire.count(menu) == 1
                and stripped == wire.replace(menu, b'"tools":[]')
                and (stripped != wire) == (case in LIVE),
                "one menu delta",
            )
            jobs[case, "empty"] = stripped
    return jobs


def account(result, ids):
    need(isinstance(result["output"], str), "tool request; stop")
    usage = result["usage"]
    need(
        result["events"] == ["sending", "response_received"]
        and usage["retry_count"] == 0
        and usage["provider_attempt_count"] == 1
        and usage["provider"] == "openai"
        and usage["state"] == "completed"
        and usage["requested_model"] == usage["response_model"] == "gpt-6-luna"
        and all(
            type(usage[field]) is int and usage[field] > 0
            for field in ("input_tokens", "output_tokens")
        ),
        "accounting",
    )
    for field in ("provider_response_id", "provider_request_id"):
        value = usage[field]
        need(isinstance(value, str) and value.strip() and value not in ids, field)
        ids.add(value)
    need(json.loads(result["output"])["answer_segments"], "no answer")


def execute(lab, out, mode, stage):
    os.umask(0o077)
    g = policy()
    need(
        g.digest(g.ROOT / "gate.py")
        == "aa7abb3da049f6b43f5082c910c1b1986813a59f67ed6492763da829b53127fa",
        "gate",
    )
    frozen, cases, worker = inputs(lab, g)
    family, record, plan, actual = register(g, frozen, stage)
    path = out / (stage + ".plan.json")
    if mode == "plan":
        save(path, plan)
        save(out / (stage + ".record.json"), {family: record})
        return
    need(
        g.load(path) == plan and g.load(g.ROOT / "catalog.json")[family] == record,
        "registration mismatch",
    )
    live = stage == "visibility"
    if live:
        name, _, oldplan, previous = register(g, frozen, "bypass")
        root = g.ROOT / "receipts" / g.fingerprint(name, previous, frozen)
        (receipt,) = root.glob("*.json")
        need(
            g.load(receipt)
            == dict(
                family=name,
                actual=previous,
                frozen=frozen,
                plan=oldplan,
                measurements=dict(original_wires=10, equal_bypass=10),
                status="completed",
            )
            and g.load(out / "bypass.json")
            == dict(
                receipt=receipt.name,
                schedule=[],
                pins={c + "-offer": g.digest(cases[c][1]) for c in CASES},
            ),
            "offline not complete",
        )
    history = g.ROOT / "receipts" / g.fingerprint(family, actual, frozen)
    need(not any(history.glob("*.json")), "spent")
    jobs = {}

    def probe():
        jobs.update(construct(g, cases, worker, live))
        return dict(
            original_wires=10,
            equal_bypass=10,
            **(dict(changed_tools=6, empty_guards=4) if live else {}),
        )

    with g.experiment(
        family, path, REF, actual, frozen, check=mode == "check", construct=probe
    ) as receipt:
        if mode == "check":
            print(probe())
            return
        need(
            g.load(receipt)["status"] == "verified"
            and list(history.glob("*.json")) == [receipt],
            "receipt",
        )
        pins = {c + "-" + k: hash_bytes(v) for (c, k), v in jobs.items()}
        save(
            out / (stage + ".json"),
            dict(receipt=receipt.name, pins=pins, schedule=schedule() if live else []),
        )
        if not live:
            print("Ten exact bypass matches", receipt)
            return
        from dotenv import dotenv_values

        key = dotenv_values(
            Path.home() / "Projects/DungeonOverMind/DungeonMindBuddy/.env"
        )["OPENAI_API_KEY"]
        need(bool(key), "missing configured provider")
        need(len(schedule()) == 24 and len(set(schedule())) == 24, "call count")
        ids = set()
        for i, (n, c, k) in enumerate(schedule()):
            wire = jobs[c, k]
            save(
                out / f"{i:02}.start.json",
                dict(case=c, arm=k, repeat=n, digest=hash_bytes(wire)),
            )
            try:
                result = asyncio.run(
                    send(json.loads(wire), (wire, key, out / f"{i:02}.attempt.json"))
                )
            except Exception as exc:
                save(out / f"{i:02}.failure.json", dict(error=type(exc).__name__))
                raise
            result["output_sha256"] = hash_bytes(
                (
                    result["output"]
                    if isinstance(result["output"], str)
                    else json.dumps(result["output"], sort_keys=True)
                ).encode()
            )
            save(out / f"{i:02}.result.json", result)
            account(result, ids)
            print(i + 1, flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("lab", type=Path)
    cli.add_argument("out", type=Path)
    cli.add_argument("mode", choices=["plan", "check", "run"])
    cli.add_argument("stage", choices=["bypass", "visibility"])
    execute(**vars(cli.parse_args()))
