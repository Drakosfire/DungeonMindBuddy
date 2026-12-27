"""Bound a resumable historical scan through the real GM API with a synthetic provider."""

import asyncio
from threading import Event
from uuid import uuid4

import httpx
import psycopg
import pytest
from psycopg.rows import dict_row

from application_state.content import pages
from application_state.loose_ends.opportunities import assemble_inputs
from application_state.unit_of_work import checked_unit_of_work
from application_state.loose_ends.history_scan_types import HistoricalAnalysis, HistoricalLinkReview, RecapObservations
from apps.live_control_server.routes import loose_ends
from tests.application_state.test_loose_end_history_scope_http import _save
from tests.application_state.test_loose_ends_http import ORIGIN, OWNER, WORLD, _client, _seed

HISTORY = WORLD + "/history"


def test_background_history_scan_finishes_after_the_client_leaves(application_state_dsn, monkeypatch):
    _seed(application_state_dsn)
    client = _client(monkeypatch)
    _save("lantern-reach", "coast", 1, "Wharf", "Neri promised to return the lantern.")
    _save("lantern-reach", "coast", 2, "Homecoming", "Neri returned the lantern.")
    entered, release = Event(), Event()
    stages = []

    def infer(schema, instructions, packet, *, authorize):
        authorize()
        stages.append(schema)
        if schema is RecapObservations:
            statement = packet["lines"][0]["text"]
            return RecapObservations(observations=[{
                "kind": "commitment" if "promised" in statement else "fulfilled",
                "statement": statement, "lines": [1],
            }]), {}
        if schema is HistoricalLinkReview:
            return HistoricalLinkReview(decisions=[{"finding": 1, "supported": True}]), {}
        assert schema is HistoricalAnalysis
        assert packet["question"] == ""
        entered.set()
        assert release.wait(8), "the run did not acknowledge while synthesis was blocked"
        return HistoricalAnalysis(findings=[{
            "title": "Return the lantern", "status": "fulfilled",
            "explanation": "The lantern was returned.", "onset": ["1.1"], "developments": ["2.1"],
        }]), {}

    monkeypatch.setattr(loose_ends, "infer_history", infer)
    scan_id = str(uuid4())
    scope = {"campaigns": [{"campaign_id": "coast", "first_session": 1, "last_session": 2}], "cutoff": None}
    review = client.post(HISTORY + "/review", headers=OWNER, json=scope).json()
    collection = HISTORY + "/scans"
    exact = f"{collection}/{scan_id}"
    advance = exact + "/advance"
    start = client.post(collection, headers=OWNER, json={
        "scan_id": scan_id, "scope": scope, "review_digest": review["review_digest"],
    })
    assert start.status_code == 200, start.text
    run_headers = {**OWNER, "Accept": "application/vnd.buddy.history-run+json"}
    assert client.post(advance, headers={**run_headers, "X-Test-Subject": "player"}).status_code == 403
    assert not entered.is_set()

    async def exercise():
        try:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=client.app), base_url=ORIGIN) as browser:
                first = await asyncio.wait_for(browser.post(advance, headers=run_headers), timeout=4)
                assert first.status_code == 200 and first.json()["state"] == "running", first.text
                assert first.headers["cache-control"] == "no-store"
                assert await asyncio.to_thread(entered.wait, 5)
                duplicate = await browser.post(advance, headers=run_headers)
                assert duplicate.status_code == 200 and duplicate.json()["state"] == "running"
                progress = await browser.get(exact, headers=run_headers)
                assert progress.status_code == 200
                assert progress.json()["scan"]["progress"]["read"] == 2
                assert progress.json()["scan"]["findings"] is None
            # Close the first client while the provider is held. Opening a new page
            # does not issue another advance request to finish the saved scan.
        finally:
            release.set()
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=client.app), base_url=ORIGIN) as reopened:
            async with asyncio.timeout(5):
                while True:
                    saved = await reopened.get(exact, headers=run_headers)
                    assert saved.status_code == 200
                    assert saved.json()["state"] != "failed", saved.text
                    if saved.json()["scan"]["findings"] is not None:
                        break
                    await asyncio.sleep(0.02)
            assert saved.json()["state"] == "idle"
            finding, = saved.json()["scan"]["findings"]
            assert finding["status"] == "fulfilled"
            assert finding["evidence"][0]["excerpt"] == "Neri promised to return the lantern."
            assert finding["later_evidence"][0]["excerpt"] == "Neri returned the lantern."
            assert (await reopened.get(WORLD + "/recaps/reviews", headers=OWNER)).json()["enabled"] is False

    asyncio.run(exercise())
    assert stages == [RecapObservations, RecapObservations, HistoricalAnalysis, HistoricalLinkReview]


