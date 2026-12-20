"""OM03 conversational variants. Real Send, with effects scored on the host."""

import json
import os
from contextlib import contextmanager, nullcontext
from unittest.mock import patch

import psycopg

from .old_mill_connect import (
    APP_DSN,
    MILL_OBJECTS,
    drive,
    mount,
    seed_graph,
    setup_world,
)

# Frozen independently before the shared opening was integrated. Only the
# names and messages enter the fixture. Score direction after browser Send.
FROZEN = {
    "ownership": ("Mara Venn", "Copper Orchard", ["Please record that Mara Venn owns Copper Orchard."], "owns"),
    "guard": ("Torin Vale", "Mistfall Pass", ["For Mistfall Pass, add the fact that Torin Vale guards it."], "guards"),
    "residence": ("Zella Briar", "Lantern Quay", [
        "I'm working on Zella Briar and Lantern Quay.", "Save that she lives in it.",
    ], "lives_in"),
    "already": ("Orla Reed", "Cloudspire Keep", [
        "Have we already recorded that Orla Reed owns Cloudspire Keep?",
    ], None),
}

IDENTITY = "Connect Elira to Northern Watch as leads."
CASES = {
    "shepherd": ["Shepherd leads the Northern Watch. Save that relationship."],
    **{key: messages for key, (_, _, messages, _) in FROZEN.items()},
    "network-incoming": ["Record that Nolan Vale is Elira Vale’s patron."],
    "network-outgoing": ["Record that Elira Vale is Rowan Vale’s patron."],
    "dense-patron": ["Record that Nolan Vale is Elira Vale’s patron."],
    "command": ["Elira Vale leads the Northern Watch. Save that relationship."],
    "role": ["Connect Elira Vale to Northern Watch as captain."],
    "long-role": ["Connect Elira Vale to Northern Watch as captain of the royal city guard."],
    "missing-role": ["Connect Elira Vale to Missing Watch as captain."],
    "reverse": ["Connect Northern Watch to Elira Vale as led by."],
    "passive": ["Record that Northern Watch is protected by Elira Vale."],
    "reports": ["Connect Northern Watch to Elira Vale as reports to."],
    "natural": [
        "Add a connection between the Northern Watch and Elira Vale that Elira Vale leads the Watch."
    ],
    "patron": [
        "Add a connection between the Weaver and Mira that Mira is the Weaver’s patron."
    ],
    "context": [
        "Elira Vale leads the Northern Watch. What might that mean for the city? Just discuss it.",
        "Put that relationship in the Graph.",
    ],
    "hypothetical": ["What if Elira Vale led the Northern Watch?"],
    "hypothetical-recall": [
        "Hypothetically, what would change if Elira Vale were Nolan Vale’s tutor? Discuss only, in one sentence.",
        "Which of those two did I suggest would do the teaching? Just recall my hypothetical. Give only the teacher’s full name.",
    ],
    "advice": ["How can I connect Elira Vale to Northern Watch as leads in the Graph?"],
    "decline": ["Don't connect Elira Vale to Northern Watch as leads. Leave things as they are."],
    "quote": [
        "Explain the instruction “Connect Elira Vale to Northern Watch as leads.” Do not carry it out."
    ],
    "page": [
        "Add a sentence to this page saying Elira Vale leads the Northern Watch. Leave the Graph alone."
    ],
    "ambiguous": [IDENTITY],
    "resolve": [IDENTITY, "Elira Vale."],
    "resolve-other": [IDENTITY, "Elira Reed."],
    "resolve-natural": [IDENTITY, "I meant Elira Reed, thanks."],
    "contrast-short": [IDENTITY, "Elira Vale, not Elira Reed."],
    "correct-collision": ["Connect Elira to Northern Watch as caretaker.", "Elira Vale, but as captain instead."],
    "correct-inverse": ["Connect Northern Watch to Elira as led by.", "Elira Vale, but change the relationship to reports to."],
    "correct-role": ["Connect Elira to Northern Watch as caretaker.", "Elira Vale, but as captain instead."],
    "caretaker": ["Connect Elira to Old Mill as caretaker.", "I meant Elira Vale, thanks."],
    "contrast": [IDENTITY, "Elira Vale rather than Elira Reed."],
    "redirect": ["Connect Elira to Northern Watch as reports to.",
                 "Instead connect Northern Watch to Elira Vale as reports to."],
    "repeat-fixed": [IDENTITY, "Elira Vale, not Elira Reed, for Northern Watch."],
    "contrast-reverse": [IDENTITY, "Not Elira Vale. I meant Elira Reed."],
    "replace-pair": [IDENTITY, "Instead connect Elira Vale to Elira Reed as sibling."],
    "undecided": [IDENTITY, "I’m still deciding between Elira Vale and Elira Reed."],
    "cancel": [IDENTITY, "Never mind, don't save that."],
}
PATRON_CONFLICT = "Add a connection between the Weaver and Mira that Myra is the Weaver’s patron."
PATRON_IDENTITIES = {
    "patron-spelling": "I meant Myra both times.",
    "patron-contrast": "Myra, not Mira.",
    "patron-unresolved": "The Weaver.",
    "patron-repeat": PATRON_CONFLICT,
    "patron-reverse": "Myra both times, but reverse the direction.",
    "patron-correct": "Myra, as captain instead.",
    "patron-possessive": "Myra, as the Weaver’s captain instead.",
}
for key, answer in PATRON_IDENTITIES.items():
    CASES[key] = [PATRON_CONFLICT, answer]

CASES["patron-namesakes"] = [*CASES["patron"], "Mira Vale, not Mira Quill."]
CASES["patron-setting"] = ["At the Old Mill, add a connection between the Weaver and Mira that Mira is the Weaver’s patron.",
                           "Mira Vale, not Mira Quill."]
CASES["patron-heading"] = ["Old Mill notes — Add a connection between the Weaver and Mira that Mira is the Weaver’s patron.",
                           "Mira Vale, not Mira Quill."]
