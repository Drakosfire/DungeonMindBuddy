"""Authorized Page discovery and the real Jev envelope with a controlled transport."""
import asyncio
import json
from types import SimpleNamespace
from uuid import uuid4

import httpx2
import psycopg
import pytest

from application_state.content import pages
from apps.live_control_server.services import direct_passage
from tests.page_fixtures import create_page_fixture, save_page

REQUEST = ("Airships are neither common nor rare in Lundeyll. The founders were gnomish rebels "
           "using long voyages to escape the Empire. Correct the original account.")
ORIGINAL = "The first settlers fled their masters by sea."
SECOND = "Mirathorn celebrates the crossing."


@pytest.fixture
def campaign(application_state_dsn, tmp_path, monkeypatch):
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    world = "city-" + uuid4().hex

    def add(title, body, scope=world):
        doc = create_page_fixture(tmp_path, world_id=scope, campaign_id=scope, title=title,
            kind="worldbuilding_source", source_domain="worldbuilding", document_class="lore",
            authority_state="draft", visibility_state="internal")
        save_page(tmp_path, doc.document_id, body)
        return doc.document_id

    target = add("[Mirathorn](/build?documentId=22222222-2222-4222-8222-222222222222) "
                 "![Ships](dmb-media:private-cover)", ORIGINAL)
    add("Maelthor", "Only the open page.")
    add("Mirathorn", "Foreign material.", "other-" + uuid4().hex)
    recap = pages.create_page(world_id=world, title="Mirathorn", campaign_id=world,
        metadata=pages.PageMetadata(document_class="lore", recap_campaign_id=world, recap_session=1))
    save_page(tmp_path, str(recap.page.work_object_id), "Retelling of Mirathorn.")
    return SimpleNamespace(world=world, target=target, add=add, save=lambda body: save_page(tmp_path, target, body))


@pytest.mark.parametrize("case", ["direct", "title", "prose", "same_page", "competing", "mention", "split",
                                  "moved", "another", "no_access", "revoked", "dirty", "overflow", "narrowed",
                                  "formatted", "plain"])
