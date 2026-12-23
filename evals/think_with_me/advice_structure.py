"""Isolate advice structure on archived final writer envelopes."""

import asyncio
import json
import os
from pathlib import Path
import sys

import generationengine
import httpx
import openai
from application_state.agent_conversation.response_prompt import SESSION_COMPARISON
from evals import jev_creative as sdk
from . import admission, session_continuity as continuity
from .full_replay import require

FAMILY = "buddy-campaign-advice-structure"
REFERENCE = Path(__file__).with_name("campaign-advice-structure.md")
RECEIPT = "9bab0d921bafe0d1eedbd52a"
SOURCE = "08dc6d93badaa72b471a9ddd1cdf580d7c3faaccf37f087f4126d6ce818b4a1c"
ORDER = tuple((i, "R04") for i in (1, 3, 5, 7, 9, 11, 13, 15, 17, 18)) + (
    (0, "cold"),
    (1, "R01"),
    (1, "R02"),
    (1, "R03"),
    (5, "R03"),
    (20, "cold"),
)
MODEL = "gpt-6-luna"
PROFILE = "advice_structure"
GUIDANCE = """When the GM asks for advice, open with a discussion segment that directly
recommends what they could do. Give each eligible option a concrete future
use, without narrating its history there. Then explain the basis by record,
grouping facts from the same passage together. Each session_record_claim
must stand on its own quote. Change claims when the supporting record
changes. Leave out background that does not affect the decision."""
BASE = "adb6dd2b32896c6804fe69b9b40564f6d9273d61"


def change(body, *, reverse=False):
    original = SESSION_COMPARISON.text
    expanded = original + "\n\n" + GUIDANCE
    prior, target = (expanded, original) if reverse else (original, expanded)
    instructions = body["instructions"]
    require(
        body["model"] == MODEL
        and body["tools"] == []
        and body["store"] is False
        and body["parallel_tool_calls"] is False
        and body["stream"] is True
        and body["service_tier"] == "fast"
        and body["reasoning"] == {"effort": "low"}
        and instructions.count(original) == 1
        and instructions.count(GUIDANCE) == int(reverse)
        and instructions.count(prior) == 1
        and body["text"]["format"]["name"] in {
            "surface_native_evidence_selectors_v2", "surface_native_evidence_selectors_v12"
        },
        "Unexpected final writer",
    )
    return dict(body, instructions=instructions.replace(prior, target))


def archive(gate, root):
    receipt = root / (RECEIPT + ".json")
    require(
        gate.digest(receipt)
        == "97327c51d0536182a14ee0327cb3756ed1c788e86ceee2ef883e77e2f0f8c087"
        and gate.load(receipt)["status"] == "completed"
        and gate.load(receipt)["family"] == "buddy-campaign-session-anchor"
        and gate.digest(root / "report.json")
        == "b0559e72f24f988306bf5a5efaa062ee0405289ac299c2065ab4f4b61674bd7e"
        and gate.load(root / "report.json")["receipt"] == RECEIPT,
        "Changed prior study",
    )
    sources = {}
    for i, key in ORDER:
        p = root / "run" / f"group-{i:02d}" / key
        h, s, _, trace = continuity.check_turn(p, "candidate", continuity.OPTIONS)
        continuity.records(p, s, h["turns"][-1], trace)
        attempt = continuity.load(p, "pi-verified")["writer_provider_attempt_ids"][-1]
        (ref,) = [
            o
            for o in trace["observations"]
            if o["kind"] == "prompt_reference"
            and o["api_mode"] == "responses"
            and o["provider_attempt_id"] == attempt
        ]
        sources[f"{i:02d}-{key}"] = (
            ref["payload_sha256"],
            continuity.payload(p.parent, ref),
        )
    require(
        len(sources) == 16
        and sdk.hash_bytes("".join(v[0] for v in sources.values()).encode()) == SOURCE,
        "Different original writer requests",
    )
    return sources


async def construct_jobs(sources):
    jobs = {}
    for key, (sha, body) in sources.items():
        original = await sdk.send(body)
        require(sdk.hash_bytes(original) == sha, "Original SDK bytes changed")
        candidate = change(body)
        changed = await sdk.send(candidate)
        restored = await sdk.send(change(candidate, reverse=True))
        require(restored == original and changed != original, "Advice failed round trip")
        jobs[key] = (candidate, changed)
    require(len({raw for _, raw in jobs.values()}) == 16, "Duplicate requests")
    return jobs


