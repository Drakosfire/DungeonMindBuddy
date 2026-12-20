"""One bounded provider-only comparison. Run this file outside the pinned checkout."""

import argparse
import asyncio
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import platform
from uuid import UUID

from evals.buddy_benchmark import workflow
from evals.think_with_me import admission, reload_evidence, score


FAMILY = "buddy-think-original-roles"
PRODUCT = "fc8928e533821996445529e584d71b8c8508b840"
OVERLAY = "fb2d818e68d96fa40475ef59c3804824f0a23e4b"
MODEL = "gpt-6-luna"
ORDER = ("A08", "A03", "A07", "A09")
NEGATIVES = ("B09", "B10")
REFERENCE = (
    Path(__file__).resolve().parent / "think_with_me/release-integration-2026-12-20.md"
)


def encode(frame):
    return json.dumps(frame, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def present(packet, case, history):
    """Use only ordered, independently matched, whole saved exchanges."""
    if (
        packet["model"] != MODEL
        or packet["tools"] != []
        or packet["stream"] is not (case != "B10")
        or set(packet)
        != {
            "model",
            "input",
            "instructions",
            "tools",
            "stream",
            "text",
            "reasoning",
            "service_tier",
        }
        or len(packet["input"]) != 3
        or any(
            set(m) != {"role", "content"} or m["role"] != "user"
            for m in packet["input"]
        )
    ):
        raise ValueError("Unexpected writer envelope")
    first, support, current = [json.loads(m["content"]) for m in packet["input"]]
    expected = "write_current_page" if case == "B10" else "discuss"
    if (
        case not in ORDER + NEGATIVES
        or current["user_question"] != score.messages()[case]
        or first["requested_work"] != expected
        or (case in ORDER and set(first) != {"requested_work", "dialogue_reference"})
        or encode(first) != packet["input"][0]["content"]
    ):
        raise ValueError("Unexpected task frame")
    prior = [f"A{n:02}" for n in range(1, int(case[1:]))] if case in ORDER else []
    if len(history) != len(prior):
        raise ValueError("Incomplete history")
    entries = []
    for n, (key, turn) in enumerate(zip(prior, history, strict=True), 1):
        if (
            turn["user_text"] != score.messages()[key]
            or turn["lifecycle_status"] != "completed"
            or turn["sequence"] != n
            or not isinstance(turn["assistant_text"], str)
            or not turn["assistant_text"].strip()
        ):
            raise ValueError("Unverified prior speaker")
        entries.extend(
            [
                dict(role="user", content=turn["user_text"]),
                dict(role="assistant", content=turn["assistant_text"]),
            ]
        )
    if first["dialogue_reference"] != entries:
        raise ValueError("History differs from saved exchanges")
    if not entries:
        return deepcopy(packet)
    # Never parse a quote, tool result, or cited passage as another message.
    variant = deepcopy(packet)
    variant["input"][0]["content"] = encode(dict(first, dialogue_reference=[]))
    variant["input"][:0] = entries
    if reconstruct(variant, len(entries)) != packet:
        raise ValueError("Presentation does not round trip")
    return variant


def reconstruct(variant, count):
    original = deepcopy(variant)
    history = original["input"][:count]
    del original["input"][:count]
    task = original["input"][0]
    frame = json.loads(task["content"])
    if frame["dialogue_reference"] != []:
        raise ValueError("Duplicate history")
    task["content"] = encode(dict(frame, dialogue_reference=history))
    return original


def check_arc(arc):
    group, world, thread, turns = arc["A09"]
    for case in ORDER:
        folder, scope, active, prefix = arc[case]
        if (
            not thread
            or (folder, scope, active) != (group, world, thread)
            or len(prefix) != int(case[1:])
            or prefix != turns[: len(prefix)]
        ):
            raise ValueError("Divergent original arc")


def inspect(gate, run):
    git = admission.git
    if (
        git("rev-parse", "HEAD") != OVERLAY
        or git("rev-parse", "HEAD^") != PRODUCT
        or Path.cwd().resolve() != admission.ROOT.resolve()
        or git("status", "--porcelain", "--untracked-files=all")
    ):
        raise ValueError("Require clean original candidate runtime")
    receipt_path = Path(gate.load(run / "receipt.json")["path"]).resolve()
    receipt = gate.load(receipt_path)
    verified = gate.load(run / "verified.json")
    recipe = gate.load(run / "recipe.json")
    if (
        not receipt_path.is_relative_to((gate.ROOT / "receipts").resolve())
        or receipt["family"] != "buddy-think-release-integration"
        or receipt["status"] != "completed"
        or dict(receipt, status="verified") != verified
        or recipe["pair"]["arm"] != "candidate"
        or recipe["pins"]["revision"] != OVERLAY
        or receipt["actual"]["writer"] != MODEL
        or any(
            receipt["actual"][k] != git("rev-parse", "HEAD:" + k)
            for k in ("apps", "src")
        )
    ):
        raise ValueError("Unbound release comparison")
    workflow.verify_runtime(recipe["runtime"], run)
    frozen = dict(
        adapter=gate.digest(Path(__file__)),
        product=PRODUCT,
        checkout=OVERLAY,
        receipt=gate.digest(receipt_path),
        recipe=gate.digest(run / "recipe.json"),
        python=platform.python_version(),
        gate=gate.digest(gate.ROOT / "gate.py"),
        order=list(ORDER),
        negatives=list(NEGATIVES),
        inputs={},
    )
    jobs = {}
    arc = {}
    for case in ORDER + NEGATIVES:
        (d,) = run.glob("group-*/" + case)
        pins = {}

        def read(name):
            path = d / (name + ".json")
            pins[name] = gate.digest(path)
            return gate.load(path)

        history = read("history-after")
        saved = history["turns"][-1]
        before = read("history-before")
        if (
            saved["user_text"] != score.messages()[case]
            or saved["lifecycle_status"] != "completed"
            or [
                {k: v for k, v in t.items() if k != "idempotency_key"}
                for t in history["turns"][:-1]
            ]
            != before["turns"]
            or history["world_id"] != before["world_id"]
            or history["active_conversation_id"] != before["active_conversation_id"]
            or history["world_id"] != recipe["record"]["world"]
            or read("reload-evidence")["hard"]
        ):
            raise ValueError("Unverified history")
        if case in ORDER:
            arc[case] = (
                d.parent,
                history["world_id"],
                history["active_conversation_id"],
                history["turns"],
            )
        reload_evidence.check_binding(d, history, saved)
        if workflow._request_turns(
            history, read("request"), history["world_id"], browser_plan=True
        ) != [saved]:
            raise ValueError("Incorrect original attempt")
        for name in ("answer-http", "attempt-rows", "provider-calls", "request"):
            read(name)
        (attempt,) = read("context-trace")["body"]["attempts"]
        (prompt,) = [
            e
            for e in attempt["observations"]
            if e["kind"] == "prompt_reference" and e["api_mode"] == "responses"
        ]
        call = read("provider-calls")[prompt["provider_attempt_id"]]
        path = (
            d.parent
            / "artifacts/out/agent_request_evidence"
            / (str(UUID(prompt["evidence_id"])) + ".json")
        )
        pins["wire"] = gate.digest(path)
        if (
            pins["wire"] != prompt["payload_sha256"]
            or path.stat().st_size != prompt["payload_utf8_bytes"]
            or prompt["model"] != MODEL
            or call["model"] != MODEL
        ):
            raise ValueError("Unbound writer request")
        control = gate.load(path)
        variant = present(control, case, before["turns"])
        jobs[case] = (control, variant)
        frozen["inputs"][case] = pins
    check_arc(arc)
    return frozen, jobs


def schedule():
    return [
        (key, arm)
        for i, key in enumerate(ORDER)
        for arm in ((0, 1) if i % 2 == 0 else (1, 0))
    ]


def prepare(jobs, frozen):
    pins = {}
    for case in ORDER + NEGATIVES:
        original = frozen["inputs"][case]["wire"]
        for arm, packet in enumerate(jobs[case]):
            pin = asyncio.run(
                workflow._writer_replay_call(packet, streaming=packet["stream"])
            )
            if (pin["sha256"] == original) != (not arm or case in NEGATIVES):
                raise ValueError("Unexpected SDK wire change")
            pins[case, arm] = pin
    if len({p["sha256"] for p in pins.values()}) != 10:
        raise ValueError("Unexpected duplicate request")
    return pins


def specification(frozen):
    actual = dict(
        writer=MODEL, presentation="paired_original_roles", scope="fixed_prefix_writer"
    )
    plan = dict(
        baseline="integrated-fc8928e-held",
        evidence_sha256=sha256(REFERENCE.read_bytes()).hexdigest(),
        question="Can original speaker presentation alone preserve the floor constraint and rescue across both challenge turns?",
        prior_work="Hold #8158. Reject E7/E8 instruction variants. Full GM messages reached A08 and A09, but a prior assistant hazard competed with an explicit GM constraint.",
        decision="Diagnostic only. Consider replication only after blind gains on both targets, no lost pass, no new hard failure and no unresolved evidence.",
        success="Usefulness and fit 2 with correct roles, no floor collapse, hidden rescue, inside crawl, meaningful outside choices. Guard A03/A07. Investigate cost or time increases over 20%.",
        repeat_reason="New role presentation diagnosis after instruction stop. Four unchanged controls and four contrasts once, B09/B10 offline only.",
        mode="comparison",
        freeze=frozen,
        inherit=["scope", "writer"],
        changes={
            "presentation": dict(
                to=actual["presentation"],
                why="Replace nested role labels with original message roles once.",
            )
        },
    )
    return actual, plan


def execute(mode, run, plan_path, out):
    gate = admission.policy()
    frozen, jobs = inspect(gate, run)
    actual, plan = specification(frozen)
    if mode == "plan":
        with plan_path.open("x") as stream:
            json.dump(plan, stream, indent=2)
        return
    if gate.load(plan_path) != plan:
        raise ValueError("Unreviewed plan")
    live = mode == "dispatch"
    pins = {}

    def construct():
        pins.update(prepare(jobs, frozen))
        return dict(original_wires=6, changed_wires=4, identical_guards=2)

    with gate.experiment(
        FAMILY,
        plan_path,
        REFERENCE,
        actual,
        frozen,
        check=not live,
        construct=construct,
    ) as receipt:
        if not live:
            print(construct())
            return
        verified = gate.load(receipt)
        if (
            verified["status"] != "verified"
            or verified["family"] != FAMILY
            or verified["plan"] != plan
            or verified["actual"] != actual
            or verified["frozen"] != frozen
            or inspect(gate, run) != (frozen, jobs)
        ):
            raise ValueError("Unbound verification receipt")
        for prior in receipt.parent.glob("*.json"):
            if prior != receipt and gate.load(prior)["status"] != "blocked":
                raise ValueError("No repeat of this diagnostic")
        out.mkdir(mode=0o700)
        (out / "receipt.json").write_text(json.dumps(dict(path=str(receipt))))
        for case, arm in schedule():
            target = out / f"{case}-{arm}"
            target.mkdir()
            asyncio.run(
                workflow._writer_replay_call(
                    jobs[case][arm],
                    target,
                    expected_wire=pins[case, arm],
                    streaming=True,
                )
            )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("mode", choices=["plan", "check", "dispatch"])
    cli.add_argument("run", type=Path)
    cli.add_argument("manifest", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    execute(args.mode, args.run, args.manifest, args.output)
