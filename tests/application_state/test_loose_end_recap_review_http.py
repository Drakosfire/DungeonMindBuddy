"""Reconcile committed recap revisions through the real queue and GM endpoints."""

from uuid import uuid4

import psycopg
import pytest

from application_state.content import pages
from application_state.errors import ApplicationStateConflictError
from application_state.ingest.document_work import reconcile_document_work
from application_state.loose_ends.history_scan_types import Occurrence, RecapObservations
from application_state.loose_ends.recap_review import pending
from application_state.loose_ends.recap_review_types import PartialOutcomeReview, RecapAnalysis
from apps.live_control_server.services.loose_end_recap_reader import _check_proposed_outcomes, _ground, _proofs, process_one
from tests.application_state.test_loose_end_history_scope_http import _save
from tests.application_state.test_loose_ends_http import OTHER_WORLD, OWNER, WORLD, _change, _client, _seed

BASE = WORLD + "/recaps"
INBOX = BASE + "/reviews"
SETTING = BASE + "/setting"
WORLD_ID = "lantern-reach"
CONFECTION = "The baker delivered four bags of sweets, with four bags still owed."
CONFLICT = "The watch captain says eight bags were delivered."
SKIPPED = "The trip to collect the spellbook was skipped."
PLANNED = "The group plans to find the baker a home."
CORRECTED = "The baker showed four samples, and no bags were delivered."
PREPARATION = "The baker sealed the remaining bags, ready to take them out later."


def _inbox(client):
    response = client.get(INBOX, headers=OWNER)
    assert response.status_code == 200, response.text
    return response.json()


def _enable(client):
    response = client.post(SETTING, headers=OWNER, json={"enabled": True})
    assert response.status_code == 200, response.text
    assert response.json()["enabled"]


def _proposal(kind, title, *, observations, thread=None, earlier=()):
    return {"kind": kind, "title": title, "explanation": f"Evidence supports {title}.",
            "thread": thread, "observations": observations, "earlier": list(earlier)}


