"""Independent evidence questions in one isolated Jev request. No action driver."""

import asyncio
import json
from pathlib import Path
import sys
import time
from uuid import UUID

from generationengine.types import ChoiceDecisionQuestion
from . import opening_decision as old
from . import opening_transfer as transfer
from .session_continuity import inspect_group

FAMILY = "buddy-campaign-research-parts"
PROFILE = "independent_needs"
REFERENCE = Path(__file__).with_name("campaign-ground-advice.md")
RUNS = ("recall-main", "options-main", "ground-advice")
PARTS = {
    "discussion": "what the user or assistant said in chat, including present constraints on ideas, decisions, corrections or proposals",
    "intent": "the original plan, including options that may never have been prepared",
    "preparation": "the actual preparation or roster before play",
    "events": "the session account of play, including what occurred or went unused",
}


def questions():
    return tuple(
        ChoiceDecisionQuestion(
            name=key,
            options=("needed", "unneeded"),
            question=f"Does any part of the current request require {meaning}? Decide independently of the other parts. Respect source restrictions.",
            option_descriptions={
                "needed": "At least one requested conclusion depends on this source. A summary cannot verify its original.",
                "unneeded": "This source would only provide background, resolve a reference or inspire an idea, or the user excludes it.",
            },
        )
        for key, meaning in PARTS.items()
    )


def variant(parent, original):
    old.require(
        parent.presentation is None
        and parent.history_format == "completed_pairs"
        and parent.source_scope == "optional_v1"
    )
    decision = old.c.prepare_decision(parent)
    wire = transfer._wire(decision)
    old.require(old.digest(wire) == original)
    extra = questions()
    candidate = type(decision).model_validate(
        {**decision.model_dump(), "questions": (*decision.questions, *extra)}
    )
    expected = json.loads(wire)
    for q in extra:
        old.require(q.name not in expected["questions"])
        expected["questions"][q.name] = dict(
            type="choice", instructions=q.question, criteria=q.option_descriptions
        )
    old.require(
        candidate.state == decision.state
        and candidate.questions[: -len(extra)] == decision.questions
    )
    return parent, candidate, transfer._encode(expected)


def rebuild(path, gate):
    key = path.name
    if key.startswith("T"):
        return old.rebuild(key, path, gate)
    files = [
        path / (n + ".json")
        for n in (
            "request",
            "history-before",
            "original-outcome",
            "pi-capture",
            "opening-evidence",
        )
    ]
    req, history, outcome, pi, evidence = map(gate.load, files)
    saved = outcome["saved_turn"]
    opening = pi["openings"][0]
    old.require(
        req["surface"]["surface_id"] == "workspace"
        and req["client_work_state"] == "none"
        and not req.get("primary_work")
        and not req.get("origin_work")
        and opening["attempt"] == 1
        and opening["provider"] == evidence["vote"]["provider_attempt_id"]
        and req["turn_id"]
        == req["client_thread_id"]
        == opening["client"]
        == saved["client_turn_id"]
        and opening["turn"] == saved["turn_id"]
        and req["message"] == saved["user_text"]
        and history["conversation_id"]
        == opening["conversation"]
        == saved["conversation_id"]
        and history["world_id"]
        == req["owner_scope"]["world_id"]
        == opening["world"]
        == saved["world_id"]
        and len(history["turns"]) == int(key[1:]) - 1
    )
    parent = old.c.NativeRetrievalDecisionInputV2(
        request_id=UUID(opening["client"]),
        parent_attempt_id=UUID(opening["provider"]),
        scope_sha256="0" * 64,
        question=req["message"],
        candidates=(),
        dialogue=tuple(
            dict(role=role, content=t[role + "_text"][:1200])
            for t in history["turns"]
            for role in ("user", "assistant")
        ),
        history_format="completed_pairs",
        allowed_operations=("discover_more", "finish_retrieval"),
        source_authority_status="available",
        source_revision="offline",
        graph_revision=None,
        world_opening_version="v4",
        source_scope="optional_v1",
    )
    wire = transfer._wire(old.c.prepare_decision(parent))
    old.require(
        old.digest(wire) == opening["digest"]
        and any(
            f.read_bytes() == wire
            for f in (path.parent / "artifacts/out/agent_request_evidence").glob(
                "*.json"
            )
        )
    )
    return parent, dict(
        files=[gate.digest(f) for f in files],
        original=opening["digest"],
        previous=evidence["vote"]["answers"]["requested_work"]["selected"],
    )


def classify(vote):
    selected = vote["choice"]
    values = vote["probabilities"]
    old.require(set(values) == {"needed", "unneeded"} and selected in values)
    other = "unneeded" if selected == "needed" else "needed"
    return selected if values[selected] > max(0.5, values[other]) else "unknown"