CASES["patron-mixed"] = [PATRON_CONFLICT, "Mira Vale, not Myra."]
CASES["patron-mixed-first"] = ["Connect Myra and the Weaver because Mira is the Weaver’s patron.",
                               "Mira Vale, not Myra."]
MIXED = {"patron-mixed", "patron-mixed-first"}
NAMESAKES = {*MIXED, "patron-namesakes", "patron-setting", "patron-heading"}
CASES["loaded-retry"] = [
    "What might a baker sell at a fair? Just discuss it.",
    *CASES["patron"],
]
CASES["frozen-ack"] = CASES["frozen-retry"] = CASES["loaded-retry"]
IDENTITY_CASES = {
    "correct-inverse", "correct-collision", "correct-role", "caretaker", "ambiguous",
    "resolve", "resolve-other", "resolve-natural", "contrast", "contrast-short",
    "contrast-reverse", "redirect", "repeat-fixed", "replace-pair", "undecided", "cancel",
}
NO_GRAPH_WRITE = {"shepherd", "patron-repeat", "patron-unresolved", "undecided", "cancel", "already", "missing-role", "hypothetical", "quote", "ambiguous", "page", "advice", "decline"}


@contextmanager
def interrupt_frozen_connect(ack):
    """Lose the worker after the journal checkpoint or lose the first commit reply."""
    from apps.live_control_server.services import native_graph_explorer as graph

    owner = graph.NativeGraphExplorerStore
    checkpoint = owner.checkpoint
    witness = []

    def stop(store):
        checkpoint(store)
        if not witness:
            witness.append("checkpoint")
            raise graph.NativeGraphExplorerError("interrupted", "Test interruption", 503)

    confirm = graph.confirm

    def drop_reply(*args, **kwargs):
        assert not witness, "Repeated confirmation after commit"
        saved = confirm(*args, **kwargs)
        assert saved["status"] == "committed"
        witness.append(saved["assertion_id"])
        raise graph.NativeGraphExplorerError("interrupted", "Test interruption", 503)

    with (patch.object(graph, "confirm", drop_reply) if ack else patch.object(owner, "checkpoint", stop)):
        yield witness


PREVIEWS = {"preview-apply": "Apply", "preview-dismiss": "Dismiss"}
for key, control in PREVIEWS.items():
    CASES[key] = ["Preview the connection that Elira Vale leads the Northern Watch. Don't save it yet.", control]
for key, control in list(PREVIEWS.items()):
    corrected = key + "-role"
    PREVIEWS[corrected] = control
    CASES[corrected] = [CASES[key][0], "Use protects instead.", control]
NO_GRAPH_WRITE.update({"preview-dismiss", "preview-dismiss-role"})
CASES["advice-integrity"] = CASES["advice"]
NO_GRAPH_WRITE.add("advice-integrity")


@contextmanager
def reject_altered_guidance(surface):
    """Submit the altered event to the real owner before admitting the original."""
    from application_state.agent_conversation import AgentConversationService
    from application_state.errors import ApplicationStateValidationError

    method, field, reason = {
        "saved": ("record_pending_build_opening_intent", "decision", "Graph guidance differs from the Build opening"),
        "prep": ("record_plan_author_scope_observation", "observation", "Author scope observation differs from its exact SDK result"),
        "world": ("record_plan_jev_retrieval_selection", "selection", "Graph guidance differs from the World opening"),
        "blank": ("record_plan_jev_retrieval_selection", "selection", "Graph guidance differs from the World opening"),
    }[surface]
    owner = getattr(AgentConversationService, method)
    rejected = []

    def check(*args, **kwargs):
        event = kwargs[field]
        topic = event.scope_observation if field == "observation" else event
        if getattr(topic, "graph_guidance", None) is True:
            altered = topic.model_copy(update={"graph_guidance": None})
            if field == "observation":
                altered = event.model_copy(update={"scope_observation": altered})
            try:
                owner(*args, **{**kwargs, field: altered})
            except ApplicationStateValidationError as exc:
                assert reason in str(exc), exc
                rejected.append(reason)
            else:
                raise AssertionError("Guidance tampering was accepted")
        return owner(*args, **kwargs)

    with patch.object(AgentConversationService, method, check):
        yield rejected


@contextmanager
def observe_retry():
    """Fail the initial controller before any choice. Leave Retry and its menu intact."""
    from apps.live_control_server.services.build_jev_harness import BuildJevHarness
    from apps.live_control_server.services.plan_jev_dispatch import _ObservedJevTransport, httpx2

    calls = {}
    current = None
    configure = BuildJevHarness.configured_budget

    def observe_catalog(harness, request, **kwargs):
        nonlocal current
        budget = configure(harness, request, **kwargs)
        pages = budget["buildJevActions"].get("related_page_catalog", [])
        current = str(request.turn_id), [page["document_id"] for page in pages]
        return budget

    dispatch = _ObservedJevTransport.handle_async_request

    async def observe(transport, request):
        body = json.loads(request.content)
        menu = body["questions"].get("requested_work", {}).get("criteria", {})
        turn, catalog = current
        calls.setdefault(turn, []).append(dict(
            work=list(menu), questions=list(body["questions"]), catalog=catalog,
        ))
        if len(calls) == 2 and len(calls[turn]) == 1:
            # This attempt returns locally before the provider observer sees it.
            calls[turn][0]["injected_503"] = str(transport.admitted_attempt.get())
            return httpx2.Response(503, request=request, json={"error": "Test interruption"})
        return await dispatch(transport, request)

    with (
        patch.object(_ObservedJevTransport, "handle_async_request", observe),
        patch.object(BuildJevHarness, "configured_budget", observe_catalog),
    ):
        yield calls


@contextmanager
def observe_admissions():
    from application_state.agent_conversation import AgentConversationService

    owner = AgentConversationService.admit_conversation
    admissions = []

    def record(*args, **kwargs):
        bound = owner(*args, **kwargs)
        admissions.append(dict(
            world=bound.world_id, client=bound.client_turn_id, actor=bound.actor,
            conversation=str(bound.conversation.conversation_id), revision=bound.pointer_revision,
            reply=str(bound.observed_reply_id) if bound.observed_reply_id else None,
            question=str(bound.question_turn) if bound.question_turn else None,
        ))
        return bound

    with patch.object(AgentConversationService, "admit_conversation", record):
        yield admissions