def test_saved_recap_suggestions_review_partial_conflict_correction_and_replay(application_state_dsn, monkeypatch):
    _seed(application_state_dsn)
    client = _client(monkeypatch)
    player = {**OWNER, "X-Test-Subject": "player"}
    assert client.get(INBOX, headers=player).status_code == 403
    assert client.post(SETTING, headers=player, json={"enabled": True}).status_code == 403
    assert client.get(INBOX).status_code == 401
    assert not _inbox(client)["enabled"]
    _save(WORLD_ID, "lantern", 5, "Saved before enabling", "PRIVATE PRE-OPT-IN MATERIAL")
    _enable(client)
    _save("river-reach", "lantern", 5, "Another world", "OTHER WORLD MATERIAL")
    _save(WORLD_ID, "lantern", 5, "Festival prep", "PLAN MATERIAL", document_class="lore")
    assert pending() == []

    sweets = str(uuid4())
    book = str(uuid4())
    _change(client, {"action": "create", "thread_id": sweets, "title": "Eight bags of sweets"})
    _change(client, {"action": "set_aside", "thread_id": sweets, "version": 1, "reason": "After the festival"})
    _change(client, {"action": "create", "thread_id": book, "title": "Collect the spellbook"})
    _change(client, {"action": "close", "thread_id": book, "version": 1, "reason": "GM closed it."})

    _change(client, {"action": "create", "thread_id": str(uuid4()), "title": "Sensitive orchid cipher",
                     "description": "UNRELATED PRIVATE CARD"})
    calls = []
    kinds = {
        "The baker promised eight bags of sweets.": "commitment",
        CONFECTION: "progress", SKIPPED: "skipped", PLANNED: "planned", CONFLICT: "contradiction",
        CORRECTED: "progress", PREPARATION: "progress",
        "The courier asked the crew to return a blue crate.": "commitment",
    }

    def infer(schema, instructions, packet, *, authorize):
        authorize()
        calls.append((schema, packet))
        assert all(secret not in str(packet) for secret in ("PRE-OPT-IN", "OTHER WORLD", "PLAN MATERIAL", "DRAFT MATERIAL", "UNRELATED PRIVATE CARD"))
        if schema is RecapObservations:
            assert all(row["text"].strip() in kinds for row in packet["lines"])
            return RecapObservations.model_validate({"observations": [
                {"kind": kinds[row["text"].strip()], "statement": row["text"].strip(), "lines": [row["id"]]}
                for row in packet["lines"]
            ]}), {"provider": "synthetic"}
        if schema is PartialOutcomeReview:
            outcomes = {
                CONFECTION: ("partial", "The baker reports delivering four bags. The remaining amount is disputed."),
                PREPARATION: ("unverified", "The sealed bags remain undelivered."),
                CORRECTED: ("no_delivery", "All eight bags are still owed. The display was samples only."),
            }
            decisions = []
            for candidate in packet["proposals"]:
                evidence, = candidate["observations"]
                passage, = evidence["passages"]
                outcome, explanation = outcomes[passage]
                qualifications = candidate["qualifications"]
                expected = [CONFLICT] if passage == CONFECTION else []
                assert [line for item in qualifications for line in item["passages"]] == expected
                decisions.append({
                    "proposal": candidate["id"], "outcome": outcome, "title": "Eight bags of sweets",
                    "explanation": explanation, "observations": [evidence["id"]],
                    "qualifications": [item["id"] for item in qualifications],
                })
            return PartialOutcomeReview(decisions=decisions), {"provider": "synthetic"}
        titles = {row["title"]: row["id"] for row in packet["ledger"]}
        statements = {row["statement"]: row["id"] for row in packet["observations"]}
        earlier = [row["id"] for row in packet["earlier"] if "promised eight" in row["statement"]]
        partial_outcomes = []
        if packet["session"] == 6:
            proposals = []
        elif CONFECTION in statements:
            assert {line["text"] for line in packet["passages"]} >= {CONFECTION, PREPARATION, CONFLICT}
            partial_outcomes = [
                _proposal("partial", "Eight bags of sweets", observations=[statements[passage]],
                          thread=titles["Eight bags of sweets"], earlier=earlier)
                for passage in (CONFECTION, PREPARATION)
            ]
            proposals = [
                _proposal("conflict", "Accounts disagree on the bags",
                          observations=[statements[CONFECTION], statements[CONFLICT]]),
                _proposal("resolved", "Collect the spellbook", observations=[statements[SKIPPED]],
                          thread=titles["Collect the spellbook"]),
                _proposal("new", "Find the baker a home", observations=[statements[PLANNED]]),
                _proposal("new", "Return a blue crate",
                          observations=[statements["The courier asked the crew to return a blue crate."]]),
                _proposal("new", "Unverified", observations=[999]),
            ]
        else:
            assert CORRECTED in statements
            assert packet["previous_revision_outcomes"] == (
                [{"id": 1, "title": "Eight bags of sweets", "kind": "partial"}] if earlier else []
            )
            proposals = []
            partial_outcomes = [_proposal("partial", "Eight bags of sweets", observations=[statements[CORRECTED]],
                                          thread=titles["Eight bags of sweets"], earlier=earlier)]
        return RecapAnalysis.model_validate({
            "proposals": proposals, "partial_outcomes": partial_outcomes,
        }), {"provider": "synthetic"}


    recipe = lambda: "a" * 64
    promise, _ = _save(WORLD_ID, "lantern", 6, "Counting sweets", "The baker promised eight bags of sweets.")
    ((earlier_work, _),) = pending()
    process_one(earlier_work, WORLD_ID, infer=infer, recipe=recipe)
    assert _inbox(client)["recaps"][0]["state"] == "ready"

    page, _ = _save(WORLD_ID, "lantern", 7, "Festival aftermath", "\n".join((
        CONFECTION, SKIPPED, PLANNED, CONFLICT, PREPARATION, "The courier asked the crew to return a blue crate.",
    )))
    target = str(page.page.work_object_id)
    saved = pages.snapshot_page(target, world_id=WORLD_ID)
    pages.save_draft(target, "DRAFT MATERIAL", world_id=WORLD_ID, expected_revision=saved.page.object_revision,
                    expected_working_copy_revision=saved.working_copy_revision)
    draft = pages.snapshot_page(target, world_id=WORLD_ID)
    ((work, _),) = pending()
    assert _inbox(client)["recaps"][0]["state"] == "pending"
    process_one(work, WORLD_ID, infer=infer, recipe=recipe)
    current = _inbox(client)["recaps"][0]
    assert current["state"] == "ready", current
    assert [item["kind"] for item in current["suggestions"]] == ["partial", "conflict", "new"]
    partial, conflict, new = current["suggestions"]
    assert partial["thread_id"] == sweets
    assert [line["excerpt"] for line in partial["evidence"]] == [
        CONFECTION, CONFLICT, "The baker promised eight bags of sweets.",
    ]
    assert partial["explanation"] == "The baker reports delivering four bags. The remaining amount is disputed."
    assert [line["excerpt"] for line in conflict["evidence"]] == [CONFECTION, CONFLICT]
    assert {item["status"] for item in client.get(WORLD, headers=OWNER).json()} == {"parked", "closed", "open"}

    route = f"{INBOX}/{work}/versions/1/suggestions"
    link = {"action": "link", "thread_id": sweets, "version": 2, "reason": "The second delivery is still owed."}
    assert client.post(f"{route}/{partial['slot']}", json=link, headers=player).status_code == 403
    assert client.post(f"{route}/{partial['slot']}", json={**link, "version": 1}, headers=OWNER).status_code == 409
    assert client.post(f"{route}/{partial['slot']}", json=link, headers=OWNER).status_code == 200
    assert client.post(f"{route}/{partial['slot']}", json=link, headers=OWNER).status_code == 409
    dismiss = {"action": "dismiss", "reason": "The captain recorded samples as full bags."}
    assert client.post(f"{route}/{conflict['slot']}", json=dismiss, headers=OWNER).status_code == 200
    track = {"action": "track", "title": "Return the borrowed blue crate", "description": "Deliver to the courier."}
    assert client.post(f"{route}/{new['slot']}", json=track, headers=OWNER).status_code == 200
    linked = client.get(f"{WORLD}/{sweets}", headers=OWNER).json()
    assert linked["thread"]["status"] == "parked"
    assert linked["history"][-1]["action"] == "recap_review"
    assert "second delivery" in linked["history"][-1]["reason"]
    assert client.get(f"{WORLD}/{book}", headers=OWNER).json()["thread"]["status"] == "closed"
    assert any(row["title"] == track["title"] for row in client.get(WORLD, headers=OWNER).json())

    initial_call_count = len(calls)
    reconcile_document_work()
    process_one(work, WORLD_ID, infer=infer, recipe=recipe)
    assert len(calls) == initial_call_count
    assert pending() == []
    client.close()
    client = _client(monkeypatch)
    assert _inbox(client)["recaps"][0]["suggestions"][0]["review"]["reason"] == link["reason"]
    assert client.get(OTHER_WORLD + "/recaps/reviews", headers=OWNER).json()["recaps"] == []

    pages.commit_page(target, CORRECTED, world_id=WORLD_ID, expected_revision=draft.page.object_revision,
                      expected_working_copy_revision=draft.working_copy_revision)
    columns = _inbox(client)["recaps"][0]
    assert columns["state"] == "pending"
    assert columns["revised"]
    assert {item["review"]["action"] for item in columns["previous_reviews"]} == {"link", "dismiss", "track"}
    assert client.post(f"{route}/{new['slot']}", json=track, headers=OWNER).status_code == 409
    ((revised, _),) = pending()
    assert revised != work
    process_one(revised, WORLD_ID, infer=infer, recipe=recipe)
    corrected = _inbox(client)["recaps"][0]
    suggestion, = corrected["suggestions"]
    assert suggestion["kind"] == "changed"
    assert suggestion["explanation"] == "All eight bags are still owed. The display was samples only."
    assert suggestion["evidence"][0]["excerpt"] == CORRECTED
    assert suggestion["review"] is None
    assert not any(CONFECTION in item["excerpt"] for item in suggestion["evidence"])
    assert client.get(f"{WORLD}/{sweets}", headers=OWNER).json()["thread"]["status"] == "parked"
    assert len(calls) == initial_call_count + 3  # The changed save was read, compared and checked.

    pages.update_page(str(promise.page.work_object_id), world_id=WORLD_ID,
                      expected_revision=promise.page.object_revision, status="discarded")
    inaccessible = _inbox(client)["recaps"][0]["suggestions"][0]
    assert inaccessible["needs_refresh"]
    assert "promised eight" not in str(inaccessible)
    assert client.post(f"{INBOX}/{revised}/versions/1/suggestions/1", json={**link, "version": 3}, headers=OWNER).status_code == 409

    refreshed = client.post(f"{INBOX}/{revised}/retry", headers=OWNER)
    assert refreshed.status_code == 200, refreshed.text
    assert refreshed.json()["recaps"][0]["state"] == "pending"
    assert refreshed.json()["recaps"][0]["result_version"] == 2
    process_one(revised, WORLD_ID, infer=infer, recipe=recipe)
    recovered = _inbox(client)["recaps"][0]
    assert recovered["state"] == "ready"
    assert [item["excerpt"] for item in recovered["suggestions"][0]["evidence"]] == [CORRECTED]
    assert client.post(f"{INBOX}/{revised}/versions/1/suggestions/1", json={**link, "version": 3},
                       headers=OWNER).status_code == 409
    reviewed = client.post(f"{INBOX}/{revised}/versions/2/suggestions/1", json={**link, "version": 3}, headers=OWNER)
    assert reviewed.status_code == 200, reviewed.text
    assert len(recovered["previous_reviews"]) == 3

    # A formatting-only save keeps the decision and does not repeat comparison.
    snap = pages.snapshot_page(target, world_id=WORLD_ID)
    pages.commit_page(target, f"\n  {CORRECTED}  \n", world_id=WORLD_ID, expected_revision=snap.page.object_revision,
                      expected_working_copy_revision=snap.working_copy_revision)
    ((cosmetic, _),) = pending()
    before_cosmetic = len(calls)
    process_one(cosmetic, WORLD_ID, infer=infer, recipe=recipe)
    retained = _inbox(client)["recaps"][0]
    assert retained["state"] == "ready"
    assert retained["suggestions"] == []
    assert len(retained["previous_reviews"]) == 4
    assert len(calls) == before_cosmetic + 1 and calls[-1][0] is RecapObservations


