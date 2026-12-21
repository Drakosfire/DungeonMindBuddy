"""Offline only. Compare World opening menus with synthetic choice decoding."""

import json
import subprocess
import sys
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from uuid import UUID

PINS = [
    "f92b85196a18290a25e4b23595324b660cc8844c",
    "105680befe9e22a3716102d431e4c9ad9a777de0",
]
FAMILY = "buddy-think-screen-construction"
REFERENCE = (
    Path(__file__).resolve().parent / "think_with_me/world-page-result-2026-12-20.md"
)
CARD = "What did I establish about the brass wheel and the stair gate? Check only this saved card."


def digest(x):
    return sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()


def require(test):
    if not test:
        raise ValueError("Unbound screen construction")


def worker(items, vote=None, *, expose=False):
    from application_state.agent_conversation.jev_retrieval_contract import (
        ChoiceDecisionAnswer,
        DecisionResult,
        decode_selection,
    )
    from types import SimpleNamespace as NS
    from datetime import datetime, timezone
    from apps.live_control_server.models.agent_turn import AgentTurnRequest
    from apps.live_control_server.services.agent_turn_service import (
        _submitted_turn_intent,
    )
    from apps.live_control_server.services.plan_jev_dispatch import PlanJevDispatch
    from application_state.agent_conversation.native_context import (
        NativePlayWorldPendingV1,
    )
    from application_state.agent_conversation.native_corpus import (
        NativeCorpusAuthorityV1,
    )
    from application_state.agent_conversation.service import ConversationAdmission
    from application_state.agent_conversation.types import Conversation
    from application_state.agent_conversation.jev_retrieval_contract import (
        prepare_decision,
        RetrievalDialogue,
    )

    def denied(*a, **k):
        raise AssertionError("opening must not read or execute")

    def opening(body, rows):
        req = AgentTurnRequest.model_validate(body)
        world = req.owner_scope.world_id
        require(req.world_question and req.client_work_state == "none")
        base = req.conversation_baseline
        now = datetime(2026, 12, 20, tzinfo=timezone.utc)
        conv = Conversation(
            conversation_id=base.expected_active_conversation_id,
            world_id=world,
            status="active",
            revision=1,
            next_turn_sequence=1 + len(rows) // 2,
            created_at=now,
            updated_at=now,
            archived_at=None,
        )
        actor = NS(
            role="gm",
            subject="fixture",
            auth_method="local_operator",
            managed_world_id=world,
        )
        if not req.origin_work:
            from apps.live_control_server.services.hosted_native_graph_access import (
                HostedOwnerGraphPrincipal,
            )

            actor = HostedOwnerGraphPrincipal(
                role="gm",
                subject="hosted_dms:fixture",
                dms_subject="fixture",
                auth_method="hosted_owner",
                managed_world_id=world,
            )
        req._admission = ConversationAdmission(
            world,
            actor.subject,
            req.turn_id,
            conv,
            base.expected_pointer_revision,
            base.observed_reply_id,
            None,
            None,
        )
        ref = dict(
            authority_id="fixture", revision="synthetic", descriptor_sha256="1" * 64
        )
        auth = NativeCorpusAuthorityV1(
            managed_world_id=world,
            native_world_id="fixture",
            binding_version=1,
            revision_id="fixture-revision",
            domain_ref=ref,
            profile_ref=ref,
            acquisition_epoch=0,
        )
        a = NS(
            request=req,
            world_id=world,
            native_principal=actor,
            submitted_intent=_submitted_turn_intent(req, world_id=world),
            fence=None,
            native_source_authority=auth,
            native_query=NativePlayWorldPendingV1(
                managed_world_id=world, question=req.message
            ),
            draft_reader=denied if req.origin_work else None,
            resolve_saved_context=denied if req.origin_work else None,
            authorize_saved_context=denied,
        )
        d = PlanJevDispatch(
            a,
            (),
            dialogue=tuple(RetrievalDialogue.model_validate(row) for row in rows),
            allowed_operations=("discover_more", "finish_retrieval"),
        )
        return d.parent, prepare_decision(d.parent)

    for body, rows in items:
        parent, d = opening(body, rows)
        require(
            parent.world_opening_version == "v4"
            and d.model == "jev-1.14.0"
            and d.provider == "typesafe"
        )
        if expose:
            yield parent, d
            continue
        (q,) = d.questions
        require(
            q.name == "requested_work" and set(q.options) == set(q.option_descriptions)
        )
        operations = {}
        for label in q.options if vote is None else [vote["choice"]]:
            answer = ChoiceDecisionAnswer.model_validate_json(
                json.dumps(
                    dict(kind="choice", selected=label)
                    if vote is None
                    else dict(
                        kind="choice",
                        selected=label,
                        probabilities=vote["probabilities"],
                        confidence=vote["confidence"],
                    )
                )
            )
            result = DecisionResult.model_construct(
                answers={"requested_work": answer},
                observation=NS(
                    state=NS(value="completed"),
                    retry_count=0,
                    provider_attempt_count=1,
                    provider=d.provider,
                    resolved_model=d.model,
                    response_model=d.model,
                ),
            )
            from application_state.agent_conversation import (
                jev_retrieval_contract as contract,
            )

            operations[label] = [
                decode_selection(parent, result).operation,
                contract.selected_screen(parent, result),
                contract.selected_saved_origin(parent, result),
                contract.selected_draft_origin(parent, result),
                contract.selected_world_action(parent, result),
            ]
            if vote is not None:
                from application_state.agent_conversation.native_retrieval import (
                    revision_response,
                )
                from application_state.agent_conversation.surface_action_catalog import (
                    preview_capability,
                )

                operations[label].append(
                    preview_capability(label, revision_response(parent, result))
                )
        yield dict(
            request=d.model_dump(mode="json"),
            screen=parent.screen_key,
            operations=operations,
        )