def test_history_scan_persists_steps_and_binds_later_evidence_before_the_cutoff(application_state_dsn, monkeypatch):
    _seed(application_state_dsn)
    client = _client(monkeypatch)
    world = "lantern-reach"
    quay, early = _save(world, "old", 1, "Quay", "  The porter promised a parcel and ongoing care.  ")
    final, later = _save(world, "new", 1, "Market", "The parcel arrived.\nThe summons came.\nSECRET LATER OUTCOME")
    other = _save(world, "new", 1, "Unsequenced note", "OTHER ACCOUNT AFTER UNKNOWN POINT.")
    _save(world, "new", 2, "Following day", "FUTURE SESSION CONTENT.")
    called = []

    def infer(schema, instructions, packet, *, authorize):
        authorize()
        called.append(packet)
        assert all(marker not in str(packet) for marker in (
            "SECRET LATER", "OTHER ACCOUNT", "FUTURE SESSION", str(later.work_revision_id), str(other[0].page.work_object_id),
        ))
        if schema is RecapObservations:
            statement = packet["lines"][0]["text"]
            kind = "progress" if "arrived" in statement else "commitment"
            return RecapObservations.model_validate({"observations": [
                {"kind":kind, "statement":statement, "lines":[1]},
            ]}), {"provider": "synthetic", "input_tokens": 1}
        if schema is HistoricalLinkReview:
            return HistoricalLinkReview(decisions=[{"finding": 1, "supported": True}]), {}
        assert schema is HistoricalAnalysis
        if packet["question"] == "Check reversed campaigns":
            assert [(row["campaign_order"], row["kind"]) for row in packet["observations"]] == [
                (1, "progress"), (2, "commitment"),
            ]
            onset, outcome = "2.1", "1.1"
        else:
            assert [item["campaign_order"] for item in packet["observations"]] == [1, 2]
            onset, outcome = "1.1", "2.1"
        return HistoricalAnalysis.model_validate({"findings":[{
            "title":"The porter’s care obligation", "status":"partial",
            "explanation":"The parcel arrived. Further care remains open at the cutoff.",
            "onset":[onset], "developments":[outcome],
        }]}), {"provider": "synthetic", "output_tokens": 1}

    monkeypatch.setattr(loose_ends, "infer_history", infer)
    scan_id = str(uuid4())
    create = {
        "scan_id": scan_id, "question": "What can the party do tomorrow?",
        "scope": {
            "campaigns": [{"campaign_id": key, "first_session": 1, "last_session": 1} for key in ("old", "new")],
            "cutoff": {"document_id": str(final.page.work_object_id), "work_revision_id": str(later.work_revision_id),
                       "through": "The summons came."},
        },
    }
    denied = {"Origin": OWNER["Origin"], "X-Test-Subject": "player"}
    start = HISTORY + "/scans"
    step = f"{start}/{scan_id}/advance"
    latest = HISTORY + "/latest"
    review = client.post(HISTORY + "/review", headers=OWNER, json=create["scope"])
    assert review.status_code == 200, review.text
    create["review_digest"] = review.json()["review_digest"]
    assert client.post(start, headers=denied, json=create).status_code == 403
    assert client.post(start, headers=OWNER, json={**create, "review_digest": "0" * 64}).status_code == 409
    pages.update_page(str(quay.page.work_object_id), world_id=world,
                      expected_revision=quay.page.object_revision, title="Renamed Quay")
    refreshed = client.post(HISTORY + "/review", headers=OWNER, json=create["scope"]).json()
    assert refreshed["campaigns"][0]["recaps"][0]["work_revision_id"] == str(early.work_revision_id)
    assert refreshed["review_digest"] != create["review_digest"]
    assert client.post(start, headers=OWNER, json=create).status_code == 409
    create["review_digest"] = refreshed["review_digest"]
    response = client.post(start, headers=OWNER, json=create)
    assert response.status_code == 200, response.text
    assert response.json()["progress"]["read"] == 0
    assert response.json()["scope"]["excluded_final_recaps"] == 1
    assert response.json()["scope"]["boundary"]["through"] == "The summons came."
    assert called == []
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended('buddy-world:lantern-reach', 0))")
        assert client.post(step, headers=OWNER).status_code == 409
        assert called == []
    progress = client.post(step, headers=OWNER).json()["progress"]
    assert progress["read"] == 1
    assert progress["preview"]["evidence"][0]["excerpt"] == "  The porter promised a parcel and ongoing care.  "

    client.close()
    client = _client(monkeypatch)
    assert client.get(latest, headers=denied).status_code == 403
    assert client.get(latest.replace("lantern-reach", "river-reach"), headers=OWNER).json() is None
    assert client.get(latest, headers=OWNER).json()["progress"]["read"] == 1
    assert client.post(start, headers=OWNER, json=create).json()["progress"]["read"] == 1
    assert client.post(step, headers=OWNER).json()["progress"]["read"] == 2
    synthesized = client.post(step, headers=OWNER)
    assert synthesized.status_code == 200 and synthesized.json()["findings"] is None
    finished = client.post(step, headers=OWNER)
    assert finished.status_code == 200, finished.text
    finding, = finished.json()["findings"]
    assert finding["status"] == "partial"
    assert finding["evidence"][0]["excerpt"] == "  The porter promised a parcel and ongoing care.  "
    assert finding["later_evidence"][0]["excerpt"] == "The parcel arrived."
    assert finding["later_evidence"][0]["work_revision_id"] == str(later.work_revision_id)
    assert client.post(step, headers=OWNER).json() == finished.json()
    assert len(called) == 4
    assert client.get(WORLD, headers=OWNER).json() == []
    catalog = client.get(HISTORY + "/catalog", headers=OWNER)
    assert catalog.status_code == 200, catalog.text
    assert {row["title"]: row["scanned"] for row in catalog.json()} == {
        "Renamed Quay": True,
        "Market": False,
        "Unsequenced note": False,
        "Following day": False,
    }

    repeat = {**create, "scan_id": str(uuid4()), "question": "Check cached evidence"}
    kept = client.post(start, headers=OWNER, json=repeat).json()
    assert kept["progress"]["read"] == kept["progress"]["reused"] == 2
    repeat_step = f"{start}/{repeat['scan_id']}/advance"
    assert client.post(repeat_step, headers=OWNER).json()["findings"] is None
    replayed = client.post(repeat_step, headers=OWNER).json()
    assert replayed["findings"] == finished.json()["findings"]
    assert len(called) == 6

    pages.update_page(str(final.page.work_object_id), world_id=world, expected_revision=final.page.object_revision,
                      status="discarded")
    blocked = client.get(latest, headers=OWNER)
    assert blocked.status_code == 409
    assert "The parcel arrived." not in blocked.text

    _save(world, "before", 1, "Before the promise", "The parcel arrived.")
    reverse = {**create, "scan_id": str(uuid4()), "question": "Check reversed campaigns", "scope": {
        "campaigns": [{"campaign_id": key, "first_session": 1, "last_session": 1} for key in ("before", "old")],
        "cutoff": None,
    }}
    reverse["review_digest"] = client.post(HISTORY + "/review", headers=OWNER,
                                           json=reverse["scope"]).json()["review_digest"]
    assert client.post(start, headers=OWNER, json=reverse).status_code == 200
    reverse_step = f"{start}/{reverse['scan_id']}/advance"
    assert client.post(reverse_step, headers=OWNER).json()["progress"]["read"] == 2
    assert client.post(reverse_step, headers=OWNER).json()["findings"] is None
    reverse_result = client.post(reverse_step, headers=OWNER)
    assert reverse_result.status_code == 200, reverse_result.text
    reversed_finding, = reverse_result.json()["findings"]
    assert reversed_finding["status"] == "uncertain"
    assert reversed_finding["later_evidence"] == []

    document_id = str(quay.page.work_object_id)
    basis = pages.snapshot_page(document_id, world_id=world)
    _, revised = pages.commit_page(document_id, "Revised porter account.", world_id=world,
                                   expected_revision=basis.page.object_revision,
                                   expected_working_copy_revision=basis.working_copy_revision)
    recap = next(row for row in client.get(HISTORY + "/catalog", headers=OWNER).json() if row["document_id"] == document_id)
    assert recap["work_revision_id"] == str(revised.work_revision_id)
    assert not recap["scanned"]