def test_recap_review_pause_retry_and_provider_fence(application_state_dsn, monkeypatch):
    _seed(application_state_dsn)
    client = _client(monkeypatch)
    _enable(client)
    _save(WORLD_ID, "lantern", 2, "Saved recap", "The bell keeper promised to fix the eastern bell.")
    ((work, _),) = pending()
    calls = []

    def pause_before_provider(schema, instructions, packet, *, authorize):
        response = client.post(SETTING, headers=OWNER, json={"enabled": False})
        assert response.status_code == 200, response.text
        authorize()
        calls.append(packet)
        raise AssertionError("Paused review entered the provider")

    process_one(work, WORLD_ID, infer=pause_before_provider, recipe=lambda: "b" * 64)
    assert calls == [] and pending() == []
    assert _inbox(client)["recaps"][0]["state"] == "pending"

    _enable(client)

    def unavailable(schema, instructions, packet, *, authorize):
        authorize()
        raise RuntimeError("Synthetic provider outage")

    for _ in range(3):
        with psycopg.connect(application_state_dsn) as conn:
            conn.execute("UPDATE loose_ends.recap_review SET available_at = now() - interval '1s' WHERE work_id = %s", (work,))
        process_one(work, WORLD_ID, infer=unavailable, recipe=lambda: "b" * 64)
    assert _inbox(client)["recaps"][0]["state"] == "failed"
    assert pending() == []

    retry = client.post(f"{INBOX}/{work}/retry", headers=OWNER)
    assert retry.status_code == 200, retry.text
    assert retry.json()["recaps"][0]["state"] == "pending"
    assert pending() == [(work, WORLD_ID)]


