"""One registered Jev-only historical contrast. No application or writer."""

import asyncio
import time
from generationengine.observation import InferenceObservation
import json
import sys
from hashlib import sha256
from pathlib import Path
from uuid import UUID

import generationengine
import httpx2
import typesafe_sdk

from application_state.agent_conversation import jev_retrieval_contract as c
from application_state.agent_conversation.surface_action_catalog import (
    preview_capability,
)
from evals import twm_addition, twm_wire
from evals.twm_screen import CARD
from . import admission, opening_transfer as transfer

FAMILY = "buddy-campaign-opening-evidence"
REFERENCE = Path(__file__).with_name("campaign-opening-selection.md")
GUIDANCE = (
    "When a question identifies a time or session, find the records for that period. "
    "Being open does not establish that a document covers the requested time. "
    "Distinguish what was intended, prepared and played. "
    "If the user limits the question to the item in focus, respect that limit."
)
ORDER = (
    "workspace",
    "build",
    "plan",
    "play",
    "A04",
    "card",
    "B03",
    "B04",
    "B09",
    "B10",
)


def require(ok):
    if not ok:
        raise ValueError("Unbound campaign opening")


def digest(body):
    return sha256(body).hexdigest()


def source(key, recall, paired):
    if key in ORDER[:4]:
        return recall / f"group-{1 + 2 * ORDER.index(key):02d}" / "R01"
    (path,) = paired.glob("group-*/" + ("A04" if key == "card" else key))
    return path


def rebuild(key, path, gate):
    names = (
        "request",
        "history-before",
        "original-outcome",
        "pi-capture",
        "opening-evidence",
    )
    files = [path / (n + ".json") for n in names]
    req, history, outcome, pi, evidence = map(gate.load, files)
    saved = outcome["saved_turn"]
    opening = pi["openings"][0]
    vote = evidence["vote"]
    surface = req["surface"]["surface_id"]
    require(surface == (key if key in ORDER[:4] else "plan"))
    require(
        req["turn_id"]
        == req["client_thread_id"]
        == opening["client"]
        == saved["client_turn_id"]
    )
    require(
        req["message"] == saved["user_text"] and opening["turn"] == saved["turn_id"]
    )
    require(
        history["conversation_id"] == opening["conversation"]
        and history["world_id"] == req["owner_scope"]["world_id"] == opening["world"]
    )
    require(
        opening["attempt"] == 1 and opening["provider"] == vote["provider_attempt_id"]
    )
    require(req["client_work_state"] == "none" and not req.get("primary_work"))
    turns = sorted(history["turns"], key=lambda t: t["sequence"])
    require(len(turns) == (3 if key in ("A04", "card") else 0))
    rows = tuple(
        dict(role=role, content=t[role + "_text"][:1200])
        for t in turns
        for role in ("user", "assistant")
    )
    origin = surface if surface != "workspace" else None
    require(bool(req.get("origin_work")) == bool(origin))
    edit = surface if surface in ("build", "plan") else None
    # Synthetic host identity only. The entire exposed menu must match the retained bytes.
    parent = c.NativeRetrievalDecisionInputV2(
        request_id=UUID(opening["client"]),
        parent_attempt_id=UUID(opening["provider"]),
        scope_sha256="0" * 64,
        question=req["message"],
        candidates=(),
        dialogue=rows,
        history_format="completed_pairs" if rows else None,
        allowed_operations=("discover_more", "finish_retrieval"),
        source_authority_status="available",
        source_revision="offline",
        graph_revision=None,
        world_opening_version="v4",
        source_scope="optional_v1",
        saved_origin=origin,
        draft_origin=edit,
        suggestion_origin=edit,
        result_format="proposal_v1" if edit else None,
        capabilities=("prepare_combat",) if surface == "plan" else (),
    )
    body = transfer._wire(c.prepare_decision(parent))
    require(digest(body) == opening["digest"])
    folder = path.parent / "artifacts/out/agent_request_evidence"
    require(any(f.read_bytes() == body for f in folder.glob("*.json")))
    if key == "card":
        parent = parent.model_copy(update={"question": CARD})
    return parent, dict(
        files=[gate.digest(f) for f in files],
        original=digest(body),
        previous=None
        if key == "card"
        else vote["answers"]["requested_work"]["selected"],
    )


class Wire(twm_wire.Wire):
    async def authorize(self, p):
        c.validate_prepared_identity(p)
        require(self.body is None and p.model == twm_wire.MODEL)
        transfer.verify_body(p.body, self.expected)
        self.body = p.body
        self.destination = (p.method, p.url)
        if self.target is not None:
            (self.target / "request.json").write_bytes(self.body)
        return True

    async def handle_async_request(self, request):
        if self.target is not None:
            return await super().handle_async_request(request)
        require(
            self.raw is None
            and self.events == ["sending"]
            and request.content == self.body
            and (request.method, str(request.url)) == self.destination
        )
        answers = {}
        for q in self.request.questions:
            choice = q.options[0]
            probs = dict.fromkeys(q.options, 0.0)
            probs[choice] = 1.0
            answers[q.name] = dict(
                type="choice", choice=choice, confidence=1.0, probabilities=probs
            )
        response = httpx2.Response(
            200,
            json=dict(
                model=twm_wire.MODEL,
                answers=answers,
                usage=dict(input_tokens=1, output_tokens=1),
            ),
        )
        self.raw = await response.aread()
        return response


