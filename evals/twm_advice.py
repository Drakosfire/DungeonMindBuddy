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


FAMILY = "buddy-think-conditional-advice"
PRODUCT = "fc8928e533821996445529e584d71b8c8508b840"
OVERLAY = "fb2d818e68d96fa40475ef59c3804824f0a23e4b"
MODEL = "gpt-6-luna"
ORDER = ("B09", "B02", "B07", "B08")
NEGATIVES = ("B03", "B10")
REFERENCE = (
    Path(__file__).resolve().parent / "think_with_me/release-integration-2026-12-20.md"
)


GUIDANCE = (
    "When asked to recommend between alternatives, weigh their practical tradeoffs "
    "and pick one under an explicit assumption if context is incomplete. "
    "Keep assumptions separate from established facts."
)


def present(packet, case, history):
    """Keep the exact task and arguments. Only the instructions may change."""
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
        or history
        or first["dialogue_reference"] != []
        or GUIDANCE in packet["instructions"]
    ):
        raise ValueError("Unexpected task frame")
    result = deepcopy(packet)
    if case in ORDER:
        result["instructions"] += "\n" + GUIDANCE
    return result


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
    conversations = set()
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
        thread = history["active_conversation_id"]
        if not thread or thread in conversations:
            raise ValueError("Contrast thread reused")
        conversations.add(thread)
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
    if len({jobs[k][0]["instructions"] for k in ORDER}) != 1:
        raise ValueError("Different baseline instructions")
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
        writer=MODEL, presentation="conditional_advice", scope="fixed_prefix_writer"
    )
    plan = dict(
        baseline="integrated-fc8928e-held",
        evidence_sha256=sha256(REFERENCE.read_bytes()).hexdigest(),
        question="Does conditional advice improve recommendations under incomplete context without changing unrelated requests?",
        prior_work="Hold #8158 and #8187. Identical B09 writer inputs gave refusal or an incomplete recommendation. Earlier evidence-request changes mixed search and advice. No role, preparation or continuity changes.",
        decision="Diagnostic only. Consider replication only after blind gain on B09, no lost pass, no new hard failure and no unresolved evidence.",
        success="B09 must improve to pass, compare alternatives and justify one. Usefulness and fit 2. No control preference. Preserve B02 B07 B08. Investigate cost or time increases over 20%.",
        repeat_reason="First isolated conditional-advice comparison. Four unchanged controls and four contrasts once, B03/B10 offline only.",
        mode="comparison",
        freeze=frozen,
        inherit=["scope", "writer"],
        changes={
            "presentation": dict(
                to=actual["presentation"],
                why="Change the handling of incomplete context only for requested recommendations.",
            )
        },
    )
    return actual, plan


def check_counts(gate, actual, counts):
    record = gate.load(gate.ROOT / "catalog.json")[FAMILY]
    gate.verify_measurements(gate.requirements(record, actual), counts)
    return counts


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
            print(check_counts(gate, actual, construct()))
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
        # Exclusive persistent claim before the first possible provider call.
        (receipt.parent / "advice.started").touch(mode=0o600, exist_ok=False)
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