def test_recap_refresh_recognizes_reviewed_evidence_and_new_slot_effects(application_state_dsn, monkeypatch):
    _seed(application_state_dsn)
    client = _client(monkeypatch)
    _enable(client)
    background, _ = _save(WORLD_ID, "harbor", 1, "Early crossing", "The host broke a borrowed oar.")
    compare = []

    def infer(schema, instructions, packet, *, authorize):
        authorize()
        if schema is RecapObservations:
            return RecapObservations.model_validate({"observations": [
                {"kind": "related_event" if "broke" in row["text"] else "commitment",
                 "statement": row["text"], "lines": [row["id"]]} for row in packet["lines"]
            ]}), {}
        if packet["session"] == 1:
            return RecapAnalysis(proposals=[]), {}
        compare.append(packet)
        oar_title = "Return the oar" if packet["earlier"] else "Bring back the borrowed oar"
        proposals = [_proposal("new", oar_title, observations=[1],
                               earlier=[row["id"] for row in packet["earlier"]])]
        if not packet["earlier"]:
            proposals.append(_proposal("new", "Find the ferryman", observations=[2]))
        return RecapAnalysis.model_validate({"proposals": proposals}), {}

    def drain():
        ((work, _),) = pending()
        process_one(work, WORLD_ID, infer=infer, recipe=lambda: "c" * 64)
        return work

    drain()
    page, _ = _save(WORLD_ID, "harbor", 2, "The crossing", "The host asked for the oar back.\nFind the ferryman, the host said.")
    work = drain()
    first = client.post(f"{INBOX}/{work}/versions/1/suggestions/1", headers=OWNER,
                        json={"action": "track", "title": "Return the host's oar"})
    assert first.status_code == 200, first.text
    old_id = first.json()["recaps"][0]["suggestions"][0]["review"]["thread_id"]

    pages.update_page(str(background.page.work_object_id), world_id=WORLD_ID,
                      expected_revision=background.page.object_revision, status="discarded")
    assert client.post(f"{INBOX}/{work}/retry", headers=OWNER).status_code == 200
    assert drain() == work
    updated = _inbox(client)["recaps"][0]
    assert updated["result_version"] == 2
    only, = updated["suggestions"]
    assert only["title"] == "Find the ferryman"
    created = client.post(f"{INBOX}/{work}/versions/2/suggestions/1", headers=OWNER,
                          json={"action": "track", "title": "Find the ferryman"})
    assert created.status_code == 200, created.text
    result = created.json()["recaps"][0]
    assert result["suggestions"][0]["review"]["thread_id"] != old_id
    assert result["previous_reviews"][0]["review"]["thread_id"] == old_id

    target = str(page.page.work_object_id)
    basis = pages.snapshot_page(target, world_id=WORLD_ID)
    pages.commit_page(target, "\nThe host asked for the oar back.\nFind the ferryman, the host said.\n\n",
                      world_id=WORLD_ID, expected_revision=basis.page.object_revision,
                      expected_working_copy_revision=basis.working_copy_revision)
    drain()
    assert _inbox(client)["recaps"][0]["suggestions"] == []
    assert len(compare) == 2
    basis = pages.snapshot_page(target, world_id=WORLD_ID)
    pages.commit_page(target, basis.markdown + "\nThe sky was clear.", world_id=WORLD_ID,
                      expected_revision=basis.page.object_revision, expected_working_copy_revision=basis.working_copy_revision)
    drain()
    assert _inbox(client)["recaps"][0]["suggestions"] == []
    assert len(compare) == 3
    assert len(client.get(WORLD, headers=OWNER).json()) == 2