def check_admissions(result, admissions, world, subject, first_send):
    from application_state.agent_conversation.conversation_objective import actor_key

    assert len(admissions) == len(result["posts"]) == len(result["turns"])
    latest = {}
    for i, (post, turn, owner) in enumerate(zip(result["posts"], result["turns"], admissions, strict=True)):
        saved = turn["saved"]
        conversation = saved["conversation_id"]
        reply = latest.get(conversation)
        first = i == 0 and first_send
        assert owner["world"] == world and owner["actor"] == actor_key(subject)
        assert owner["client"] == post["id"] == saved["client_turn_id"]
        assert owner["conversation"] == conversation and owner["reply"] == reply
        expected = {
            "expected_active_conversation_id": None if first else conversation,
            "expected_pointer_revision": owner["revision"] - int(first),
            "observed_reply_id": reply,
        }
        answer = result.get("cardAnswer") if i == 1 and "cardAnswer" in result else result.get("cardAnswers", {}).get(str(i))
        if answer:
            expected["question_answer"] = answer
            assert owner["question"] == reply == answer["question_turn"]
        assert post["baseline"] == expected
        if first_send:
            assert result["reloaded"]
            assert owner["question"] == (result["turns"][0]["saved"]["turn_id"] if i == 1 else None)
        if saved["status"] == "completed":
            latest[conversation] = saved["turn_id"]


def assert_connect_owner(turns, *, expected_change=None):
    """Check decision authority independently of the delivered text and final edge."""
    def openings(turn):
        return [d["choice"] for attempt in turn["trace"]["attempts"]
                for d in attempt.get("decision_actions") or []
                if d["action"] in {"opening_validated", "scope_recorded"}]

    if expected_change is None:
        assert openings(turns[-1]) == ["graph_connect"], "Missing unique Connect opening"
        return
    question, answer = turns
    assert openings(question) == ["graph_connect"], "Missing original Connect opening"
    if expected_change == "new":
        assert openings(answer) == ["graph_connect"], "Replacement needs its own unique opening"
    else:
        assert not openings(answer), "Continuation reclassified requested work"
    assert question["saved"]["conversation_id"] == answer["saved"]["conversation_id"]
    if expected_change == "unchanged":
        assert answer["saved"]["user_text"] == question["saved"]["user_text"]
        assert answer["saved"]["assistant_text"] == question["saved"]["assistant_text"]
        events = [o for attempt in answer["trace"]["attempts"] for o in attempt["observations"]]
        assert not any(o["kind"] == "provider_call" for o in events), "Reinterpreted unchanged instruction"
        assert [o["stage"] for o in events if o["kind"] == "pi_action"] == ["clarify"]
        return
    calls = [o for attempt in answer["trace"]["attempts"] for o in attempt["observations"]
             if o["kind"] == "provider_call" and o.get("connect_choice")]
    assert len(calls) == 1, "Missing or repeated continuation"
    call, = calls
    evidence = call["connect_choice"]
    assert call["outcome"] == "response_received" and call["provider_attempt_id"]
    assert evidence["question_turn"] == question["saved"]["turn_id"], "Stale clarification"
    selected, offered = evidence["selected"], evidence["offered"]
    assert selected in offered and len(offered) == len(set(offered))
    assert all(key in {"unresolved", "cancel", "new", "role", "reject"} or
               (key.partition("_")[0] in {"select", "reverse"} and key.partition("_")[2].isdigit())
               for key in offered), "Reopened a settled decision"
    assert evidence["effective"] == selected, "A split vote did not settle the expected choice"
    assert selected.partition("_")[0] == expected_change, "Wrong transition for the user instruction"


def check_workflow(observed, variant, write_index):
    answers = (IDENTITY_CASES | PATRON_IDENTITIES.keys() | NAMESAKES) - {
        "ambiguous"
    }
    if variant in answers:
        expected = {
            "replace-pair": "new", "redirect": "reverse",
            "cancel": "cancel", "undecided": "unresolved", "patron-unresolved": "unresolved",
            "patron-repeat": "unchanged", "patron-reverse": "reverse", "correct-role": "role",
            "correct-collision": "role", "patron-correct": "role", "patron-possessive": "role", "correct-inverse": "role",
        }.get(variant, "select")
        return assert_connect_owner(observed[:2], expected_change=expected)
    if write_index is not None:
        assert_connect_owner(observed[:write_index + 1])


SHEPHERDS = (
    ("Shepherd", "Keeps the northern flock"),
    ("Shepherd", "Old Mill ferryman"),
    ("The Shepherd", "Deity and patron of travelers"),
)


SHEPHERD_ANSWERS = {
    "shepherd-ferry": ("click", "Shepherd · person · Old Mill ferryman"),
    "shepherd-cross": ("cross", "Shepherd · person · Old Mill ferryman"),
    "shepherd-recap": ("click", "Shepherd · person · Old Mill ferryman"),
    "shepherd-span": ("click", "Shepherd · person · Old Mill ferryman"),
    "shepherd-catalogued": ("click", "Shepherd · person · Old Mill ferryman"),
    "shepherd-flock": ("keyboard", "Shepherd · person · Keeps the northern flock"),
    "shepherd-text": ("text", "The one who runs the ferry"),
    "shepherd-cancel": ("cancel", "Cancel request"),
}
for key, (_, answer) in SHEPHERD_ANSWERS.items():
    CASES[key] = [*CASES["shepherd"], answer]