async def decide(job, target=None):
    parent, decision, expected = job
    wire = Wire(decision, expected, target)
    provider = twm_wire.TypeSafeDecisionProvider(
        api_key="offline" if target is None else None,
        dispatch_gate=wire,
        transport=wire,
    )
    started = time.monotonic()
    try:
        result = await provider.decide(decision)
    finally:
        await provider.aclose()
    require(wire.events == ["sending", "response_received"])
    votes = twm_addition.validate(wire.raw, decision, result)
    # The direct SDK returns the parsed choices. Project them with the
    # independently checked dispatch lifecycle, without a second call.
    result = c.DecisionResult(
        answers=result.answers,
        observation=InferenceObservation(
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
        operation=c.decode_selection(parent, result).operation,
        saved=c.selected_saved_origin(parent, result),
        draft=c.selected_draft_origin(parent, result),
        action=c.selected_world_action(parent, result),
        preview=preview_capability(result.answers["requested_work"].selected, None),
        optional=c.optional_research(parent, result),
    )


def prepare(gate, recall, paired):
    require(
        not admission.git(
            "status",
            "--porcelain",
            "--untracked-files=all",
            "--",
            "apps",
            "src",
            "evals",
            "uv.lock",
        )
    )
    files = {
        k: admission.git("rev-parse", "HEAD:" + k)
        for k in ("apps", "src", "evals", "uv.lock")
    }
    packages = {}
    for module in (generationengine, typesafe_sdk, httpx2):
        root = Path(module.__file__).parent
        packages[module.__name__] = digest(
            json.dumps(
                {str(f.relative_to(root)): gate.digest(f) for f in root.rglob("*.py")},
                sort_keys=True,
            ).encode()
        )
    rows = {}
    jobs = []
    for key in ORDER:
        parent, row = rebuild(key, source(key, recall, paired), gate)
        control = digest(transfer._wire(c.prepare_decision(parent)))
        job = transfer.construct(parent, archived_sha256=control, evidence=GUIDANCE)
        rows[key] = dict(row, control=control, candidate=digest(job[2]))
        jobs.append(job)
    require(len(set(r["candidate"] for r in rows.values())) == len(ORDER))
    return dict(
        files=files, packages=packages, rows=rows, order=list(ORDER), guidance=GUIDANCE
    ), jobs


def main(mode, recall, paired, manifest=None, out=None):
    gate = admission.policy()
    frozen, jobs = prepare(gate, recall, paired)
    actual = dict(model=twm_wire.MODEL, scope="opening_only", guidance="temporal")
    plan = dict(
        baseline="campaign-opening-retained",
        evidence_sha256=gate.digest(REFERENCE),
        mode="comparison",
        question="Does time-specific World evidence guidance preserve explicit document boundaries?",
        prior_work="Three completed campaigns had the same two Adventure R01 saved-only decisions. Writer-only variants cannot supply missing evidence.",
        decision="Historical development screen only. A clean result permits consideration of a mounted comparison, never promotion.",
        success="World discovery on all R01, A04 and B04. Card only on the focused contrast. B03 and B09 discussion without lookup, B10 proposal. No other actions or drafts.",
        inherit=["model", "scope"],
        changes=dict(
            guidance=dict(
                to="temporal",
                why="Clarify when a time reference requires World evidence.",
            )
        ),
        freeze=frozen,
    )
    if mode == "plan":
        print(json.dumps(plan, indent=2))
        return
    require(mode in ("check", "dispatch") and gate.load(manifest) == plan)

    def construct():
        require(prepare(gate, recall, paired)[0] == frozen)
        for job in jobs:
            asyncio.run(decide(job))
        return dict(wires=len(jobs), retained=9, derived=1)

    live = mode == "dispatch"
    with gate.experiment(
        FAMILY, manifest, REFERENCE, actual, frozen, check=not live, construct=construct
    ) as receipt:
        if not live:
            metrics = construct()
            gate.verify_measurements(
                gate.requirements(
                    gate.load(gate.ROOT / "catalog.json")[FAMILY], actual
                ),
                metrics,
            )
            print(metrics)
            return
        record = gate.load(receipt)
        require(
            record["status"] == "verified"
            and record["family"] == FAMILY
            and record["actual"] == actual
            and record["plan"] == plan
            and record["frozen"] == frozen
        )
        require(
            all(
                p == receipt or gate.load(p)["status"] == "blocked"
                for p in receipt.parent.glob("*.json")
            )
        )
        (receipt.parent / "opening.started").touch(mode=0o600, exist_ok=False)
        out.mkdir(mode=0o700)
        (out / "receipt.json").write_text(json.dumps(dict(path=str(receipt))))
        for key, job in zip(ORDER, jobs, strict=True):
            folder = out / key
            folder.mkdir()
            row = asyncio.run(decide(job, folder))
            (folder / "selection.json").write_text(json.dumps(row))


if __name__ == "__main__":
    main(sys.argv[1], *map(Path, sys.argv[2:]))