def test_recap_reclassification_compares_a_new_campaign_and_session(application_state_dsn, monkeypatch):
    _seed(application_state_dsn)
    client = _client(monkeypatch)
    _enable(client)
    markdown = "An envoy needs the salt barges escorted."
    page, revision = _save(WORLD_ID, "northern-waters", 1, "Envoy", markdown)
    seeds = []

    def infer(schema, instructions, packet, *, authorize):
        authorize()
        if schema is RecapObservations:
            return RecapObservations.model_validate({"observations": [
                {"kind": "commitment", "statement": markdown, "lines": [1]},
            ]}), {}
        seeds.append(packet["session"])
        proposals = [_proposal("new", "Escort the salt barges", observations=[1])] if packet["session"] == 7 else []
        return RecapAnalysis.model_validate({"proposals": proposals}), {}

    ((old, _),) = pending()
    process_one(old, WORLD_ID, infer=infer, recipe=lambda: "d" * 64)
    assert _inbox(client)["recaps"][0]["suggestions"] == []
    pages.update_page(str(page.page.work_object_id), world_id=WORLD_ID, expected_revision=page.page.object_revision,
                      recap_campaign_id="southern-waters", recap_session=7)
    ((reclassified, _),) = pending()
    assert reclassified != old
    process_one(reclassified, WORLD_ID, infer=infer, recipe=lambda: "d" * 64)
    changed = _inbox(client)["recaps"][0]
    assert changed["source"]["work_revision_id"] == str(revision.work_revision_id)
    assert changed["source"]["campaign_id"] == "southern-waters"
    assert [item["title"] for item in changed["suggestions"]] == ["Escort the salt barges"]
    assert seeds == [1, 7]


def test_review_identity_distinguishes_same_line_promises_and_changed_conflict_evidence():
    current = {"work_revision_id": uuid4(), "campaign_id": "harbor", "session": 3,
               "markdown": "Harbor patrol saw two boats. Lio promised a rope and a coat."}
    observations = [
        Occurrence(kind="contradiction", statement="The patrol saw two boats.", lines=[1]),
        Occurrence(kind="commitment", statement="Lio promised a rope.", lines=[1]),
        Occurrence(kind="commitment", statement="Lio promised a coat.", lines=[1]),
    ]

    def earlier(account):
        previous = {"work_revision_id": uuid4(), "campaign_id": "harbor", "session": 2}
        statement = Occurrence(kind="related_event", statement=account, lines=[1])
        return [(previous, statement, _proofs([statement], {1: account})[1])]

    def analysis(conflict, rope):
        return RecapAnalysis.model_validate({"proposals": [
            _proposal("conflict", conflict, observations=[1], earlier=[1]),
            _proposal("new", rope, observations=[2]),
            _proposal("new", "Provide a coat", observations=[3]),
        ]})

    found = _ground(analysis("Disputed boat count", "Bring a rope"), current, observations,
                    earlier("The harbor ledger counted four boats."), [], {}, set())
    assert len(found) == 3
    retained = {item["fingerprint"] for item in found}
    same = _ground(analysis("How many boats were there?", "Supply the promised rope"), current, observations,
                   earlier("The harbor ledger counted four boats."), [], {}, retained)
    assert same == []
    revised = _ground(analysis("Disputed boat count", "Bring a rope"), current, observations,
                      earlier("The harbor ledger counted nine boats."), [], {}, retained)
    assert [item["kind"] for item in revised] == ["conflict"]