def test_find_the_original_without_an_offer_or_focused_page(campaign, case):
    scope, doc = campaign.world, campaign.target
    message = "Correct the Mirathorn founding account. " + REQUEST if case == "direct" else REQUEST
    if case in ("competing", "prose"):
        campaign.add("Dates", SECOND)
    if case == "same_page":
        campaign.save(ORIGINAL + "\n\n" + SECOND)
    if case == "overflow":
        campaign.save("\n\n".join(f"Record {i}." for i in range(13)))
    if case == "dirty":
        current = pages.snapshot_page(doc, world_id=scope)
        pages.save_draft(doc, "Private notes", world_id=scope, expected_revision=current.page.object_revision,
                         expected_working_copy_revision=current.working_copy_revision)
    seen = []

    def authorize(world):
        assert world == scope
        if case == "no_access" or case == "revoked" and seen:
            raise PermissionError("Lost World")

    class Wire(httpx2.AsyncBaseTransport):
        async def handle_async_request(self, request):
            payload = json.loads(request.content)
            seen.append(payload)
            state = payload["state"]
            assert set(state) == {"completed_exchanges", "user_utterance", "passages"}
            assert state["user_utterance"] == message
            assert state["completed_exchanges"] == [
                {"earlier_request": user, "earlier_reply": reply} for user, reply in history
            ]
            assert not any(x in str(payload) for x in (scope, doc, "Retelling", "Foreign", "Only the open",
                                                      "Private notes"))
            assert "private-cover" not in str(payload) and "22222222" not in str(payload)
            options = state["passages"]
            expected_title = "Harbor origins" if case == "plain" else "Mirathorn"
            assert any(expected_title in item["title"] for item in options.values())
            statements = {ORIGINAL, SECOND} if case in ("prose", "competing", "same_page") else {ORIGINAL}
            assert {p["text"] for p in options.values()} == statements
            intended = next(key for key, p in options.items() if p["text"] == ORIGINAL)
            answers = {}
            for name, question in payload["questions"].items():
                selected = (intended if name == "intended_passage" else
                            "mention" if case == "mention" or name != intended and case != "competing" else "original")
                probabilities = {key: float(key == selected) for key in question["criteria"]}
                if case == "split":
                    probabilities = dict(original=0.45, mention=0.30, unclear=0.25)
                answers[name] = dict(type="choice", choice=selected, confidence=probabilities[selected],
                                     probabilities=probabilities)
            if case == "moved":
                campaign.save("Someone edited the account.")
            if case == "another":
                campaign.add("Mirathorn", "A second account.")
            return httpx2.Response(200, request=request, json=dict(model=payload["model"], answers=answers,
                usage={"input_tokens": 85, "output_tokens": 9}))

    history = [] if case == "direct" else [
        ("First request", "First reply"),
        ("x" * 1200 + "request tail", "y" * 1200 + "reply tail"),
        ("A city", "Which city?"),
        ("What do we know about Mirathorn's founding?", "History."),
    ]
    if case in ("formatted", "plain"):
        history.insert(0, (" ".join(f"term{i}" for i in range(1025)), "Earlier reply"))
        if case == "plain":
            doc = campaign.add("Harbor origins", ORIGINAL)
            history.append(("Use Harbor origins.", "Understood."))
    if case == "narrowed":
        # Overflow the initial term set. The latest plain title still resolves.
        history.insert(0, (" ".join(f"term{i}" for i in range(1025)), "Earlier reply"))
        message = "Correct Mirathorn. " + REQUEST
    dialogue = [dict(role=role, content=value) for user, reply in history
                for role, value in (("user", user), ("assistant", reply))]
    action = SimpleNamespace(renew=lambda: authorize(scope), transport=Wire(), calls=[], trace=None, observe=None)
    run = direct_passage.compare(action, world_id=scope, message=message,
                                 dialogue=dialogue, authorize=authorize)
    if case in ("no_access", "revoked"):
        with pytest.raises(PermissionError):
            asyncio.run(run)
        assert len(seen) == int(case == "revoked")
        return
    result = asyncio.run(run)
    if case in ("dirty", "overflow"):
        assert result == ("dirty" if case == "dirty" else "discovery_limit") and not seen
        return
    assert len(seen) == len(action.calls) == 1
    if case in ("moved", "another"):
        assert result == "stale"
    elif case == "mention":
        assert result == "discovery_required"
    elif case in ("competing", "split"):
        assert not result.selected
    else:
        assert str(result.selected.document_id) == doc
        assert result.selected in result.leads.passages
        assert result.leads.page_catalog_sha256


@pytest.mark.parametrize("stage", ["before", "after"])
def test_page_lock_bounds_both_snapshots(campaign, application_state_dsn, monkeypatch, stage):
    calls = []

    with psycopg.connect(application_state_dsn) as holder:
        holder.execute("SET LOCAL idle_in_transaction_session_timeout = '5s'")

        def block():
            holder.execute("LOCK TABLE content.page_metadata IN ACCESS EXCLUSIVE MODE")

        async def decide(action, request, project):
            calls.append(request)
            block()

        monkeypatch.setattr(direct_passage, "decide_arguments", decide)
        if stage == "before":
            block()
        result = asyncio.run(direct_passage.compare(None, world_id=campaign.world,
            message="Correct Mirathorn. " + REQUEST, dialogue=[], authorize=lambda world: None))
        assert result == "unavailable"
        assert len(calls) == int(stage == "after")
        assert holder.execute("SELECT 1").fetchone() == (1,)


@pytest.mark.parametrize("needle", ["Ships", "private-cover", "documentId", "22222222"])
def test_hidden_title_metadata_cannot_nominate_a_page(campaign, needle):
    assert direct_passage._snapshot(campaign.world, [needle]) == "discovery_required"


def test_matching_visible_titles_keep_distinct_page_identities(campaign):
    other = campaign.add("**Mirathorn**", SECOND)
    leads, _ = direct_passage._snapshot(campaign.world, ["Mirathorn"])
    assert {str(ref.document_id) for ref in leads.passages} == {campaign.target, other}
