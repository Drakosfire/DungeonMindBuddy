"""Isolated B01 baseline. Never dispatch from the packet or review tools."""

import argparse
import asyncio
from importlib import import_module
from pathlib import Path
import platform
from hashlib import sha256

from evals.buddy_benchmark import workflow
from evals.buddy_benchmark.artifacts import immutable_save
from evals.think_with_me import admission
from evals.twm_slice_build import inventory
from . import suite

FAMILY = "buddy-creative-partner-v1-baseline"
REFERENCE = suite.ROOT / "README.md"
MODEL = "gpt-6-luna"


def packet(messages):
    return dict(
        model=MODEL,
        instructions="You are Buddy, a creative partner for a tabletop roleplaying game master. Reply to the GM in the answer field.",
        input=messages,
        stream=False,
        tools=[],
        reasoning={"effort": "low"},
        service_tier="fast",
        max_output_tokens=1600,
        text={
            "format": dict(
                type="json_schema",
                name="creative_reply",
                strict=True,
                schema=dict(
                    type="object",
                    properties=dict(answer=dict(type="string")),
                    required=["answer"],
                    additionalProperties=False,
                ),
            )
        },
    )


def plan(gate):
    root = admission.ROOT
    if Path.cwd().resolve() != root.resolve() or admission.git(
        "status", "--porcelain", "--untracked-files=all"
    ):
        raise ValueError("Expected clean Buddy source at repository root")
    if gate.load(root / "MODEL_POLICY.json")["models"]["agent_conversation"] != MODEL:
        raise ValueError("Changed configured writer")
    suite.cases()
    actual = dict(writer=MODEL, context="supplied_role_history", effects="absent")
    freeze = dict(
        revision=admission.git("rev-parse", "HEAD"),
        gate=gate.digest(gate.ROOT / "gate.py"),
        python=platform.python_version(),
        adapter=gate.digest(Path(__file__)),
        cases=suite.CASES_SHA256,
        evaluator=admission.git("rev-parse", "HEAD:evals/creative_partner"),
        envelope=packet([]),
        requests=len(suite.IDS),
        dependencies={
            n: suite.binding(
                inventory(Path(import_module(n).__file__).resolve().parent, gate.digest)
            )
            for n in (
                "generationengine",
                "openai",
                "dungeonmind",
                "worldkeeper",
                "httpx",
                "jsonschema",
            )
        },
    )
    return actual, dict(
        baseline="creative-partner-v1-supplied-context",
        evidence_sha256=gate.digest(REFERENCE),
        question="Where does the configured writer require creative repair with all background supplied?",
        prior_work="Mounted Slice 3 scored 15/20 on different tasks. Existing scores cannot establish usability on these contrasts or arcs.",
        decision="Choose the first reproducible repair target, or recalibrate the rubric if readers disagree. No release or preference claim.",
        success="Record all 28 positions including missing work. Require at least 24 matching original usability verdicts to interpret the pilot. Review every ownership dispute.",
        repeat_reason="First calibration on this registered open development set, one original generation per reachable request.",
        mode="reproduction",
        freeze=freeze,
        inherit=sorted(actual),
        changes={},
    )


class Writer:
    def __init__(self):
        self.call = workflow._writer_replay_call

    async def construct(self):
        messages = [
            dict(role=r, content=t)
            for r, t in [
                ("user", "The roof is red."),
                ("assistant", "Understood."),
                ("user", "What color is it?"),
            ]
        ]
        for count in (1, 3):
            wire = await self.call(packet(messages[:count]))
            if wire["size"] <= 0 or len(wire["sha256"]) != 64:
                raise ValueError("Missing offline wire proof")
        return {"denied_wires": 2, "role_history": 1}

    async def answer(self, messages, target, gate):
        request = packet(messages)
        wire = await self.call(request)
        target.mkdir(mode=0o700)
        await self.call(request, target, expected_wire=wire)
        return audit(gate, target, request, wire)