def test_reordering_same_line_observations_does_not_transfer_a_review():
    source = {"work_revision_id": uuid4(), "campaign_id": "harbor", "session": 3,
              "markdown": "Lio promised to bring a rope and pay the toll."}
    rope = Occurrence(kind="commitment", statement="Lio promised to bring a rope.", lines=[1])
    toll = Occurrence(kind="commitment", statement="Lio promised to pay the toll.", lines=[1])
    first = RecapAnalysis.model_validate({"proposals": [_proposal("new", "Bring a rope", observations=[1])]})
    recorded, = _ground(first, source, [rope, toll], [], [], {}, set())
    later = RecapAnalysis.model_validate({"proposals": [
        _proposal("new", "Pay the toll", observations=[1]),
        _proposal("new", "Supply the rope", observations=[2]),
    ]})
    retained = _ground(later, source, [toll, rope], [], [], {}, {recorded["fingerprint"]})
    assert [item["title"] for item in retained] == ["Pay the toll"]



def test_partial_check_cites_a_later_correction_in_the_same_recap():
    lines = [
        "The keeper initially reported receiving half the promised rope.",
        "The keeper corrected the receipt. They inspected the rope and handed it back immediately.",
        "A cook visited the dock.",
    ]
    source = {"markdown": "\n".join(lines)}
    observations = [
        Occurrence(kind=kind, statement=line, lines=[number])
        for number, (kind, line) in enumerate(zip(("progress", "related_event", "related_event"), lines), 1)
    ]
    analysis = RecapAnalysis.model_validate({
        "proposals": [],
        "partial_outcomes": [{**_proposal("partial", "Promised rope", observations=[1], thread=1),
                              "qualifications": [2]}],
    })
    threads = [{"title": "Promised rope", "description": ""}]
    checks = []

    def infer(schema, instructions, packet, *, authorize):
        authorize()
        checks.append(packet)
        assert schema is PartialOutcomeReview
        proposal, = packet["proposals"]
        assert proposal["observations"] == [{"id": 1, "passages": [lines[0]]}]
        assert proposal["qualifications"] == [{"id": 2, "passages": [lines[1]]}]
        outcome, proof = [("no_delivery", 3), ("partial", 2), ("no_delivery", 2)][len(checks) - 1]
        return PartialOutcomeReview(decisions=[{
            "proposal": 1, "outcome": outcome, "title": "No rope was delivered",
            "explanation": "The keeper corrected the receipt and returned the rope.", "observations": [proof],
            "qualifications": [],
        }]), {}

    for _ in range(2):
        with pytest.raises(ApplicationStateConflictError, match="invalid evidence reference"):
            _check_proposed_outcomes(analysis, source, observations, [], threads, infer=infer, authorize=lambda: None)
    result, _ = _check_proposed_outcomes(analysis, source, observations, [], threads, infer=infer, authorize=lambda: None)
    corrected, = result
    assert corrected.proposal.kind == "changed"
    assert corrected.proposal.observations == [2]



def test_no_delivery_correction_suppresses_only_the_superseded_fulfillment():
    lines = [
        "The courier initially reported that the rope had been delivered.",
        "The courier corrected the receipt. They displayed one sample without delivering any rope.",
        "The courier paid the independent mooring fee.",
        "The gatekeeper cancelled the order for an extra rope.",
        "The dock was quiet throughout the reports.",
    ]
    source = {"work_revision_id": uuid4(), "campaign_id": "harbor", "session": 3, "markdown": "\n".join(lines)}
    observations = [
        Occurrence(kind=kind, statement=line, lines=[number])
        for number, (kind, line) in enumerate(zip(
            ("fulfilled", "contradiction", "fulfilled", "cancelled", "related_event"), lines,
        ), 1)
    ]
    analysis = RecapAnalysis.model_validate({
        "proposals": [
            _proposal("resolved", "Promised rope", observations=[1]),
            _proposal("resolved", "Mooring fee paid", observations=[3], thread=2),
            _proposal("resolved", "Extra rope cancelled", observations=[4], thread=1),
            _proposal("changed", "Promised rope", observations=[2]),
            _proposal("conflict", "Disputed receipt", observations=[2, 5]),
        ],
        "partial_outcomes": [_proposal("partial", "Reported rope delivery", observations=[1], thread=1)],
    })
    threads = [{"thread_id": uuid4(), "title": "Promised rope", "description": ""},
               {"thread_id": uuid4(), "title": "Mooring fee", "description": ""}]

    def infer(schema, instructions, packet, *, authorize):
        authorize()
        assert schema is PartialOutcomeReview
        proposal, = packet["proposals"]
        assert proposal["qualifications"] == [
            {"id": 2, "passages": [lines[1]]}, {"id": 4, "passages": [lines[3]]},
        ]
        return PartialOutcomeReview(decisions=[{
            "proposal": 1, "outcome": "no_delivery", "title": "No rope delivered",
            "explanation": "The correction says only a sample was displayed.", "observations": [2],
        }]), {}

    checked, _ = _check_proposed_outcomes(analysis, source, observations, [], threads, infer=infer, authorize=lambda: None)
    findings = _ground(analysis, source, observations, [], threads, {}, set(), checked_outcomes=checked)
    assert [item["title"] for item in findings] == [
        "No rope delivered", "Mooring fee paid", "Extra rope cancelled", "Disputed receipt",
    ]
    assert [proof["line"] for proof in findings[0]["evidence"]] == [2]