def state(body, rows):
    pairs = [
        dict(earlier_request=a["content"][:1200], earlier_reply=b["content"][:1200])
        for a, b in zip(rows[::2], rows[1::2], strict=True)
    ]
    s = dict(surface="world", user_utterance=body["message"])
    if pairs:
        s["completed_exchanges"] = pairs[-3:]
    return s


def archive(run, case):
    from evals.think_with_me import reload_evidence, score, world_projection

    (d,) = run.glob("group-*/" + case)

    def read(key):
        return json.loads((d / (key + ".json")).read_bytes())

    body = read("request")
    after = read("history-after")
    saved = after["turns"][-1]
    reload_evidence.check_binding(d, after, saved)
    before = read("history-before")
    require(
        saved["user_text"] == body["message"] == score.messages()[case]
        and saved["lifecycle_status"] == "completed"
        and not read("reload-evidence")["hard"]
    )
    require(
        after["world_id"] == before["world_id"] == body["owner_scope"]["world_id"]
        and after["active_conversation_id"]
        == before["active_conversation_id"]
        == body["conversation_baseline"]["expected_active_conversation_id"]
    )
    require(
        [
            {k: v for k, v in t.items() if k != "idempotency_key"}
            for t in after["turns"][:-1]
        ]
        == before["turns"]
    )
    rows = [
        dict(role=r, content=t[r + "_text"])
        for t in before["turns"]
        for r in ("user", "assistant")
    ]
    require(len(rows) == {"A06": 10, "A04": 6}.get(case, 0))
    (attempt,) = read("context-trace")["body"]["attempts"]
    event = next(
        e
        for e in attempt["observations"]
        if e["kind"] == "prompt_reference" and e["api_mode"] == "decision"
    )
    original = world_projection.payload(d.parent, event)
    prior = deepcopy(original["state"])
    if case == "A04":
        require(prior.pop("page_at_send") == "Adventure")
    require(prior == state(body, rows))
    origin = body["origin_work"]
    require(
        origin["scene_saved"]
        and origin["playable_target"]["id"] == "scene:crossing"
        and origin["work"]["expected_content_sha256"]
        == "334adac543f51b401a0f9a650bf36d52dd5dd45c4ed81ce4bc7b8db65698d5f1"
    )
    require(
        body.setdefault("page_key", "plan") == body["surface"]["surface_id"] == "plan"
    )
    return [body, rows], digest(
        [before, after, read("request"), event["payload_sha256"]]
    )


def inputs(folder, old, new):
    def fixture(name, pin):
        data = (folder / (name + ".json")).read_bytes()
        require(sha256(data).hexdigest() == pin)
        return json.loads(data)

    s = fixture(
        "screen-prefix",
        "88af6781916b2abcbf59c5018bd75749035fa8f08b597e3f22746e3d2ba517e3",
    )
    e = fixture(
        "unbound-encounter",
        "52cc8b6f9646b550290564d64dedbf0298a13f829edd8604cb9f1a94ecdcfd84",
    )
    plans, pins = zip(
        *(
            archive(new if c == "A04" else old, c)
            for c in ("B01", "B04", "A06", "B10", "A04")
        )
    )

    def workspace(page, key, message, rows):
        body = deepcopy(plans[0][0])
        del body["origin_work"]
        body.update(
            client_thread_id=key,
            turn_id=key,
            message=message,
            page_key=page,
            surface=dict(surface_id="workspace", instance_id=page),
            conversation_baseline=dict(
                expected_active_conversation_id=str(
                    UUID(int=2 if page == "combat" else 1)
                ),
                expected_pointer_revision=1,
                observed_reply_id=s["turn_ids"][0] if rows else None,
            ),
        )
        return [body, rows]

    graph = workspace(s["original_page"], s["turn_ids"][0], s["prior_user"], [])
    players = workspace(
        s["page_key"],
        s["turn_ids"][1],
        s["user_question"],
        [
            dict(role="user", content=s["prior_user"]),
            dict(role="assistant", content=s["prior_reply"]),
        ],
    )
    combat = workspace(e["page_key"], e["turn_id"], e["user_question"], [])
    card = deepcopy(plans[-1])
    card[0]["message"] = CARD
    return [graph, players, *plans[:-1], card, plans[-1], combat], list(pins)


