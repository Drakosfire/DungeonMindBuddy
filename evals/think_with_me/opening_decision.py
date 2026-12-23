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

FAMILY = "buddy-campaign-opening-scope"
PRIOR = "3020074ca9a8146448900174"
PRIOR_SHA = "3028976c5f96a0b8dab4bc19355e5eaa1d30acc43f6ae52ed4d420aeb5c862f5"
TRANSFER = {
    # surface, exchange count, saved origin
    "T01": ("workspace", 0, False),
    "T02": ("build", 1, False),
    "T03": ("plan", 2, False),
    "T04": ("workspace", 3, False),
    "I01": ("build", 0, True),
    "I02": ("build", 1, True),
    "I03": ("build", 0, True),
}
REFERENCE = Path(__file__).with_name("campaign-opening-selection.md")
TEMPORAL = (
    "When a question identifies a time or session, find the records for that period. "
    "Being open does not establish that a document covers the requested time. "
    "Distinguish what was intended, prepared and played. "
    "If the user limits the question to the item in focus, respect that limit."
)
GUIDANCE = TEMPORAL + (
    " If a reply needs both a record and conversation, retrieve the record. "
    "When the user asks for creative judgment or possibilities that depend only on "
    "what they supplied, stay within the conversation and exclude outside sources."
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
    *TRANSFER,
)


def require(ok):
    if not ok:
        raise ValueError("Unbound campaign opening")


def digest(body):
    return sha256(body).hexdigest()


def source(key, recall, paired):
    if key in TRANSFER:
        (path,) = recall.glob("group-*/" + key)
        return path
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
    expected, length, saved_work = TRANSFER.get(
        key,
        (
            key if key in ORDER[:4] else "plan",
            3 if key in ("A04", "card") else 0,
            key != "workspace",
        ),
    )
    require(surface == expected)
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
    require(len(turns) == length)
    rows = tuple(
        dict(role=role, content=t[role + "_text"][:1200])
        for t in turns
        for role in ("user", "assistant")
    )
    origin = surface if saved_work else None
    require(bool(req.get("origin_work")) == bool(origin))
    draft = surface if surface in ("build", "plan") else None
    edit = draft if saved_work else None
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
        draft_origin=draft,
        suggestion_origin=edit,
        result_format="proposal_v1" if edit else None,
        capabilities=("prepare_combat",) if edit == "plan" else (),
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


def retained(gate, prior, key, job, row):
    receipt = Path(gate.load(prior / "receipt.json")["path"])
    require(gate.digest(receipt) == PRIOR_SHA)
    record = gate.load(receipt)
    require(
        receipt.stem == PRIOR
        and record["family"] == "buddy-campaign-opening-evidence"
        and record["status"] == "completed"
        and record["frozen"]["guidance"] == TEMPORAL
    )
    original = record["frozen"]["rows"][key]
    require(original == dict(row, candidate=digest(job[2])))
    folder = prior / key
    transfer.verify_body((folder / "request.json").read_bytes(), job[2])
    require(
        gate.load(folder / "events.json") == ["sending", "response_received"]
        and gate.load(folder / "http.json")["status"] == 200
    )
    votes = gate.load(folder / "response.raw")["answers"]
    require(votes == gate.load(folder / "selection.json")["votes"])
    return dict(
        receipt=gate.digest(receipt),
        response=gate.digest(folder / "response.raw"),
        selection=gate.digest(folder / "selection.json"),
        wire=original["candidate"],
    )


def prepare(gate, recall, paired, prior):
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
        row.update(control=control)
        if key not in TRANSFER:
            old = transfer.construct(parent, archived_sha256=control, evidence=TEMPORAL)
            row["temporal"] = retained(gate, prior, key, old, row)
        rows[key] = dict(row, candidate=digest(job[2]))
        jobs.append(job)
    require(len(set(r["candidate"] for r in rows.values())) == len(ORDER))
    return dict(
        files=files, packages=packages, rows=rows, order=list(ORDER), guidance=GUIDANCE
    ), jobs


def main(mode, recall, paired, prior, manifest=None, out=None):
    gate = admission.policy()
    frozen, jobs = prepare(gate, recall, paired, prior)
    actual = dict(
        model=twm_wire.MODEL, scope="opening_only", guidance="evidence_boundary"
    )
    plan = dict(
        baseline="campaign-opening-temporal-held",
        evidence_sha256=gate.digest(REFERENCE),
        mode="comparison",
        question="Can evidence guidance distinguish requests requiring a record from self-contained creative judgments?",
        prior_work="The time guidance fixed both R01 choices but kept the B09 optional offer. On the original recall schedule T04 missed the record. Seven transfer positions have only original controls.",
        decision="Historical development screen only. A clean result permits consideration of a mounted comparison, never promotion.",
        success="World discovery alone for R01, A04, B04, T01, T04, I03. Card alone on focused A04. Discussion without optional lookup for B03, B09, T02, T03, I01 and I02. Only B10 proposes. No drafts or previews.",
        inherit=["model", "scope"],
        changes=dict(
            guidance=dict(
                to="evidence_boundary",
                why="Separate required recorded evidence from self-contained creative work.",
            )
        ),
        freeze=frozen,
    )
    if mode == "plan":
        print(json.dumps(plan, indent=2))
        return
    require(mode in ("check", "dispatch") and gate.load(manifest) == plan)

    def construct():
        require(prepare(gate, recall, paired, prior)[0] == frozen)
        for job in jobs:
            asyncio.run(decide(job))
        return dict(wires=len(jobs), temporal=10, transfer=7)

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
