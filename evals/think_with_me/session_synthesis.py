"""One isolated comparison component on archived final writer envelopes."""

import asyncio
from copy import deepcopy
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

FAMILY = "buddy-campaign-advice-premises"
REFERENCE = Path(__file__).with_name("campaign-ground-advice.md")
RECEIPT = "cf0ea11d666b70ccc11837d3"
SOURCE = "43a947964faa37c7a7dd48f16d188c981b56d65511d16263a37736f6853b0139"
ORDER = tuple((i, "R04") for i in (1, 3, 5, 7, 9, 11, 13, 15, 17, 18)) + (
    (0, "cold"),
    (1, "R01"),
    (1, "R02"),
    (1, "R03"),
    (5, "R03"),
    (20, "cold"),
)
MODEL = "gpt-6-luna"
PROFILE = "advice_premises"
ORDER_CONTROL = "4c7b85293fde6c1b43bef29b512af90f6a23c81f525b3eb78ccee134e1a33438"
ORDER_RECEIPT = "8e8f817ff9dd085b1b60a3d1"
PREMISES = """When suggesting what to do next, check what your wording implies about
the past. Describe the proposed action directly. Say it would repeat, resume
or change an earlier action only if the cited evidence establishes that
history. Keep the recommendation within the set you identified."""
CONTROL = "47af6126ed191d14d6f5ce3bff351d8b79bfcafbcd073475bd370fa506ce6210"
BEFORE = ("kind", "text", "selection_id", "supporting_quote")
AFTER = ("kind", "selection_id", "supporting_quote", "text")
RESOLVED = """Resolve the session before naming any entries. Use the GM's latest correction
to identify both the session and the category requested. If a single session
cannot be identified, ask only which one the GM means. Stop there. Otherwise
keep other sessions out unless the GM wants a comparison.""" + "\n\n" + SESSION_COMPARISON.text


SUPPORT = """Write each session_record_claim so someone opening just that citation can
verify the whole statement. State one fact at a time. If explaining how a
decision changed between planning, preparation and play, give each stage
its own claim and quote. Quote enough to show the fact. Put your synthesis
and recommendations in separate prose after the supporting facts."""
GUIDANCE = RESOLVED + "\n\n" + SUPPORT


def change(body):
    require(
        body["model"] == MODEL
        and body["tools"] == []
        and body["store"] is False
        and body["parallel_tool_calls"] is False
        and body["stream"] is True
        and body["service_tier"] == "fast"
        and body["reasoning"] == {"effort": "low"}
        and body["instructions"].count(SESSION_COMPARISON.text) == 1
        and GUIDANCE not in body["instructions"],
        "Unexpected final writer",
    )
    return dict(
        body,
        instructions=body["instructions"].replace(SESSION_COMPARISON.text, GUIDANCE),
    )


def archive(gate, root):
    receipt = root / (RECEIPT + ".json")
    require(
        gate.digest(receipt)
        == "07cca441078589292b583e8c2056e2486ce63ea0688baaebe80cf90ea60b94c9"
        and gate.load(receipt)["status"] == "completed"
        and gate.load(receipt)["family"] == "buddy-campaign-ground-advice"
        and gate.digest(root / "report.json")
        == "80ce05227034b7249367014cebaff103a1e031cf0b9d4900de58327f6bb39a1b"
        and gate.load(root / "report.json")["receipt"] == RECEIPT,
        "Changed prior study",
    )
    receipt = root.parent / "quote-order" / (ORDER_RECEIPT + ".json")
    require(gate.digest(receipt) == "bf1808d9920925f0c597faf9ad392cb76b63db8f5d9cd6a799ff649fc89376eb"
            and gate.load(receipt)["status"] == "completed", "Wrong quote-order receipt")
    sources = {}
    for i, key in ORDER:
        p = root / "run" / f"group-{i:02d}" / key
        h, s, _, trace = continuity.check_turn(p, "candidate", continuity.OPTIONS)
        continuity.records(p, s, h["turns"][-1], trace, legacy=True)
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


def reorder(body, *, reverse=False):
    candidate = deepcopy(body)
    variants = candidate["text"]["format"]["schema"]["properties"]["answer_segments"]["items"]["anyOf"]
    claims = [v for v in variants if v.get("properties", {}).get("kind", {}).get("const") == "session_record_claim"]
    require(len(claims) == 1, "Missing or repeated session schema")
    claim = claims[0]
    before, after = (AFTER, BEFORE) if reverse else (BEFORE, AFTER)
    props = claim["properties"]
    require(tuple(props) == before and tuple(claim["required"]) == before
            and claim["additionalProperties"] is False, "Changed session fields")
    claim["properties"] = {key: props[key] for key in after}
    claim["required"] = list(after)
    return candidate


def advice(body, *, reverse=False):
    text = body["instructions"]
    before, after = GUIDANCE, GUIDANCE + "\n\n" + PREMISES
    if reverse:
        before, after = after, before
    require(text.count(before) == 1 and text.count(PREMISES) == int(reverse),
            "Missing or duplicated advice change")
    return dict(body, instructions=text.replace(before, after))


async def construct_jobs(sources):
    jobs = {}
    controls = []
    ordered = []
    for key, (sha, body) in sources.items():
        original = await sdk.send(body)
        require(sdk.hash_bytes(original) == sha, "Original SDK bytes changed")
        control = change(body)
        previous = await sdk.send(control)
        controls.append(sdk.hash_bytes(previous))
        prior = reorder(control)
        quote_first = await sdk.send(prior)
        ordered.append(sdk.hash_bytes(quote_first))
        candidate = advice(prior)
        changed = await sdk.send(candidate)
        restored = await sdk.send(advice(candidate, reverse=True))
        require(restored == quote_first and quote_first != changed, "Advice failed round trip")
        jobs[key] = (candidate, changed)
    require(sdk.hash_bytes("".join(controls).encode()) == CONTROL, "Individual support control drift")
    require(sdk.hash_bytes("".join(ordered).encode()) == ORDER_CONTROL, "Quote-first drift")
    require(len({raw for _, raw in jobs.values()}) == 16, "Duplicate requests")
    return jobs


def prepare(gate, root):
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
        change=sdk.hash_bytes(PREMISES.encode()),
        ordered=ORDER_CONTROL,
        quote_receipt=ORDER_RECEIPT,
        control=CONTROL,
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


def main(mode, root, manifest=None, out=None):
    gate = admission.policy()
    frozen, jobs = prepare(gate, root)
    actual = dict(model=MODEL, scope="final_writer", comparison=PROFILE)
    plan = dict(
        baseline="quote-order-final-writers",
        mode="comparison",
        evidence_sha256=gate.digest(REFERENCE),
        question="Does checking historical implications of advice recover correct recommendations without losing individual quote support?",
        prior_work="Quote order 8e8f817ff9dd085b1b60a3d1 achieved 6/10 reuse, 6/6 factual, 9/10 complete quote support. Three recommendations implied a prior action without support. Individual support reached 10/10 content but only 6/10 joint. Mounted #8683 had all three types available for four failed recommendations.",
        decision="Writer diagnostic only. No mounted or promotion credit. Any lost pass, unsupported assertion or unresolved support holds.",
        success="Require 10/10 reuse and 6/6 factual, all required sources, every R04 claim supported by its own quote, no unsupported implication in advice. Two readers per dimension. Unknowns and splits hold.",
        inherit=["model", "scope"],
        changes=dict(
            comparison=dict(
                to=PROFILE,
                why="Only add the advice premise instruction after individual support, retaining quote-first order. No changed evidence, history, schema or model versus the quote-first control.",
            )
        ),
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