def test_shared_ledger_title_does_not_bind_or_suppress_an_independent_fulfillment():
    lines = [
        "Both the harbor and the wharf initially reported receiving rope.",
        "The harbor keeper corrected the account. No rope was left at the harbor.",
    ]
    source = {"work_revision_id": uuid4(), "campaign_id": "coast", "session": 3, "markdown": "\n".join(lines)}
    observations = [Occurrence(kind=kind, statement=line, lines=[number])
                    for number, (kind, line) in enumerate(zip(("fulfilled", "contradiction"), lines), 1)]
    earlier = [
        ({"work_revision_id": uuid4(), "campaign_id": "coast", "session": 1},
         Occurrence(kind="commitment", statement=statement, lines=[1]), ("commitment", (statement,), ""))
        for statement in ("Deliver rope to the harbor", "Deliver rope to the wharf")
    ]
    threads = [{"thread_id": uuid4(), "title": "Promised rope", "description": description}
               for description in ("Harbor order", "Wharf order")]
    analysis = RecapAnalysis.model_validate({
        "proposals": [_proposal("resolved", "Promised rope", observations=[1], earlier=[2])],
        "partial_outcomes": [{**_proposal("partial", "Harbor delivery", observations=[1], thread=1, earlier=[1]),
                              "qualifications": [2]}],
    })

    def infer(schema, instructions, packet, *, authorize):
        authorize()
        assert schema is PartialOutcomeReview
        return PartialOutcomeReview(decisions=[{
            "proposal": 1, "outcome": "no_delivery", "title": "No harbor delivery",
            "explanation": lines[1], "observations": [2],
        }]), {}

    checked, _ = _check_proposed_outcomes(analysis, source, observations, earlier, threads,
                                           infer=infer, authorize=lambda: None)
    changed, resolved = _ground(analysis, source, observations, earlier, threads, {}, set(), checked_outcomes=checked)
    assert changed["thread_id"] == str(threads[0]["thread_id"])
    assert resolved["kind"] == "resolved"
    assert resolved["thread_id"] is None
    assert {evidence["revision"] for evidence in resolved["evidence"]} == {
        str(source["work_revision_id"]), str(earlier[1][0]["work_revision_id"]),
    }