def audit(gate, target, request, wire):
    from application_state.agent_conversation.source_writer_output import strict_json

    sent = gate.load(target / "wire-request.json")
    result = gate.load(target / "result.json")
    sdk = gate.load(target / "sdk-response.json")
    obs = result["observation"]
    body = sent["body"].encode()
    if (
        strict_json(sent["body"]) != request
        or not sent["provider_attempt_id"]
        or sent["sha256"] != wire["sha256"]
        or sha256(body).hexdigest() != wire["sha256"]
        or len(body) != sent["size"]
        or len(body) != wire["size"]
    ):
        raise ValueError("Changed writer input")
    if {p.stem for p in target.glob("dispatch-*.json")} != {
        "dispatch-sending",
        "dispatch-response_received",
    }:
        raise ValueError("Unexpected dispatch lifecycle")
    for status in ("sending", "response_received"):
        event = gate.load(target / f"dispatch-{status}.json")
        if (
            event["outcome"] != status
            or event["request_sha256"] != wire["sha256"]
            or event["provider_attempt_id"] != sent["provider_attempt_id"]
            or status == "response_received"
            and event["http_status"] != 200
        ):
            raise ValueError("Mismatched dispatch evidence")
    if (
        result["status"] != "diagnostic_complete"
        or obs["state"] != "completed"
        or obs["provider"] != "openai"
        or obs["provider_attempt_count"] != 1
        or obs["retry_count"] != 0
        or any(
            obs[k] != MODEL
            for k in ("requested_model", "resolved_model", "response_model")
        )
        or sdk["status"] != "completed"
        or sdk["model"] != MODEL
        or not sdk["id"]
        or sdk["id"] != obs["provider_response_id"]
        or any(
            type(obs[k]) is not int or obs[k] < 0 or obs[k] != sdk["usage"][k]
            for k in ("input_tokens", "output_tokens")
        )
    ):
        raise ValueError("Unbound writer accounting")
    if any(o["type"] not in ("reasoning", "message") for o in sdk["output"]):
        raise ValueError("Unexpected tool output")
    texts = [
        c["text"] for o in sdk["output"] if o["type"] == "message" for c in o["content"]
    ]
    if texts != [result["raw_text"]]:
        raise ValueError("Mismatched response text")
    answer = strict_json(result["raw_text"])["answer"]
    return dict(
        answer=answer if answer.strip() else None,
        attempt=sent["provider_attempt_id"],
        response=sdk["id"],
        seconds=result["elapsed_seconds"],
        cost=result["billed_cost_usd"],
        input_tokens=obs["input_tokens"],
        output_tokens=obs["output_tokens"],
    )


async def run(writer, out, gate):
    rows = suite.cases()
    records = []
    seen = set()
    for group in suite.GROUPS:
        scenario = [rows[k] for k in group]
        replies = []
        for key in group:
            request = suite.dialogue(scenario, replies)
            target = out / key
            # An unbound transport failure must stop, never trigger a replacement.
            result = await writer.answer(request, target, gate)
            if {result["attempt"], result["response"]} & seen:
                raise ValueError("Reused provider identity")
            seen.update((result["attempt"], result["response"]))
            answer = result["answer"]
            row = dict(
                id=key,
                input_sha256=suite.binding(request),
                **result,
                status="completed" if answer else "failed",
            )
            immutable_save(target, "capture", row)
            records.append(row)
            if answer is None:
                break
            replies.append(answer)
    suite.replay(records)
    immutable_save(out, "captures", dict(baseline=records))


def execute(mode, manifest, out=None):
    if mode not in ("prepare", "check", "dispatch") or manifest.suffix != ".json":
        raise ValueError("Expected baseline mode and JSON plan")
    gate = admission.policy()
    actual, expected = plan(gate)
    if mode == "prepare":
        immutable_save(manifest.parent, manifest.stem, expected)
        return
    if gate.load(manifest) != expected:
        raise ValueError("Unexpected baseline plan")
    if mode == "dispatch" and (
        not out
        or out.resolve().is_relative_to(admission.ROOT.resolve())
        or out.exists()
    ):
        raise ValueError("Use a new private directory outside Buddy")
    required = gate.requirements(gate.load(gate.ROOT / "catalog.json")[FAMILY], actual)
    if required != {"denied_wires", "role_history"}:
        raise ValueError("Unexpected construction contract")
    writer = Writer()
    frozen = expected["freeze"]
    with gate.experiment(
        FAMILY,
        manifest,
        REFERENCE,
        actual,
        frozen,
        check=mode == "check",
        construct=lambda: asyncio.run(writer.construct()),
    ) as receipt:
        if mode == "check":
            observed = asyncio.run(writer.construct())
            gate.verify_measurements(required, observed)
            print(observed)
            return
        observed = gate.load(receipt)
        if (
            observed["status"] != "verified"
            or observed["family"] != FAMILY
            or observed["actual"] != actual
            or observed["frozen"] != frozen
            or observed["plan"] != expected
            or plan(gate) != (actual, expected)
        ):
            raise ValueError("Unbound admission")
        if any(
            p != receipt and gate.load(p)["status"] != "blocked"
            for p in receipt.parent.glob("*.json")
        ):
            raise ValueError("No repeat of this baseline")
        out.mkdir(mode=0o700)
        immutable_save(out, "receipt", dict(path=str(receipt)))
        asyncio.run(run(writer, out, gate))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode", choices=("prepare", "check", "dispatch"))
    cli.add_argument("manifest", type=Path)
    cli.add_argument("--output", type=Path)
    args = cli.parse_args()
    execute(args.mode, args.manifest, args.output)