def prepare(gate, root):
    require(admission.git("rev-parse", "HEAD^") == BASE and
            all(path.startswith("evals/think_with_me/") for path in
                admission.git("diff", "--name-only", BASE, "HEAD").splitlines()),
            "Expected evaluation overlay only")
    require(
        not admission.git(
            "status",
            "--porcelain",
            "--untracked-files=all",
            "--",
            "src",
            "apps",
            "evals",
            "uv.lock",
        ),
        "Dirty evaluation tree",
    )
    files = {
        k: admission.git("rev-parse", "HEAD:" + k)
        for k in ("src", "apps", "evals", "uv.lock")
    }
    packages = {}
    for module in (generationengine, openai, httpx):
        base = Path(module.__file__).parent
        packages[module.__name__] = sdk.hash_bytes(
            json.dumps(
                {str(p.relative_to(base)): gate.digest(p) for p in base.rglob("*.py")},
                sort_keys=True,
            ).encode()
        )
    jobs = asyncio.run(construct_jobs(archive(gate, root)))
    return dict(
        files=files,
        packages=packages,
        source=SOURCE,
        prior=RECEIPT,
        base=BASE,
        gate=GATE,
        order=list(jobs),
        wires={k: sdk.hash_bytes(raw) for k, (_, raw) in jobs.items()},
    ), jobs


async def dispatch(jobs, out):
    ids = set()
    for key, (body, raw) in jobs.items():
        result = await sdk.send(
            body, (raw, os.environ["OPENAI_API_KEY"], out / (key + ".attempt.json"))
        )
        sdk.save(out / (key + ".result.json"), result)
        sdk.account(result, ids)


GATE = "aa7abb3da049f6b43f5082c910c1b1986813a59f67ed6492763da829b53127fa"


def checked_gate():
    path = Path(os.environ["DUNGEON_RESEARCH_ROOT"]) / "Research/preflight/gate.py"
    require(path.is_absolute() and sdk.hash_bytes(path.read_bytes()) == GATE, "Gate drift")
    return admission.policy()


def main(mode, root, manifest=None, out=None):
    os.umask(0o077)
    if mode == "dispatch":
        require(bool(os.environ.get("OPENAI_API_KEY", "").strip()), "Missing writer credential")
    gate = checked_gate()
    frozen, jobs = prepare(gate, root)
    actual = dict(model=MODEL, scope="final_writer", comparison=PROFILE)
    plan = dict(
        baseline="7c83d6d8efe614aca2eea7a8b02395de98e2e0e7",
        mode="comparison",
        evidence_sha256=gate.digest(REFERENCE),
        question="Can recommendation-first, record-grouped guidance improve reuse without a loss of factual precision?",
        prior_work="9bab0d921bafe0d1eedbd52a led with 47/52 and 8/10. Plan citation 2af0e801aeb9f0679120f4e9 reached 47/52 and 6/10. Same target records in all 20 reuse writers. Medium effort reached 7/10 on this prefix. Advice guidance gained reuse but lost factual controls on a different prefix.",
        decision="Isolated development only. Preserve scores and holds. No control resend, tools, retry, promotion or production.",
        success="Require 9/10 reuse or better, 6/6 factual, no new losses, no unsupported history or unresolved judgments. Report individual and combined evidence, all calls, latency and token costs.",
        inherit=["model", "scope"],
        changes=dict(comparison=dict(to=PROFILE, why="Append only the conditional advice structure guidance on the final writer, with identical original evidence and dialogue.")),
        freeze=frozen,
    )
    if mode == "plan":
        print(json.dumps(plan, indent=2))
        return
    live = mode == "dispatch"
    require(
        mode in ("dispatch", "check") and gate.load(manifest) == plan, "Changed plan"
    )
    require(not live or out is not None and not out.exists(), "Output must be fresh")

    def construct():
        require(prepare(gate, root)[0] == frozen, "Construction drift")
        return dict(wires=len(jobs), reuse=10, factual=6)

    with gate.experiment(
        FAMILY, manifest, REFERENCE, actual, frozen, check=not live, construct=construct
    ) as receipt:
        if not live:
            counts = construct()
            gate.verify_measurements(
                gate.requirements(
                    gate.load(gate.ROOT / "catalog.json")[FAMILY], actual
                ),
                counts,
            )
            print(counts)
            return
        record = gate.load(receipt)
        require(
            record["status"] == "verified"
            and record["family"] == FAMILY
            and record["actual"] == actual
            and record["plan"] == plan
            and record["frozen"] == frozen,
            "Unverified receipt",
        )
        require(
            all(
                p == receipt or gate.load(p)["status"] == "blocked"
                for p in receipt.parent.glob("*.json")
            ),
            "Prior exposure",
        )
        (receipt.parent / "synthesis.started").touch(mode=0o600, exist_ok=False)
        out.mkdir(mode=0o700)
        sdk.save(out / "receipt.json", dict(path=str(receipt)))
        asyncio.run(dispatch(jobs, out))


if __name__ == "__main__":
    main(sys.argv[1], *map(Path, sys.argv[2:]))