def test_each_campaign_can_reopen_its_saved_scan(application_state_dsn, monkeypatch):
    _seed(application_state_dsn)
    client = _client(monkeypatch)
    world = "lantern-reach"
    _save(world, "coast", 1, "First voyage", "The harbor bell rang.")
    _save(world, "river", 1, "Barge trip", "The barge arrived.")

    def infer(schema, instructions, packet, *, authorize):
        authorize()
        if schema is RecapObservations:
            return RecapObservations(observations=[]), {}
        assert schema is HistoricalAnalysis
        return HistoricalAnalysis(findings=[]), {}

    monkeypatch.setattr(loose_ends, "infer_history", infer)
    def start_scan(campaign, last_session):
        scope = {"campaigns": [{"campaign_id": campaign, "first_session": 1, "last_session": last_session}], "cutoff": None}
        review = client.post(HISTORY + "/review", headers=OWNER, json=scope)
        scan_id = str(uuid4())
        start = client.post(HISTORY + "/scans", headers=OWNER, json={
            "scan_id": scan_id, "scope": scope, "review_digest": review.json()["review_digest"],
        })
        assert start.status_code == 200, start.text
        return scan_id

    start_scan("coast", 100)
    _save(world, "coast", 2, "Second voyage", "The harbor went quiet.")
    scans = {campaign: start_scan(campaign, end) for campaign, end in (("coast", 2), ("river", 1))}
    coast_path = f"{HISTORY}/scans/{scans['coast']}"
    for _ in range(2):
        assert client.post(coast_path + "/advance", headers=OWNER).status_code == 200

    river_step = f"{HISTORY}/scans/{scans['river']}/advance"
    assert client.post(river_step, headers=OWNER).status_code == 200
    assert client.post(river_step, headers=OWNER).json()["findings"] == []
    short = start_scan("coast", 1)
    assert client.post(f"{HISTORY}/scans/{short}/advance", headers=OWNER).json()["findings"] == []
    catalog = client.get(HISTORY + "/catalog", headers=OWNER).json()
    assert {item["campaign_id"]: item["saved_scan"] for item in catalog} == {
        "coast": {"scan_id": scans["coast"], "complete": False},
        "river": {"scan_id": scans["river"], "complete": True},
    }
    assert all(item["scanned"] for item in catalog)
    coast = client.get(coast_path, headers=OWNER)
    assert coast.status_code == 200 and coast.json()["findings"] is None
    denied = {"Origin": OWNER["Origin"], "X-Test-Subject": "player"}
    assert client.get(coast_path, headers=denied).status_code == 403
    assert client.get(coast_path.replace("lantern-reach", "river-reach"), headers=OWNER).status_code == 404
    assert client.get(coast_path + "?world=river-reach", headers=OWNER).status_code == 403
    assert client.post(coast_path + "/advance", headers=OWNER).json()["findings"] == []
    assert client.get(coast_path, headers=OWNER).json()["findings"] == []