def test_revision_correction_can_link_to_an_untracked_previous_outcome(application_state_dsn, monkeypatch):
    _seed(application_state_dsn)
    client = _client(monkeypatch)
    _enable(client)
    _save(WORLD_ID, "harbor", 1, "Warehouse agreement", "The warehouse expected eight bundles of rope.")
    source_text = "Four of the eight expected bundles of rope were unloaded at the warehouse."
    revised_text = "The warehouse corrected the note. The rope was on display and none was unloaded."
    page, _ = _save(WORLD_ID, "harbor", 2, "Warehouse receipt", source_text)
    target = str(page.page.work_object_id)
    recipe = lambda: "e" * 64

    def infer(schema, instructions, packet, *, authorize):
        authorize()
        if schema is RecapObservations:
            return RecapObservations(observations=[
                {"kind": "commitment" if "expected eight" in row["text"] else "progress",
                 "statement": row["text"], "lines": [row["id"]]}
                for row in packet["lines"]
            ]), {}
        if schema is PartialOutcomeReview:
            current, = packet["proposals"]
            if current["previous_revision_outcome"] is not None:
                assert current["previous_revision_outcome"] == {"title": "Rope partially unloaded", "kind": "partial"}
                assert current["observations"] == [{"id": 1, "passages": [revised_text]}]
                return PartialOutcomeReview(decisions=[{
                    "proposal": 1, "outcome": "no_delivery", "title": "No rope unloaded",
                    "explanation": revised_text, "observations": [1],
                }]), {}
            return PartialOutcomeReview(decisions=[{
                "proposal": 1, "outcome": "partial", "title": "Rope partially unloaded",
                "explanation": "Four bundles were unloaded and four remain owed.", "observations": [1],
            }]), {}
        if packet["session"] == 1:
            return RecapAnalysis(proposals=[]), {}
        if packet["revision"] == 1:
            return RecapAnalysis(proposals=[], partial_outcomes=[
                _proposal("partial", "Rope partially unloaded", observations=[1], earlier=[1]),
            ]), {}
        assert packet["previous_revision_outcomes"] == [{"id": 1, "title": "Rope partially unloaded", "kind": "partial"}]
        correction = _proposal("changed", "No rope unloaded", observations=[1])
        return RecapAnalysis(proposals=[
            {**correction, "previous_outcome": 99},
            {**correction, "previous_outcome": 1},
        ]), {}

    for work, _ in pending():
        process_one(work, WORLD_ID, infer=infer, recipe=recipe)
    original = _inbox(client)["recaps"][0]["suggestions"][0]
    assert original["kind"] == "partial" and original["thread_id"] is None
    snap = pages.snapshot_page(target, world_id=WORLD_ID)
    pages.commit_page(target, revised_text, world_id=WORLD_ID, expected_revision=snap.page.object_revision,
                      expected_working_copy_revision=snap.working_copy_revision)
    ((work, _),) = pending()
    process_one(work, WORLD_ID, infer=infer, recipe=recipe)
    item, = _inbox(client)["recaps"][0]["suggestions"]
    assert item["kind"] == "changed"
    assert item["thread_id"] is None
    assert [evidence["excerpt"] for evidence in item["evidence"]] == [revised_text]
    assert client.get(WORLD, headers=OWNER).json() == []



@pytest.mark.parametrize("tracked", [True, False])
def test_previous_outcome_correction_suppresses_a_retracted_receipt(tracked):
    lines = [
        "The keeper initially logged eight bundles of rope as unloaded.",
        "The keeper corrected the log. Nothing had been unloaded; the bundles were returned.",
    ]
    source = {"work_revision_id": uuid4(), "campaign_id": "coast", "session": 3, "markdown": "\n".join(lines)}
    observations = [Occurrence(kind=kind, statement=line, lines=[number])
                    for number, (kind, line) in enumerate(zip(("fulfilled", "contradiction"), lines), 1)]
    threads = [{"thread_id": uuid4(), "title": "Promised rope", "description": ""}]
    prior = [{"title": "Rope unloaded", "kind": "resolved", "thread_id": str(threads[0]["thread_id"]) if tracked else None,
              "fingerprint": "a" * 64}]
    analysis = RecapAnalysis(proposals=[
        _proposal("resolved", "Promised rope" if tracked else "Unloaded rope", observations=[1],
                  thread=1 if tracked else None, earlier=[] if tracked else [1]),
        {**_proposal("changed", "No rope unloaded", observations=[2]),
         "previous_outcome": 1, "qualifications": [] if tracked else [1]},
        {**_proposal("changed", "Mixed references", observations=[2], earlier=[1]), "previous_outcome": 1},
    ])

    examined = []

    def infer(schema, instructions, packet, *, authorize):
        examined.append(packet)
        checked, = packet["proposals"]
        assert checked["observations"] == [{"id": 2, "passages": [lines[1]]}]
        assert checked["qualifications"] == [{"id": 1, "passages": [lines[0]]}]
        return PartialOutcomeReview(decisions=[{
            "proposal": 1, "outcome": "no_delivery", "title": "No rope unloaded",
            "explanation": lines[1], "observations": [1] if len(examined) == 1 else [2], "qualifications": [1],
        }]), {}

    earlier = [
        ({"work_revision_id": uuid4(), "campaign_id": "coast", "session": 1},
         Occurrence(kind="commitment", statement="Promised rope", lines=[1]), ("commitment", ("Promised rope",), ""))
    ]
    with pytest.raises(ApplicationStateConflictError, match="invalid evidence reference"):
        _check_proposed_outcomes(analysis, source, observations, earlier, threads, infer=infer,
                                 authorize=lambda: None, previous_outcomes=prior)
    checked, _ = _check_proposed_outcomes(analysis, source, observations, earlier, threads, infer=infer,
                                           authorize=lambda: None, previous_outcomes=prior)
    correction, = _ground(analysis, source, observations, earlier, threads, {}, set(),
                          checked_outcomes=checked, previous_outcomes=prior)
    assert correction["kind"] == "changed"
    assert correction["thread_id"] == (str(threads[0]["thread_id"]) if tracked else None)