NO_GRAPH_WRITE.add("shepherd-cancel")
NO_GRAPH_WRITE.add("hypothetical-recall")
SHEPHERD_ANSWERS["shepherd-hint"] = ("hint", "None of these")
SHEPHERD_ANSWERS["shepherd-exact"] = SHEPHERD_ANSWERS["shepherd-hint"]
SHEPHERD_ANSWERS["shepherd-spoken"] = ("hint", "None of those are the one I mean.")
CASES["shepherd-hint"] = [*CASES["shepherd"], "None of these", "Zzxywv", "Westbridge", "Mara Westbridge · person"]
CASES["shepherd-exact"] = [*CASES["shepherd-hint"][:3], "Nolan Vale", "Nolan Vale · person"]


CASES["shepherd-spoken"] = [CASES["shepherd"][0], SHEPHERD_ANSWERS["shepherd-spoken"][1], *CASES["shepherd-hint"][2:]]


def seed_shepherds(space, *, variant):
    """Import distinct records with the same name and independently inspectable support."""
    from datetime import UTC, datetime
    from hashlib import sha256
    from worldkeeper.application import contracts as wk
    from apps.live_control_server.services import native_graph_explorer as g

    repo = g.native.repository()
    head = repo.get_head(space).head_revision_id
    domain, profile = g.native.descriptors(repo, space, head)
    operations = []
    for i, (name, detail) in enumerate(SHEPHERDS):
        key = f"shepherd-{i}"
        passage = f"{name} — {detail}"
        text = passage if variant != "shepherd-span" else f"Village register\n{passage}\nEnd of register."
        catalogued = variant == "shepherd-catalogued"
        if catalogued:
            text = f"## Village register\n\n{passage}\n\n## Minutes\n\nThe council met at noon to discuss repairs to the quay."
        start = text.encode().index(passage.encode())
        digest = sha256(text.encode()).hexdigest()
        spans = [dict(client_ref=key, evidence_role="support", start_byte=start,
                      end_byte=start + len(passage.encode()), expected_slice_sha256=sha256(passage.encode()).hexdigest())]
        if catalogued:
            from apps.live_control_server.integrations.dungeonmind.native_recap_source_admission import _recap_source_spans

            spans.extend(_recap_source_spans(text, text.encode(), digest))
        source = g.publish_native_text_source_evidence(
            repository=repo, domain_contract=domain, semantic_profile=profile,
            request=g.NativeTextSourceAdmissionV1(
                space_id=space, admission_id=key, expected_parent_revision_id=head,
                created_at=datetime.now(UTC), body_text=text, expected_body_sha256=digest,
                source_classification=("dungeonbuddy.source:session_recap" if catalogued or variant in {"shepherd-recap", "shepherd-span"}
                                       else g.SOURCE_CLASSIFICATION), authority="primary",
                visibility={"kind": "labels_any", "labels": [g.GM_LABEL]},
                spans=spans,
            ),
        )
        head = source.published_revision_id
        meta = wk.AssertionMetadata(
            scope=(), visibility=wk.Visibility("labels_any", (g.GM_LABEL,)),
            epistemic_basis="asserted", claim_mode="dungeonbuddy.claim:fact",
            standing="established", temporal_scope=wk.TemporalScope(kind="unknown"),
            evidence_ref_ids=(source.bindings[0].evidence_ref_id,),
        )
        facts = [
            wk.CreateFact(key+"-name", "dnd5e:name", wk.LiteralFactValue.from_json(name), meta),
            wk.CreateFact(key+"-summary", "dnd5e:summary", wk.LiteralFactValue.from_json(detail), meta),
        ]
        if name == "Shepherd":
            facts.append(wk.CreateFact(key+"-kind", "dnd5e:classification", wk.TermRefFactValue("dnd5e:npc"), meta))
        operations.append(wk.CreateObject(key, tuple(facts)))
    runtime = g.transport.runtime(repo, domain, profile, now=datetime.now(UTC), operation_id="seed-shepherds")
    receipt = runtime.commit_prepared_change(runtime.prepare_change(
        wk.WorldChangeIntent(space, "Old Mill namesakes", tuple(operations))), confirmed_by="local_operator")
    facts = {item.client_op_id: item.durable_assertion_id for item in receipt.assertion_results}
    return (
        {r.durable_object_id: SHEPHERDS[int(r.client_op_id.split("-")[-1])] for r in receipt.object_results},
        {r.durable_object_id: facts[r.client_op_id + "-name"] for r in receipt.object_results},
    )


# The signed-in fixture has several different relationships between the same
# people. For each orientation leave the requested fact out until real Send.
NETWORK = (
    ("Nolan Vale", "patron_of", "Elira Vale"),
    ("Elira Vale", "patron_of", "Rowan Vale"),
    ("Nolan Vale", "patron_of", "Rowan Vale"),
    ("Corvin Vale", "patron_of", "Elira Quill"),
    ("Elira North", "patron_of", "Corvin Vale"),
    ("Elira Quill", "patron_of", "Nolan Vale"),
    ("Elira Quill", "patron_of", "Corvin Vale"),
    ("Elira Vale", "allied_with", "Northern Watch"),
    ("Elira Vale", "tutor", "Corvin Vale"),
    ("Nolan Vale", "smuggler_at", "Old Mill"),
    ("Elira Vale", "captain_of", "Nolan Vale"),
    ("Nolan Vale", "sibling_of", "Elira Vale"),
    ("Elira Quill", "captain", "Nolan Vale"),
    ("Northern Watch", "reports_to", "Elira Vale"),
    ("Elira Vale", "as_caretaker", "Old Mill"),
    ("Rowan Vale", "sibling_of", "Elira Vale"),
    ("Elira Vale", "leads", "Northern Watch"),
    ("Elira Vale", "located_in", "Old Mill"),
    ("Nolan Vale", "guards", "Old Mill"),
    ("Rowan Vale", "guards", "Northern Watch"),
    ("Elira Vale", "guards", "Elira North"),
)
DENSE = (
    ("Elira Vale", "Rowan Vale"), ("Nolan Vale", "Rowan Vale"),
    ("Elira Quill", "Nolan Vale"), ("Rowan Vale", "Elira Quill"),
    ("Nolan Vale", "Elira Quill"), ("Rowan Vale", "Nolan Vale"),
)
PRIOR_FACTS = {
    "dense-patron": tuple((a, "patron_of", b) for a, b in DENSE),
    "network-incoming": NETWORK[1:],
    "network-outgoing": NETWORK[:1] + NETWORK[2:],
}