async def decide(job, target=None):
    parent, decision, expected = job
    wire = old.Wire(decision, expected, target)
    provider = old.twm_wire.TypeSafeDecisionProvider(
        api_key="offline" if target is None else None,
        dispatch_gate=wire,
        transport=wire,
    )
    started = time.monotonic()
    try:
        result = await provider.decide(decision)
    finally:
        await provider.aclose()
    old.require(wire.events == ["sending", "response_received"])
    votes = old.twm_addition.validate(wire.raw, decision, result)
    # Extra votes are observations only. The legacy decoder sees its exact question set.
    legacy = old.c.DecisionResult(
        answers={k: v for k, v in result.answers.items() if k not in PARTS},
        observation=old.InferenceObservation(
            provider=decision.provider,
            resolved_model=decision.model,
            response_model=result.response_model,
            latency_ms=int((time.monotonic() - started) * 1000),
            retry_count=decision.max_transport_retries,
            state="completed",
            provider_attempt_count=wire.events.count("sending"),
        ),
    )
    return dict(
        votes=votes,
        parts={k: classify(votes[k]) for k in PARTS},
        operation=old.c.decode_selection(parent, legacy).operation,
        saved=old.c.selected_saved_origin(parent, legacy),
        draft=old.c.selected_draft_origin(parent, legacy),
        action=old.c.selected_world_action(parent, legacy),
        preview=old.preview_capability(legacy.answers["requested_work"].selected, None),
        optional=old.c.optional_research(parent, legacy),
    )


def prepare(gate, root):
    old.require(
        not old.admission.git(
            "status",
            "--porcelain",
            "--untracked-files=all",
            "--",
            "src",
            "apps",
            "evals",
            "uv.lock",
        )
    )
    files = {
        k: old.admission.git("rev-parse", "HEAD:" + k)
        for k in ("apps", "src", "evals", "uv.lock")
    }
    packages = {}
    for module in (old.generationengine, old.typesafe_sdk, old.httpx2):
        folder = Path(module.__file__).parent
        packages[module.__name__] = old.digest(
            json.dumps(
                {
                    str(f.relative_to(folder)): gate.digest(f)
                    for f in folder.rglob("*.py")
                },
                sort_keys=True,
            ).encode()
        )
    rows, jobs, unique, origins = {}, {}, {}, set()
    for run in RUNS:
        for group, keys in (
            ("group-22", ("T02", "T03", "T04")),
            ("group-01", ("R02", "R03", "R04")),
        ):
            directory = root / run / "run" / group
            inspect_group(directory)
            for key in keys:
                parent, row = rebuild(directory / key, gate)
                origins.add(row["original"])
                job = variant(parent, row["original"])
                digest = old.digest(job[2])
                name = f"{run}-{key}"
                representative = unique.setdefault(digest, name)
                old.require(representative.endswith(key))
                jobs.setdefault(representative, job)
                rows[name] = dict(row, candidate=digest, representative=representative)
    old.require(
        len(rows) == 18
        and len(jobs) == len(unique) == len(origins) == 17
        and origins.isdisjoint(unique)
    )
    return dict(
        files=files,
        packages=packages,
        rows=rows,
        order=list(jobs),
        wires={k: old.digest(job[2]) for k, job in jobs.items()},
    ), jobs


def main(mode, root, manifest=None, out=None):
    gate = old.admission.policy()
    inputs = gate, root
    frozen, jobs = prepare(*inputs)
    actual = dict(model=old.twm_wire.MODEL, scope="opening_only", decomposition=PROFILE)
    plan = dict(
        baseline="original-verified-followups",
        evidence_sha256=gate.digest(REFERENCE),
        mode="comparison",
        question="Can a single decision independently identify required sources on mixed attribution, correction and reuse?",
        prior_work="The original three historical T04s, earlier source label and evidence wording all missed independent research. The retained R sequences test transfer.",
        decision="Diagnostic only. Any missing, unknown or extraneous part holds. Preserve existing grades and route failures. Additional votes confer no authority.",
        success="T02 and T03 discussion only. T04 discussion and events. R02 preparation only, R03 events only, R04 intent, preparation and events. Require strict majorities on all four parts. Report legacy routes and optional offers separately. Any action or editor access vetoes.",
        inherit=["model", "scope"],
        changes=dict(
            decomposition=dict(
                to=PROFILE,
                why="Append four independent evidence questions without modifying the original menu or history.",
            )
        ),
        freeze=frozen,
    )
    if mode == "plan":
        print(json.dumps(plan, indent=2))
        return
    live = mode == "dispatch"
    old.require(mode in ("check", "dispatch") and gate.load(manifest) == plan)
    old.require(not live or out is not None and not out.exists())

    def construct():
        old.require(prepare(*inputs)[0] == frozen)
        for job in jobs.values():
            asyncio.run(decide(job))
        return dict(
            wires=len(jobs), retained=len(frozen["rows"]), reconstructed=len(jobs)
        )

    with gate.experiment(
        FAMILY, manifest, REFERENCE, actual, frozen, check=not live, construct=construct
    ) as receipt:
        if not live:
            metrics = construct()
            record = gate.load(gate.ROOT / "catalog.json")[FAMILY]
            gate.verify_measurements(gate.requirements(record, actual), metrics)
            print(metrics)
            return
        record = gate.load(receipt)
        old.require(
            record["status"] == "verified"
            and record["family"] == FAMILY
            and record["actual"] == actual
            and record["plan"] == plan
            and record["frozen"] == frozen
        )
        old.require(
            all(
                p == receipt or gate.load(p)["status"] == "blocked"
                for p in receipt.parent.glob("*.json")
            )
        )
        (receipt.parent / "opening.started").touch(mode=0o600, exist_ok=False)
        out.mkdir(mode=0o700)
        (out / "receipt.json").write_text(json.dumps(dict(path=str(receipt))))
        for key, job in jobs.items():
            folder = out / key
            folder.mkdir(mode=0o700)
            result = asyncio.run(decide(job, folder))
            (folder / "selection.json").write_text(json.dumps(result))


if __name__ == "__main__":
    main(sys.argv[1], *map(Path, sys.argv[2:]))