@pytest.mark.parametrize("invalid_evidence", [None, "repair", "comparison"])
def test_history_rejects_unsupported_links_and_preserves_independent_findings(
    application_state_dsn, monkeypatch, invalid_evidence,
):
    _seed(application_state_dsn)
    client = _client(monkeypatch)
    world = "lantern-reach"
    shelter = "The River Guild proposed opening the flood shelter if the river rose."
    lantern = "Neri promised to deliver the blue lantern to the quay keeper."
    speech = "At a later River Guild meeting, Neri was called up to judge the parade."
    delivery = "The quay keeper accepted the promised blue lantern from Neri."
    bridge = "The masons offered to shore up the river bridge."
    equipment = "The masons would need two sets of braces before they could shore up the bridge."
    _save(world, "old", 1, "Flood season", f"{shelter}\n{lantern}\n{bridge}\n{equipment}")
    page, revision = _save(world, "new", 2, "Parade", f"{delivery}\n{speech}\nBEYOND THE CUTOFF.")
    kinds = {shelter: "planned", lantern: "commitment", speech: "related_event", delivery: "fulfilled",
             bridge: "commitment", equipment: "planned"}
    checks = []

    def infer(schema, instructions, packet, *, authorize):
        authorize()
        assert "BEYOND THE CUTOFF" not in str(packet)
        if schema is RecapObservations:
            return RecapObservations(observations=[
                {"kind": kinds[line["text"]], "statement": line["text"], "lines": [line["id"]]}
                for line in packet["lines"]
            ]), {}
        if schema is HistoricalAnalysis:
            return HistoricalAnalysis(findings=[
                {"title": "Neri organized the flood shelter", "status": "open",
                 "explanation": "The Guild called Neri up to activate the shelter.",
                 "onset": ["1.1", "2.2"], "developments": []},
                {"title": "Blue lantern delivered at the parade", "status": "fulfilled",
                 "explanation": "Neri delivered the blue lantern by judging the parade.",
                 "onset": ["1.2"], "developments": ["2.1", "2.2"]},
                {"title": "The Guild judged the bridge repair", "status": "open",
                 "explanation": "The bridge work was a parade entry.",
                 "onset": ["1.3", "1.4", "2.2"], "developments": []},
            ]), {}
        assert schema is HistoricalLinkReview
        assert {row["id"]: row["passages"] for row in packet["observations"]} == {
            "1.1": [shelter], "1.2": [lantern], "1.3": [bridge], "1.4": [equipment],
            "2.1": [delivery], "2.2": [speech],
        }
        checks.append(packet)
        kept = ["2.1", "1.1"] if invalid_evidence == "repair" else ["2.1"]
        links = [
            {"finding": 1, "supported": False},
            {"finding": 2, "supported": False, "repair": {
                "title": "Blue lantern delivered", "status": "fulfilled", "explanation": delivery,
                "onset": ["1.2"], "developments": kept,
            }},
            {"finding": 3, "supported": False, "repair": {
                "title": "Braces for the bridge", "status": "open", "explanation": equipment,
                "onset": ["1.3", "1.4"], "developments": [],
            }},
        ]
        if invalid_evidence == "comparison":
            links[1]["comparison"] = {
                "subject": "Lantern delivery",
                "first": {"observation": "1.2", "claim": lantern},
                "second": {"observation": "1.1", "claim": shelter},
                "relation": "incompatible", "explanation": "An unsupported comparison.",
            }
        return HistoricalLinkReview(decisions=links if len(checks) > 1 else links[:1]), {"provider": "synthetic"}

    monkeypatch.setattr(loose_ends, "infer_history", infer)
    scope = {
        "campaigns": [
            {"campaign_id": "old", "first_session": 1, "last_session": 1},
            {"campaign_id": "new", "first_session": 2, "last_session": 2},
        ],
        "cutoff": {"document_id": str(page.page.work_object_id), "work_revision_id": str(revision.work_revision_id),
                   "through": speech},
    }
    review = client.post(HISTORY + "/review", headers=OWNER, json=scope).json()
    scan_id = str(uuid4())
    start = client.post(HISTORY + "/scans", headers=OWNER,
                        json={"scope": scope, "scan_id": scan_id, "review_digest": review["review_digest"]})
    assert start.status_code == 200, start.text
    step = f"{HISTORY}/scans/{scan_id}/advance"
    for _ in range(3):
        in_progress = client.post(step, headers=OWNER)
        assert in_progress.status_code == 200 and in_progress.json()["findings"] is None
    assert client.post(step, headers=OWNER).status_code == 409

    client.close()
    client = _client(monkeypatch)
    assert client.get(HISTORY + "/latest", headers=OWNER).json()["findings"] is None
    done = client.post(step, headers=OWNER)
    assert done.status_code == 200, done.text
    isolated, fulfilled, bridge_work = done.json()["findings"]
    assert isolated["title"] == shelter
    assert isolated["status"] == "uncertain"
    assert [line["excerpt"] for line in isolated["evidence"]] == [shelter]
    assert isolated["later_evidence"] == []
    assert "activate the shelter" not in done.text
    assert "judging the parade" not in done.text
    assert "An unsupported comparison." not in done.text
    assert [line["excerpt"] for line in fulfilled["evidence"]] == [lantern]
    if invalid_evidence is None:
        assert fulfilled["status"] == "fulfilled"
        assert fulfilled["explanation"] == delivery
        assert [line["excerpt"] for line in fulfilled["later_evidence"]] == [delivery]
    else:
        assert fulfilled["title"] == lantern
        assert fulfilled["status"] == "uncertain"
        assert fulfilled["later_evidence"] == []
        assert fulfilled["comparison"] is None
    assert bridge_work["status"] == "open"
    assert [line["excerpt"] for line in bridge_work["evidence"]] == [bridge, equipment]
    assert bridge_work["later_evidence"] == []
    assert client.post(step, headers=OWNER).json() == done.json()
    assert len(checks) == 2
    assert client.get(HISTORY + "/latest", headers=OWNER).json() == done.json()