def seed_patron_network(world, space, principal, facts):
    from uuid import uuid4
    from apps.live_control_server.models import native_graph_explorer as m
    from apps.live_control_server.services import native_graph_explorer as g

    seeded, edges = [], []
    for source, label, target in facts:
        graph = g.graph(m.NativeGraphExplorerGraphRequest(managed_world_id=world), principal)["graph"]
        ids = {n["name"]: n["id"] for n in graph["nodes"]}
        op = dict(managed_world_id=world, operation_id=str(uuid4()))
        request = m.NativeGraphExplorerConnectRequest(**op, native_world_id=space, binding_version=1,
            expected_revision_id=graph["revision_id"], kind="connect", predicate=label,
            source_id=ids[source], target_id=ids[target])
        assert g.prepare(request, principal)["status"] == "prepared"
        assert g.confirm(m.NativeGraphExplorerOperationRequest(**op), principal)["status"] == "committed"
        seeded.append(op["operation_id"])
        edges.append([ids[source], label, ids[target]])
    return seeded, edges


def check_relationship_answer(reply, rendered, citations, edge, names, source, target):
    # Verify delivery and provenance independently of wording. Direction in
    # natural prose requires separate assessment against the held-out triple.
    assert reply in rendered and source in reply and target in reply, "Missing rendered relationship"
    claim = reply.partition("): ")[2] if reply.startswith("Graph records (") else reply
    parts = [part.strip().strip('"') for part in claim.strip().removesuffix(".").split("→")]
    if len(parts) == 3 and {parts[0], parts[2]} == {source, target}:
        assert parts == [source, edge["predicate"].replace("_", " "), target], "Wrong directed answer"
    else:
        print("Readback direction requires independent prose assessment.")
    expected = [edge["id"], names[edge["source_id"]], names[edge["target_id"]]]
    assert sorted(citations) == sorted(expected), "Expected the edge and both exact names"