WORKSPACE = [
    "discuss",
    "read_source",
    "editable_chat_drafts",
    "preview_sky_accent",
    "preview_theme_accent",
    "revise_passage",
    "preview_revise_passage",
]
PLAN = [
    "discuss",
    "read_source",
    "read_saved_work",
    "read_saved_work_and_source",
    "read_current_draft",
    "read_draft_and_source",
    "editable_chat_drafts",
    "preview_sky_accent",
    "preview_theme_accent",
    "propose_adventure_edit",
    "propose_adventure_edit_with_source",
    "prepare_combat",
    "preview_prepare_combat",
]


def provenance(gate, run, family, revision):
    path = Path(gate.load(run / "receipt.json")["path"]).resolve()
    require(path.is_relative_to((gate.ROOT / "receipts").resolve()))
    receipt = gate.load(path)
    recipe = gate.load(run / "recipe.json")
    require(
        receipt["family"] == family
        and receipt["status"] == "completed"
        and dict(receipt, status="verified") == gate.load(run / "verified.json")
        and recipe["pair"]["arm"] == "candidate"
        and recipe["pins"]["revision"] == revision
    )
    return digest([receipt, recipe])


def compare(item, a, b):
    body, rows = item
    b = deepcopy(b)
    require(a["screen"] is None and b["screen"] == body["page_key"])
    b["screen"] = None
    require(a["request"]["state"] == state(body, rows))
    (q,) = b["request"]["questions"]
    require(
        a["request"]["questions"][0]["options"]
        == (PLAN if "origin_work" in body else WORKSPACE)
    )
    require(
        q["options"].pop(2) == "describe_screen"
        and q["option_descriptions"].pop("describe_screen")
    )
    require(
        b["operations"].pop("describe_screen")
        == ["finish_retrieval", body["page_key"], None, None, None]
        and a == b
    )


def build(root, pin, jobs):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, text=True).strip()

    require(git("rev-parse", "HEAD") == pin and not git("status", "--porcelain"))

    raw = subprocess.check_output(
        [sys.executable, "-B", str(Path(__file__).resolve()), "worker"],
        cwd=root,
        input=json.dumps(jobs),
        text=True,
        env={"PYTHONPATH": "src:.", "LANG": "C.UTF-8"},
    )
    return json.loads(raw)


def execute(mode, off, on, folder, old, new, manifest=None):
    from evals.think_with_me import admission

    gate = admission.policy()
    receipts = [
        provenance(
            gate,
            old,
            "buddy-think-release-integration",
            "fb2d818e68d96fa40475ef59c3804824f0a23e4b",
        ),
        provenance(
            gate,
            new,
            "buddy-think-world-page-result",
            "82323705d9f5e5f373dcd6f49a08906cb1bf2476",
        ),
    ]
    jobs, pins = inputs(folder, old, new)
    arms = [build(root, pin, jobs) for root, pin in zip((off, on), PINS, strict=True)]
    for item, a, b in zip(jobs, *arms, strict=True):
        compare(item, a, b)
    frozen = dict(
        adapter=gate.digest(Path(__file__)),
        gate=gate.digest(gate.ROOT / "gate.py"),
        products=PINS,
        archives=pins,
        receipts=receipts,
        items=[digest(i) for i in jobs],
        menus=[digest(a) for a in arms],
        python=sys.version.split()[0],
        locks=[gate.digest(r / "uv.lock") for r in (off, on)],
    )
    if mode == "reconstruct":
        return jobs, arms, frozen
    actual = dict(scope="offline_only", change="screen_offer")
    plan = dict(
        baseline="world-page-result-held",
        evidence_sha256=gate.digest(REFERENCE),
        question="Does the new opening add only orientation on the original prefix?",
        prior_work="Keep #8187 held. The old comparison lacked screen positives.",
        decision="Construction review only. No model or runtime authority.",
        success="Nine matched openings preserve state and all existing choices and add only describe_screen.",
        mode="comparison",
        freeze=frozen,
        inherit=["scope"],
        changes=dict(
            change=dict(
                to="screen_offer", why="Isolate the page registration menu addition."
            )
        ),
    )
    if mode == "plan":
        print(json.dumps(plan, indent=2))
        return
    require(mode == "check" and gate.load(manifest) == plan)
    counts = dict(
        openings=sum(map(len, arms)),
        pairs=len(jobs),
        synthetic_choices=sum(len(r["operations"]) for arm in arms for r in arm),
    )
    record = gate.load(gate.ROOT / "catalog.json")[FAMILY]
    gate.verify_measurements(gate.requirements(record, actual), counts)
    with gate.experiment(
        FAMILY,
        manifest,
        REFERENCE,
        actual,
        frozen,
        check=True,
        construct=lambda: counts,
    ):
        print(counts)


if __name__ == "__main__":
    if sys.argv[1] == "worker":
        print(json.dumps(list(worker(json.load(sys.stdin)))))
    else:
        execute(sys.argv[1], *map(Path, sys.argv[2:]))