def test_history_compares_incompatible_uncertain_and_compatible_accounts(application_state_dsn, monkeypatch):
    _seed(application_state_dsn)
    client = _client(monkeypatch)
    world = "lantern-reach"
    earlier = [
        "At the noon bell, Ira recorded that the east lighthouse was dark.",
        "A child called the masked courier Fen.",
        "The passage gate was open at dawn.",
    ]
    later = [
        "At the same noon bell, the harbor log says the east lighthouse was lit.",
        "Another child said a courier wore a mask, but did not give a name.",
        "The passage gate was closed at night.",
    ]
    _save(world, "coast", 1, "Ira’s account", "\n".join(earlier))
    _save(world, "coast", 2, "Harbor log", "\n".join(later))
    checked = []
    descriptions = [
        ("Lighthouse at noon", "incompatible", "The two logs disagree about the same light at the same noon bell."),
        ("The masked courier", "unresolved", "The records may describe different masked couriers."),
        ("The passage gate", "compatible", "The gate could be open at dawn and closed at night."),
    ]

    def infer(schema, instructions, packet, *, authorize):
        authorize()
        if schema is RecapObservations:
            return RecapObservations(observations=[
                {"kind": "related_event", "statement": line["text"], "lines": [line["id"]]}
                for line in packet["lines"]
            ]), {}
        if schema is HistoricalAnalysis:
            return HistoricalAnalysis(findings=[
                {"title": f"Possibly contradictory reports about {title}", "status": "uncertain" if n == 1 else "conflict",
                 "explanation": "Check the paired accounts.", "onset": [f"1.{n}"], "developments": [f"2.{n}"]}
                for n, (title, _, _) in enumerate(descriptions, 1)
            ] + [
                {"title": "The gate reports prove sabotage", "status": "conflict",
                 "explanation": "The reports prove an intentional closure.", "onset": ["1.3", "2.3"],
                 "developments": []},
                {"title": "The courier had two incompatible aliases", "status": "uncertain",
                 "explanation": "The two names describe the same courier.", "onset": ["1.2"], "developments": ["2.2"]},
            ]), {}
        assert schema is HistoricalLinkReview
        checked.append(packet)
        assert {item["id"] for item in packet["observations"]} == {
            f"{source}.{line}" for source in (1, 2) for line in (1, 2, 3)
        }
        decisions = []
        for n, (title, relation, explanation) in enumerate(descriptions, 1):
            first = {"observation": f"1.{n}", "claim": earlier[n - 1]}
            second = {"observation": f"2.{n}", "claim": later[n - 1]}
            if n == 3:
                first, second = second, first
            decisions.append({"finding": n, "supported": True, "comparison": {
                "subject": title, "first": first, "second": second, "relation": relation, "explanation": explanation,
            }})
        assert packet["findings"][3]["status"] == "conflict"
        decisions.append({"finding": 4, "supported": True})
        decisions.append({"finding": 5, "supported": True, "comparison": {
            "subject": "The courier had two incompatible aliases", "relation": "incompatible",
            "first": {"observation": "1.2", "claim": "The courier used the name Fen."},
            "second": {"observation": "1.2", "claim": "The same text gives a different name."},
            "explanation": "The proposed comparison cites the same observation twice.",
        }})
        return HistoricalLinkReview(decisions=decisions), {}

    monkeypatch.setattr(loose_ends, "infer_history", infer)
    scope = {"campaigns": [{"campaign_id": "coast", "first_session": 1, "last_session": 2}]}
    review = client.post(HISTORY + "/review", headers=OWNER, json=scope).json()
    scan_id = str(uuid4())
    started = client.post(HISTORY + "/scans", headers=OWNER,
                          json={"scope": scope, "scan_id": scan_id, "review_digest": review["review_digest"]})
    assert started.status_code == 200, started.text
    step = f"{HISTORY}/scans/{scan_id}/advance"
    for _ in range(3):
        assert client.post(step, headers=OWNER).json()["findings"] is None
    done = client.post(step, headers=OWNER)
    assert done.status_code == 200, done.text
    findings = done.json()["findings"]
    assert [finding["status"] for finding in findings] == ["conflict", "uncertain", "uncertain", "uncertain"]
    assert findings[3]["title"] == earlier[2]
    assert findings[3]["comparison"] is None
    assert "proves sabotage" not in done.text and "intentional closure" not in done.text
    assert "The courier had two incompatible aliases" not in done.text
    assert len(checked) == 1
    for index, (finding, (title, relation, explanation)) in enumerate(zip(findings, descriptions)):
        comparison = finding["comparison"]
        assert finding["title"] == title
        assert comparison["relation"] == relation
        assert finding["explanation"] == explanation
        exact_claims = {account["claim"]: account["evidence"][0]["excerpt"]
                        for account in (comparison["first"], comparison["second"])}
        assert exact_claims == {earlier[index]: earlier[index], later[index]: later[index]}
    with checked_unit_of_work() as conn, conn.cursor(row_factory=dict_row) as cur:
        packet, *_ = assemble_inputs(cur, world, "Find the passage gate at dawn", None, "", ["passage gate"])
        gate, = [item for item in packet["related_historical_findings"] if item.get("comparison", {}).get("relation") == "compatible"]
        assert gate == {"status": "uncertain", "onset": ["1.3"], "developments": ["2.3"],
                        "comparison": {"relation": "compatible", "accounts": ["2.3", "1.3"]}}
    assert client.get(HISTORY + "/latest", headers=OWNER).json() == done.json()
    assert client.get(WORLD, headers=OWNER).json() == []