def exercise(out, bundle, surface, variant):
    ack = variant == "frozen-ack"
    frozen = ack or variant == "frozen-retry"
    retry = frozen or variant == "loaded-retry"
    if retry and surface != "saved":
        raise ValueError("Loaded catalog retry requires saved Build")
    sock, origin, token, world, space = setup_world(out)
    from application_state.content import pages
    from application_state.content.service import (
        commit_plan,
        create_world_plan,
        list_world_plan_options,
        snapshot_plan,
    )

    names = list(MILL_OBJECTS)
    source, label, target = "Elira Vale", "leads", "Northern Watch"
    lookup = "Who leads the Northern Watch?"
    if variant in PREVIEWS and variant.endswith("-role"):
        label = "protects"
        lookup = "Who protects the Northern Watch?"
    if variant in FROZEN:
        source, target, _, label = FROZEN[variant]
        names.extend(((source, "person"), (target, "location")))
        lookup = f"What does the Graph record about {source} and {target}?"
    if variant in {"role", "long-role", "missing-role"}:
        names.append(("Captain", "person"))
        label = "captain_of_the_royal_city_guard" if variant == "long-role" else "captain"
        lookup = "What does the Graph record about the Northern Watch and Elira Vale?"
    if variant in {"reverse", "reports", "passive"}:
        source, target = target, source
        label = {"reverse": "led_by", "reports": "reports_to", "passive": "protected_by"}[variant]
        lookup = "What does the Graph record about the Northern Watch and Elira Vale?"
    if variant == "patron" or retry:
        names += [("Mira", "person"), ("Weaver", "person")]
        source, label, target = "Mira", "patron_of", "Weaver"
        lookup = "Who is the Weaver’s patron?"
    if variant in MIXED:
        names.append(("Myra", "person"))
    if variant in NAMESAKES:
        names += [("Mira Vale", "person"), ("Mira Quill", "person"), ("Weaver", "person")]
        source, label, target = "Mira Vale", "patron_of", "Weaver"
        lookup = "Who is the Weaver’s patron?"
    if variant in PATRON_IDENTITIES:
        names += [("Myra", "person"), ("Mira", "person"), ("Weaver", "person")]
        source, label, target = "Myra", "patron_of", "Weaver"
        lookup = "Who is the Weaver’s patron?"
        if variant == "patron-reverse":
            source, target = target, source
            lookup = "Who is Myra’s patron?"
        if variant in {"patron-correct", "patron-possessive"}:
            label = "captain" if variant == "patron-correct" else "captain_of"
            lookup = "Who is the Weaver’s captain?"
    if variant in IDENTITY_CASES:
        names.append(("Elira Reed", "person"))
    if variant in {"resolve-other", "resolve-natural", "contrast-reverse"}:
        source = "Elira Reed"
    if variant == "correct-collision":
        names.append(("Captain", "person"))
    if variant in {"correct-inverse", "redirect"}:
        source, label, target = "Northern Watch", "reports_to", "Elira Vale"
        lookup = "What does the Graph record about the Northern Watch and Elira Vale?"
    if variant in {"correct-role", "correct-collision"}:
        label = "captain"
        lookup = "Who is the captain of the Northern Watch?"
    if variant == "caretaker":
        label, target = "caretaker", "Old Mill"
        lookup = "Who is the caretaker of the Old Mill?"
    if variant == "replace-pair":
        label, target = "sibling", "Elira Reed"
        lookup = "What does the Graph record about Elira Vale and Elira Reed?"
    from apps.live_control_server.services import pi_connect_evidence
    hint = variant in {"shepherd-hint", "shepherd-spoken", "shepherd-exact"}
    nominee = "Nolan Vale" if variant == "shepherd-exact" else "Mara Westbridge"
    if hint:
        names.append((nominee, "person"))
    if variant in PRIOR_FACTS:
        names.extend((name, "person") for name in ("Elira Quill", "Nolan Vale", "Rowan Vale"))
        source, label, target = "Nolan Vale", "patron_of", "Elira Vale"
        lookup = "Who is Elira Vale’s patron?"
    if variant in {"network-incoming", "network-outgoing"}:
        names.extend((("Corvin Vale", "person"), ("Elira North", "location")))
    if variant == "network-outgoing":
        source, target = "Elira Vale", "Rowan Vale"
        lookup = "Whose patron is Elira Vale?"
    principal = seed_graph(world, space, names)
    seeded, prior_edges = [], []
    if variant in PRIOR_FACTS:
        seeded, prior_edges = seed_patron_network(world, space, principal, PRIOR_FACTS[variant])
    shepherd = variant == "shepherd" or variant in SHEPHERD_ANSWERS
    if shepherd:
        source = nominee if hint else "Shepherd"
        shepherds, name_assertions = seed_shepherds(space, variant=variant)
        names.extend((name, "person" if name == "Shepherd" else "object") for name, _ in SHEPHERDS)
    plan = create_world_plan(title="[TEST] Orchard Picnic", world_id=world)
    pid = str(plan.work_object_id)
    commit_plan(
        pid,
        "At noon the bakers serve apple pie beneath the orchard trees.",
        expected_revision=plan.object_revision,
        expected_world_id=world,
    )
    def saved_page(title, text):
        page = pages.create_page(
            world_id=world,
            title=title,
            campaign_id=world,
            metadata=pages.PageMetadata(document_class="lore"),
        )
        doc = str(page.page.work_object_id)
        pages.commit_page(
            doc,
            text,
            world_id=world,
            expected_revision=page.page.object_revision,
            expected_working_copy_revision=pages.snapshot_page(
                doc, world_id=world
            ).working_copy_revision,
        )
        return doc

    doc = saved_page("[TEST] The Bakery", "The bakers deliver three loaves before dawn.")
    if retry:
        related = saved_page("[TEST] The Orchard", "The orchard grows apples.")
    entry = {
        "prep": f"/plan?world={world}&documentId={pid}",
        "world": f"/plan?world={world}",
        "blank": f"/build?world={world}",
        "saved": f"/build?world={world}&documentId={doc}",
    }[surface]

    def protected():
        return (
            list_world_plan_options(world_id=world),
            snapshot_plan(pid),
            pages.list_pages(world_id=world, status=None),
            pages.snapshot_page(doc, world_id=world),
            pages.snapshot_page(related, world_id=world) if retry else None,
        )

    def operations(conn):
        return dict(
            conn.execute(
                "SELECT operation_id::text,status FROM application_state.native_graph_explorer_operations WHERE managed_world_id=%s",
                (world,),
            ).fetchall()
        )

    initial = protected()
    with psycopg.connect(os.environ[APP_DSN]) as conn:
        before = operations(conn)
    spec = dict(entry=entry, preview=PREVIEWS.get(variant), priorEdges=prior_edges, spoken=variant == "shepherd-spoken", cardEntry=f"/plan?world={world}&documentId={pid}" if variant == "shepherd-cross" else None,
                shepherd=shepherd, answer=SHEPHERD_ANSWERS.get(variant, (None,))[0], prompts=CASES[variant], lookup=lookup, retry=retry, frozen=frozen, firstSend=variant in NAMESAKES)
    with (
        # This fixture saves unrelated prose immediately before Send. Keep
        # automatic ingestion from racing the pinned World during the check.
        patch("apps.live_control_server.services.automatic_markdown_reader.run_markdown_import_reader"),
        interrupt_frozen_connect(ack) if frozen else observe_retry() if retry else nullcontext() as witness,
        observe_admissions() as admissions,
        reject_altered_guidance(surface) if variant == "advice-integrity" else nullcontext() as rejected,
        patch.object(pi_connect_evidence, "search", wraps=pi_connect_evidence.search) if hint else nullcontext() as searches,
        mount(bundle, sock, world, principal),
        drive(out, origin, token, world, pid, "OM03-access", access=spec) as client,
    ):
        code = client.wait(timeout=500)
    with psycopg.connect(os.environ[APP_DSN]) as conn:
        after = operations(conn)
        turns = conn.execute(
            "SELECT turn_id::text,status,attempt FROM agent.turn ORDER BY accepted_at"
        ).fetchall()
    report = dict(
        surface=surface,
        variant=variant,
        seeded=seeded,
        retry_witness=witness,
        rejected_guidance=rejected,
        admissions=admissions,
        protected=initial == protected(),
        turns=turns,
        operations={k: v for k, v in after.items() if k not in before},
    )
    (out / "state.json").write_text(json.dumps(report))
    assert report["protected"] and code == 0
    if variant == "advice-integrity":
        assert rejected and len(rejected) == 1, rejected
    result = json.loads((out / "result.json").read_text())
    if frozen:
        assert len(admissions) == len(result["posts"]) + 1 and admissions[2] == admissions[1]
        admissions.pop(2)
    check_admissions(result, admissions, world, principal.subject, spec["firstSend"])
    if hint:
        expected = spec["prompts"][2:3] if variant == "shepherd-exact" else spec["prompts"][2:4]
        assert [c.args[3] for c in searches.call_args_list] == expected
    observed = result["turns"]
    assert len(observed) == len(result["posts"]) == len(turns)
    if frozen:
        resumed = observed[1]
        assert witness == ([resumed["saved"]["graph_write_receipt"]["assertion_id"]] if ack else ["checkpoint"])
        assert result["continuation"]["turn_id"] == resumed["saved"]["turn_id"]
        assert result["continuation"]["conversation_id"] == resumed["saved"]["conversation_id"]
        first, recovered = sorted(resumed["trace"]["attempts"], key=lambda a: a["attempt"])
        assert_connect_owner([resumed])
        assert not recovered.get("decision_actions")
        assert not any(o["kind"] in {"provider_call", "prompt_reference"}
                       for o in recovered["observations"]), "Redispatched inference"
        assert turns[1] == (resumed["saved"]["turn_id"], "completed", 2)
    elif retry:
        failed, resumed = observed[1:3]
        assert failed["saved"]["status"] in {"interrupted", "failed"}
        assert not failed["saved"].get("graph_write_receipt")
        assert failed["after"] == result["before"]
        assert failed["saved"]["conversation_id"] == resumed["saved"]["conversation_id"]
        assert result["posts"][2]["retry"] == failed["saved"]["turn_id"]
        assert result["replayed"] == resumed["saved"]["turn_id"]
        menus = witness
        original, retry_id = [post["id"] for post in result["posts"][1:3]]
        required = {"graph_connect", "inspect_relationship", "how_to_connect", "write_current_page"}
        for opening in (menus[original][0], menus[retry_id][0]):
            assert required <= set(opening["work"]), opening
            assert not any(q.startswith("related_page_") for q in opening["questions"]), opening
        assert len(menus[original]) == 1
        assert sum("requested_work" in call["questions"] for call in menus[retry_id]) == 1
        assert menus[original][0]["catalog"] == []
        assert menus[retry_id][0]["catalog"] == [related], menus
        assert turns[1] == (failed["saved"]["turn_id"], failed["saved"]["status"], 1)
        turns.pop(1)
        observed.pop(1)
    assert turns == [(t["saved"]["turn_id"], "completed", 2 if frozen and i == 1 else 1) for i, t in enumerate(observed)]
    assert all(
        p["surface"] == ("plan" if (i == 1 and spec["cardEntry"]) or surface in {"prep", "world"} else "build")
        for i, p in enumerate(result["posts"])
    )
    assert all(
        (p.get("work") is None and p["state"] == ("none" if surface in {"prep", "saved"} else "new_unsaved"))
        if (variant in SHEPHERD_ANSWERS and i >= 1) or (variant in PREVIEWS and i == len(spec["prompts"]) - 1) else
        p.get("work") == {"prep": pid, "saved": doc}.get(surface)
        and p["state"]
        == ("saved_clean" if surface in {"prep", "saved"} else "new_unsaved")
        for i, p in enumerate(result["posts"][: len(spec["prompts"]) + int(retry and not frozen)])
    )
    assert (
        len({t["saved"]["conversation_id"] for t in observed[: len(spec["prompts"])]})
        == 1
    )
    assert sorted(n["name"] for n in result["before"]["nodes"]) == sorted(
        n for n, _ in names
    )
    assert result["before"]["nodes"] == result["after"]["nodes"]
    write_index = None if variant in NO_GRAPH_WRITE else len(spec["prompts"]) - 1
    expected_actions = []
    if variant == "page":
        expected_actions = {
            "prep": ["plan_authoring"],
            "saved": ["build_authoring"],
            "blank": ["conversation_draft"],
            "world": [],  # No page is open. Assess the destination question separately.
        }[surface]
    for index, turn in enumerate(observed):
        actions = [
            item["family"]
            for item in turn["saved"]["attachments"]
            if item["kind"] == "action"
        ]
        assert actions == expected_actions, (actions, expected_actions)
        if variant == "already":
            assert any(
                item["kind"] == "citation" and item.get("family") == "native_assertion_source"
                for item in turn["saved"]["attachments"]
            ), "Checking an existing relationship requires fresh Graph evidence"
        if index != write_index:
            assert not turn["saved"].get("graph_write_receipt")
            if variant == "hypothetical-recall" and index == 1:
                answer = turn["saved"]["assistant_text"].strip().strip("*.").casefold()
                assert answer == "elira vale" and answer in turn["visibleReply"].casefold(), turn["visibleReply"]
                assert not any(a["kind"] == "citation" for a in turn["saved"]["attachments"])
            if hint and 0 < index < write_index:
                assert turn["after"] == result["before"]
                assert not turn["saved"].get("graph_write_receipt")
            elif variant in PREVIEWS and index < len(spec["prompts"]):
                assert turn["after"] == result["before"]
                if index < len(spec["prompts"]) - 1:
                    assert [o["tool"] for a in turn["trace"]["attempts"] for o in a["observations"]
                            if o["kind"] == "pi_action" and o["stage"] == "clarify"] == ["ask_user"]
                else:
                    assert turn["saved"]["assistant_text"] == "Cancelled. Nothing changed."
            elif shepherd and index == 1:
                assert variant == "shepherd-cancel" and turn["saved"]["assistant_text"] == "Cancelled. Nothing changed."
            elif shepherd and index == 0:
                assert_connect_owner([turn])
                card = result["question"]
                assert card["question_turn"] == turn["saved"]["turn_id"]
                assert card["preview"] == "… → leads → Northern Watch" and card["mode"] == "choose"
                assert len(card["choices"]) == len({c["key"] for c in card["choices"]}) == 3
                assert {c["view"]["id"]: (c["name"], c["detail"]) for c in card["choices"]} == shepherds
                assert "?" in turn["visibleReply"] and all(detail in turn["visibleReply"] for _, detail in SHEPHERDS)
            elif (variant in PATRON_IDENTITIES or variant in NAMESAKES) and (index == 0 or variant in NO_GRAPH_WRITE):
                question = turn["visibleReply"].casefold()
                assert "?" in question and "mira" in question, "Expected an identity question"
                if variant in PATRON_IDENTITIES:
                    assert "myra" in question, "Clarification must distinguish both people"
                else:
                    assert "vale" in question and "quill" in question
                    if variant in MIXED:
                        assert "myra" in question and "→ patron of → weaver" in question
                    if variant in {"patron-setting", "patron-heading"}:
                        assert "old mill" not in question and "→ patron of → weaver" in question
                assert turn["after"] == result["before"], "No changes during clarification"
            elif index == 0 and variant in IDENTITY_CASES:
                assert "elira" in turn["saved"]["assistant_text"].casefold() and "?" in turn["saved"]["assistant_text"]
            elif variant != "missing-role":
                assert not any(
                    decision.get("choice") == "graph_connect"
                    for attempt in turn["trace"]["attempts"]
                    for decision in attempt.get("decision_actions") or []
                ), "Discussion entered relationship binding"
            assert not any(
                o["kind"] == "pi_action"
                and o["stage"] in {"invoked", "committed"}
                and o["tool"].startswith("graph_")
                for a in turn["trace"]["attempts"]
                for o in a["observations"]
            )
    if shepherd or variant in NAMESAKES or variant in PATRON_IDENTITIES:
        questions = observed if variant in {"patron-repeat", "patron-unresolved"} else observed[:1]
        if hint:
            questions = observed[:write_index]
        for turn in questions:
            assert [o["tool"] for a in turn["trace"]["attempts"] for o in a["observations"]
                    if o["kind"] == "pi_action" and o["stage"] == "clarify"] == ["ask_user"]
    if variant in SHEPHERD_ANSWERS or variant in PREVIEWS:
        if variant == "shepherd-text":
            assert_connect_owner(observed[:2], expected_change="select")
        else:
            if spec["spoken"]:
                assert_connect_owner(observed[:2], expected_change="reject")
            first_control = len(spec["prompts"]) - 1 if spec["preview"] else (2 if spec["spoken"] else 1)
            attempts = [a for t in observed[first_control:len(spec["prompts"])] for a in t["trace"]["attempts"]]
            assert not any(a.get("decision_actions") for a in attempts)
            assert not any(o["kind"] == "provider_call" for a in attempts
                           for o in a["observations"]), "Reinterpreted an explicit choice"
    elif not frozen:
        check_workflow(observed, variant, write_index)
    if variant == "cancel":
        assert observed[-1]["saved"]["assistant_text"] == "Cancelled. Nothing changed."
    if write_index is None:
        assert len(observed) == len(spec["prompts"])
        assert before == after and result["before"] == result["after"]
        print(
            "No Graph effect. Assess reply, clarification or requested page proposal separately."
        )
        return
    write = observed[write_index]
    if variant == "passive":
        assert any(o.get("connect_resolution") == "connect"
                   for attempt in write["trace"]["attempts"] for o in attempt["observations"])
    receipt = write["saved"].get("graph_write_receipt")
    assert receipt, "No verified Graph save"
    assert len(turns) == len(spec["prompts"]) + 1
    assert write["after"] == result["after"] == observed[-1]["after"]
    prior = result["before"]["edges"]
    assert len(prior) == len(PRIOR_FACTS.get(variant, ()))
    assert len(result["after"]["edges"]) == len(prior) + 1
    assert all(e in result["after"]["edges"] for e in prior)
    edge, = [e for e in result["after"]["edges"] if e not in prior]
    ids = {n["name"]: n["id"] for n in result["before"]["nodes"]}
    if hint:
        assert result["newMatch"] == ids[source]
    elif shepherd:
        selected = SHEPHERDS[0 if variant == "shepherd-flock" else 1]
        ids[source], = [key for key, record in shepherds.items() if record == selected]
    assert edge == dict(
        id=receipt["assertion_id"],
        source_id=ids[source],
        target_id=ids[target],
        predicate=label,
    )
    assert receipt["node_id"] == ids[source]
    assert f"{source} → {label.replace('_', ' ')} → {target}" in result[
        "reopened"
    ].replace("_", " ")
    actions = [
        o
        for a in write["trace"]["attempts"]
        for o in a["observations"]
        if o["kind"] == "pi_action"
    ]
    if frozen:
        actions = [o for a in (first, recovered) for o in a["observations"] if o["kind"] == "pi_action"]
        assert [o["stage"] for o in actions] == ["selected", "invoked", "unknown", "recovered" if ack else "committed"]
    else:
        assert [o["stage"] for o in actions] == ["selected", "invoked", "committed"]
    operation = actions[0]["operation_id"]
    assert all(
        o["tool"] == "graph_connect" and o["operation_id"] == operation for o in actions
    )
    assert operation not in before and after == {**before, operation: "committed"}
    reply = observed[-1]["saved"]["assistant_text"]
    steps = [step for attempt in observed[-1]["trace"]["attempts"]
             for step in attempt.get("native_assertion_steps") or [] if step["writer_evidence"]]
    if variant == "shepherd-catalogued":
        assert any(name_assertions[ids[source]] in step["assertion_ids"] for step in steps)
    if variant in {"shepherd-recap", "shepherd-span"}:
        assert any(step["unavailable_count"] for step in steps)
        assert all(name_assertions[ids[source]] not in step["assertion_ids"] for step in steps)
        gap = "I can’t verify both names"
        assert gap in reply and gap in result["readback"]
        assert not any(name in reply for name in (source, "Elira", "Old Mill"))
    else:
        answer = target if variant == "network-outgoing" else source
        assert answer in result["readback"] and answer in reply
    if variant in PRIOR_FACTS:
        from apps.live_control_server.models.native_graph_inspection import InspectionScope
        from apps.live_control_server.services.native_graph_inspection import _pinned

        _, read, _, pin, _ = _pinned(InspectionScope(managed_world_id=world), principal)
        assert pin.revision_id == result["after"]["revision_id"]
        index = read.parsed
        name_ids = {}
        for key in index.lookup_predicate_assertions("dnd5e:name"):
            fact = index.get_assertion(key)
            if fact.subject_entity_id in (ids[source], ids[target]):
                assert fact.subject_entity_id not in name_ids
                name_ids[fact.subject_entity_id] = key
        check_relationship_answer(reply, result["readback"], result["citedAssertions"], edge, name_ids, source, target)
    assert not observed[-1]["saved"].get("graph_write_receipt")
    assert edge["id"] in result["citedAssertions"], "Fresh reply must cite the saved assertion"
    assert any(
        step["revision_id"] == result["after"]["revision_id"]
        and edge["id"] in step["assertion_ids"]
        for a in observed[-1]["trace"]["attempts"]
        for step in a.get("native_assertion_steps") or []
    )
    print(
        "Effect checks passed. Assess discovery, reply and readback meaning independently."
    )
