"""Real APP card ownership and synthetic exact-revision producer."""

from hashlib import sha256
from uuid import uuid4

import pytest
from pydantic import ValidationError

from application_state.combat_encounters import scene_roster as roster
from application_state.content.service import commit_plan
from application_state.errors import ApplicationStateConflictError
from application_state.unit_of_work import unit_of_work
from tests.application_state.play_runtime_helpers import V2_SOURCE_MARKDOWN
from tests.test_combat_scene_templates import scene_case, read  # noqa: F401
from tests.test_statblock_saved_revisions import revision_case  # noqa: F401
from tests.test_world_mechanics_associations import prepared  # noqa: F401

WORLD = "elderwyld"


@pytest.fixture
def selected(scene_case, revision_case):  # noqa: F811
    p = scene_case
    s = revision_case
    s.request["definition"]["defenses"]["armor_classes"][0]["value"] = 20
    s.request["definition"]["vitality"]["hit_points"] = {
        "method": "fixed",
        "fixed_value": 28,
        "formula": None,
        "displayed_average": 28,
    }
    saved = s.client.post(s.url, json=s.request)
    assert saved.status_code == 200, saved.text
    quote = "Two stronger keepers"
    body = "🐉 " + quote + " stand guard. More might arrive.\n"
    markdown = V2_SOURCE_MARKDOWN.replace("### The Gate\n", "### The Gate\n\n" + body)
    markdown += "\n<!-- dmb-playable-element:v2 kind=scene id=scene:bridge -->\n### Bridge\n\n[Map](https://example.org/map)\n"
    p.obj, p.rev = commit_plan(
        str(p.obj.work_object_id),
        markdown,
        expected_world_id=WORLD,
        expected_revision=p.obj.object_revision,
    )
    p.body["pin"].update(
        work_revision_id=str(p.rev.work_revision_id),
        content_sha256=p.rev.content_sha256,
        revision_n=p.rev.revision_n,
    )
    p.selection = roster.PrepareSceneRosterRequest(
        operation_id=uuid4(),
        pin=p.body["pin"],
        body_sha256=sha256(body.encode()).hexdigest(),
        title="Guardians",
        expected=None,
        rows=[
            dict(
                draft_id=s.draft.draft_id,
                locator=saved.json()["result"],
                count=2,
                start=2,
                end=2 + len(quote),
                quote=quote,
            )
        ],
    )
    return p


def _origin(selected):
    from application_state.agent_conversation.types import DiscussionOriginWorkV1

    return DiscussionOriginWorkV1(
        work=dict(kind="plan", object_id=str(selected.obj.work_object_id),
                  expected_revision=selected.obj.object_revision, expected_revision_n=selected.rev.revision_n,
                  expected_content_sha256=selected.rev.content_sha256),
        playable_target=dict(schema="dmb_plan_playable_target_v1", id="scene:gate", kind="scene"),
    )


def _resolve(selected, monkeypatch, *, origin=None, world=WORLD, authorize=lambda world: None):
    import asyncio
    from types import SimpleNamespace
    from apps.live_control_server.services import conversation_roster as reader, roster_selection

    async def extract(action, state, *, validate, **kwargs):
        action.renew()
        assert state["creatures"] == {"creature_0": "Ironhide Brute"}
        quote = "Two Ironhide Brutes" if "Ironhide Brutes" in "".join(state["card_words"].values()) else "Two stronger keepers"
        assert "".join(state["card_words"].values()) == f"🐉 {quote} stand guard. More might arrive.\n"
        choices = ["creature_0"] if quote == "Two Ironhide Brutes" else []
        return validate({"rows": [dict(creatures=choices, count=2, first_word=2, last_word=4)]})[0]

    async def decide(action, request, project):
        action.renew()
        group, = request.state["proposed_roster"]
        return {"grounding": "supported", "group_0": "unique" if group["creatures"] else "missing"}

    monkeypatch.setattr(roster_selection, "resolve_arguments", extract)
    monkeypatch.setattr(roster_selection, "decide_arguments", decide)
    action = SimpleNamespace(calls=[], trace=None, observe=None, transport=None, renew=lambda: None)
    return asyncio.run(reader.select_card_roster(action, world_id=world,
        origin=origin or _origin(selected), operation_id=uuid4(), authorize=authorize))


def test_conversation_keeps_original_accepted_sheet_when_manual_revision_exists(
        selected, revision_case, monkeypatch):
    review = _resolve(selected, monkeypatch)
    gap, = review.gaps
    assert gap.reason == "missing" and not review.matches and read(selected).json() is None
    selected.obj, selected.rev = commit_plan(str(selected.obj.work_object_id),
        selected.rev.markdown.replace("### Bridge", "### The Gate\n\nEight unrelated guards.")
            .replace("Two stronger keepers", "Two Ironhide Brutes"),
        expected_world_id=WORLD, expected_revision=selected.obj.object_revision)
    command = _resolve(selected, monkeypatch)
    assert command.expected is None and command.title == "The Gate"
    assert command.pin.work_revision_id == selected.rev.work_revision_id
    assert command.pin.scene_id == "scene:gate"
    row, = command.rows
    assert row.quote == "Two Ironhide Brutes" and row.draft_id == selected.selection.rows[0].draft_id
    assert row.locator.model_dump(mode="json") == revision_case.request["base"]
    assert row.locator != selected.selection.rows[0].locator
    assert read(selected).json() is None
    result = prepare(command)
    assert result.outcome == "created" and result.roster_count == 2
    again = _resolve(selected, monkeypatch)
    assert again.operation_id != command.operation_id
    assert again.expected == roster.ExpectedEncounter(encounter_id=result.encounter_id, revision=result.revision)
    assert prepare(again).outcome == "reused"


def test_conversation_locked_encounter_does_not_start_selection(selected, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    import psycopg
    from apps.live_control_server.services import conversation_roster as reader

    monkeypatch.setattr(reader, "select_roster", lambda *a, **kw: pytest.fail("unexpected model selection"))
    # Release the blocking lock before joining the worker even if the timeout regresses.
    with ThreadPoolExecutor(max_workers=1) as worker:
        with unit_of_work() as owner:
            owner.execute("LOCK TABLE combat.scene_template IN ACCESS EXCLUSIVE MODE")
            lookup = worker.submit(_resolve, selected, monkeypatch)
            with pytest.raises(psycopg.errors.LockNotAvailable):
                lookup.result(timeout=4)
    assert read(selected).json() is None


def test_conversation_rejects_changed_card_and_world_before_mechanics(selected, monkeypatch):
    from apps.live_control_server.services import conversation_roster as reader
    monkeypatch.setattr(reader, "iter_saved_mechanics", lambda *a, **kw: pytest.fail("unbound source"))
    origin = _origin(selected)
    with pytest.raises(ApplicationStateConflictError):
        _resolve(selected, monkeypatch, world="other")
    with pytest.raises(ValueError):
        _resolve(selected, monkeypatch, origin=origin.model_copy(update={"playable_target": None}))
    commit_plan(str(selected.obj.work_object_id), selected.rev.markdown + "Later change.\n",
                expected_world_id=WORLD, expected_revision=selected.obj.object_revision)
    with pytest.raises(ApplicationStateConflictError):
        _resolve(selected, monkeypatch, origin=origin)


@pytest.mark.parametrize("stop", [1, 2, 3, 4, 5, 6])
def test_conversation_revocation_during_card_selection_returns_no_command(selected, monkeypatch, stop):
    calls = []
    def authorize(world):
        assert world == WORLD
        calls.append(world)
        if len(calls) == stop:
            raise PermissionError("revoked")

    with pytest.raises(PermissionError, match="revoked"):
        _resolve(selected, monkeypatch, authorize=authorize)
    assert len(calls) == stop
    assert read(selected).json() is None


def test_exact_card_and_saved_revision_without_writes(selected):
    req = selected.selection
    calls = []
    with roster.verified_sources(
        world_id=WORLD, request=req, authorize=lambda: calls.append(True)
    ) as rows:
        with unit_of_work(selected.dsn) as conn:
            roster.verify_card(conn, WORLD, req)
        (row,) = rows
        assert (row.name, row.count, row.ac, row.hp) == ("Stronger keeper", 2, 20, 28)
        assert row.snapshot.locator == req.rows[0].locator
    assert len(calls) == 2
    assert read(selected).json() is None


def test_wrong_card_or_source_cannot_substitute(selected):
    req = selected.selection
    row = req.rows[0]
    for changed in [
        dict(body_sha256="0" * 64),
        dict(pin=req.pin.model_copy(update=dict(work_revision_id=uuid4()))),
        dict(rows=(row.model_copy(update=dict(quote=row.quote.upper())),)),
    ]:
        with (
            pytest.raises(ApplicationStateConflictError),
            unit_of_work(selected.dsn) as conn,
        ):
            roster.verify_card(conn, WORLD, req.model_copy(update=changed))
    foreign = row.locator.model_copy(update=dict(statblock_id="sb_other"))
    wrong = req.model_copy(
        update=dict(rows=(row.model_copy(update=dict(locator=foreign)),))
    )
    with (
        pytest.raises(ApplicationStateConflictError),
        roster.verified_sources(world_id=WORLD, request=wrong, authorize=lambda: None),
    ):
        pytest.fail("foreign mechanics admitted")
    with (
        pytest.raises(PermissionError),
        roster.verified_sources(
            world_id=WORLD,
            request=req,
            authorize=lambda: (_ for _ in ()).throw(PermissionError()),
        ),
    ):
        pytest.fail("permission denial ignored")


def test_roster_rows_require_unique_sources_exact_spans_and_bounded_counts(selected):
    raw = selected.selection.model_dump()
    (row,) = raw["rows"]
    other = dict(row, locator=dict(row["locator"], statblock_id="sb_other"))
    for rows in (
        [],
        [row, dict(row, start=40, end=40 + len(row["quote"]))],
        [
            dict(row, count=60),
            dict(other, count=41, start=40, end=40 + len(row["quote"])),
        ],
        [row, other],
        [dict(row, count=True)],
        [dict(row, count=101)],
        [dict(row, start=1)],
        [dict(row, quote="")],
        [dict(row, ac=99)],
    ):
        with pytest.raises(ValidationError):
            roster.PrepareSceneRosterRequest.model_validate(dict(raw, rows=rows))
    del raw["expected"]
    with pytest.raises(ValidationError):
        roster.PrepareSceneRosterRequest.model_validate(raw)


def test_card_changed_after_roster_interpretation(selected):
    commit_plan(
        str(selected.obj.work_object_id),
        selected.rev.markdown.replace("Two stronger keepers", "Three stronger keepers"),
        expected_world_id=WORLD,
        expected_revision=selected.obj.object_revision,
    )
    with (
        pytest.raises(ApplicationStateConflictError),
        unit_of_work(selected.dsn) as conn,
    ):
        roster.verify_card(conn, WORLD, selected.selection)


def test_recheck_access_after_mechanics_read(selected):
    decisions = iter([True, False])

    def authorize():
        if not next(decisions):
            raise PermissionError("revoked")

    with (
        pytest.raises(PermissionError, match="revoked"),
        roster.verified_sources(
            world_id=WORLD, request=selected.selection, authorize=authorize
        ),
    ):
        pytest.fail("stale authority admitted")


def prepare(request):
    return roster.prepare_scene_roster(
        world_id=WORLD, request=request, authorize=lambda: None
    )


def followup(request, result, **changes):
    return request.model_copy(
        update=dict(
            operation_id=uuid4(),
            expected=roster.ExpectedEncounter(
                encounter_id=result.encounter_id, revision=result.revision
            ),
            **changes,
        )
    )


def test_create_repeat_and_revise_after_manual_edit(selected, monkeypatch):
    from application_state.combat_encounters.service import save_encounter
    from application_state.combat_encounters.types import SaveCombatEncounterRequest

    req = selected.selection
    first = prepare(req)
    assert (first.outcome, first.revision, first.roster_count) == ("created", 1, 2)
    assert prepare(req) == first
    again = prepare(followup(req, first))
    assert (again.outcome, again.revision) == ("reused", 1)
    view = read(selected).json()
    assert len(view["versions"]) == 1
    draft = view["encounter"]["draft"]
    assert draft["round"] == 1 and draft["active_turn_entity_id"] is None
    for actor in draft["entities"]:
        assert actor["init"] is None and actor["team"] == "enemy"
        assert (actor["ac"], actor["hp"], actor["max_hp"]) == (20, 28, 28)
        assert actor["mechanics_snapshot"]["locator"] == req.rows[0].locator.model_dump(
            mode="json"
        )
    draft["entities"][0].update(notes="Keep the key", hp=16)
    edited = save_encounter(
        world_id=WORLD,
        encounter_id=first.encounter_id,
        request=SaveCombatEncounterRequest(expected_revision=1, draft=draft),
    )
    with pytest.raises(ApplicationStateConflictError):
        prepare(followup(req, first))
    text = selected.rev.markdown.replace(
        "Two stronger keepers", "Three stronger keepers"
    )
    _, rev = commit_plan(
        str(selected.obj.work_object_id),
        text,
        expected_world_id=WORLD,
        expected_revision=selected.obj.object_revision,
    )
    pin = req.pin.model_copy(
        update=dict(
            work_revision_id=rev.work_revision_id,
            revision_n=rev.revision_n,
            content_sha256=rev.content_sha256,
        )
    )
    row = req.rows[0].model_copy(
        update=dict(count=3, quote="Three stronger keepers", end=req.rows[0].end + 2)
    )
    next_req = followup(
        req,
        edited,
        rows=(row,),
        pin=pin,
        body_sha256=sha256(roster.roster_body(text, pin.scene_id).encode()).hexdigest(),
    )
    from application_state.combat_encounters import scene_roster_store as store

    def unavailable(*args):
        raise RuntimeError("update receipt unavailable")

    with monkeypatch.context() as patch:
        patch.setattr(store, "_receipt", unavailable)
        with pytest.raises(RuntimeError, match="update receipt unavailable"):
            prepare(next_req)
    assert read(selected).json()["encounter"]["draft"] == draft
    updated = prepare(next_req)
    assert (
        updated.outcome == "updated"
        and updated.roster_count == 3
        and updated.revision == 3
    )
    assert (
        updated.binding == first.binding and updated.encounter_id == first.encounter_id
    )
    assert prepare(req) == first and prepare(next_req) == updated
    latest = read(selected).json()
    assert len(latest["versions"]) == 3
    assert latest["encounter"]["draft"]["entities"][:2] == draft["entities"]


def test_outer_turn_failure_rolls_back_roster_and_receipt(selected):
    from application_state.combat_encounters import scene_roster_store as store

    req = selected.selection
    with store.guarded_roster(world_id=WORLD, request=req, authorize=lambda: None):
        with pytest.raises(RuntimeError, match="turn failed"), unit_of_work(selected.dsn) as conn:
            result = store.prepare_in_transaction(conn, world_id=WORLD, request=req)
            assert result.roster_count == 2
            raise RuntimeError("turn failed")
    assert read(selected).json() is None
    with unit_of_work(selected.dsn) as conn:
        assert not conn.execute("SELECT 1 FROM combat.scene_roster_receipt WHERE operation_id=%s",
                                (req.operation_id,)).fetchone()
        with pytest.raises(ApplicationStateConflictError, match="guarded roster"):
            store.prepare_in_transaction(conn, world_id=WORLD, request=req)
    assert prepare(req).outcome == "created"


def test_reversed_scopes_cannot_commit_after_mechanics_unlock(selected):
    from application_state.combat_encounters import scene_roster_store as store

    req = selected.selection
    with pytest.raises(ApplicationStateConflictError, match="finish under"):
        with unit_of_work(selected.dsn) as conn:
            with store.guarded_roster(world_id=WORLD, request=req, authorize=lambda: None):
                store.prepare_in_transaction(conn, world_id=WORLD, request=req)
    assert conn.closed
    assert read(selected).json() is None


def test_turn_cannot_replace_guarded_selection_or_retain_revoked_access(selected):
    from application_state.combat_encounters import scene_roster_store as store

    allowed = True

    def authorize():
        if not allowed:
            raise PermissionError("revoked")

    req = selected.selection
    with (store.guarded_roster(world_id=WORLD, request=req, authorize=authorize),
          unit_of_work(selected.dsn) as conn):
        with pytest.raises(ApplicationStateConflictError, match="guarded roster"):
            store.prepare_in_transaction(conn, world_id=WORLD, request=req.model_copy(update={"title": "Other"}))
        allowed = False
        with pytest.raises(PermissionError, match="revoked"):
            store.prepare_in_transaction(conn, world_id=WORLD, request=req)
    assert read(selected).json() is None


def test_receipt_failure_rolls_back_entire_preparation(selected, monkeypatch):
    from application_state.combat_encounters import scene_roster_store as store

    def fail(*args):
        raise RuntimeError("missing receipt")

    with monkeypatch.context() as patch:
        patch.setattr(store, "_receipt", fail)
        with pytest.raises(RuntimeError, match="missing receipt"):
            prepare(selected.selection)
    assert read(selected).json() is None
    assert prepare(selected.selection).revision == 1


def test_conflicting_operation_and_unauthorized_replay(selected):
    req = selected.selection
    first = prepare(req)
    with pytest.raises(ApplicationStateConflictError, match="different request"):
        prepare(req.model_copy(update={"title": "Different"}))
    with pytest.raises(ApplicationStateConflictError, match="Card encounter changed"):
        prepare(req.model_copy(update={"operation_id": uuid4()}))

    def deny():
        raise PermissionError

    with pytest.raises(PermissionError):
        roster.prepare_scene_roster(world_id=WORLD, request=req, authorize=deny)
    assert prepare(req) == first


def test_concurrent_retry_creates_one_binding_and_version(selected):
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=2) as workers:
        a, b = workers.map(prepare, [selected.selection] * 2)
    assert a == b
    assert len(read(selected).json()["versions"]) == 1


def test_reductions_keep_edits_and_do_not_duplicate_names(selected):
    from application_state.combat_encounters import scene_roster_store as store
    from application_state.combat_encounters.types import CombatEncounterDraft

    req = selected.selection
    with roster.verified_sources(
        world_id=WORLD, request=req, authorize=lambda: None
    ) as rows:
        draft, generated = store._assemble(
            CombatEncounterDraft(title="Guard"), rows, {}
        )
        draft.entities[1].notes = "Keep the second"
        from dataclasses import replace

        one = [replace(rows[0], count=1)]
        reduced, kept = store._assemble(draft, one, generated)
        assert reduced.entities == [draft.entities[1]]
        restored, _ = store._assemble(reduced, rows, kept)
        assert len({a.name for a in restored.entities}) == 2
        draft.entities[0].notes = "Keep both"
        with pytest.raises(roster.EditedActorRemovalConflict, match="manually edited"):
            store._assemble(draft, one, generated)


def test_receipts_prevent_lossy_downgrade(selected):
    from importlib import import_module
    from sqlalchemy import create_engine
    from alembic.operations import Operations
    from alembic.migration import MigrationContext

    prepare(selected.selection)
    engine = create_engine(
        selected.dsn.replace("postgresql://", "postgresql+psycopg://")
    )
    try:
        with (
            engine.begin() as conn,
            Operations.context(MigrationContext.configure(conn)),
        ):
            with pytest.raises(
                RuntimeError, match="Cannot discard retained roster receipts"
            ):
                import_module(
                    "application_state.migrations.versions.20261219_0259_scene_roster"
                ).downgrade()
    finally:
        engine.dispose()


def test_manual_and_roster_operations_cannot_reuse_each_others_keys(selected):
    from application_state.combat_encounters import scene_templates
    from application_state.combat_encounters.scene_template_types import (
        CreateSceneTemplateRequest,
    )

    req = selected.selection
    first = prepare(req)
    second = followup(req, first)
    reused = prepare(second)
    assert reused.outcome == "reused"
    manual = CreateSceneTemplateRequest(
        operation_id=second.operation_id,
        pin=req.pin.model_copy(update={"scene_id": "scene:bridge"}),
        encounter={"title": "Bridge"},
    )
    for operation in (scene_templates.create, scene_templates.cancel):
        with pytest.raises(ApplicationStateConflictError, match="roster preparation"):
            operation(world_id=WORLD, request=manual)
    assert prepare(second) == reused
    for operation in (scene_templates.cancel, scene_templates.create):
        separate = manual.model_copy(update={"operation_id": uuid4()})
        operation(world_id=WORLD, request=separate)
        with pytest.raises(
            ApplicationStateConflictError, match="another encounter request"
        ):
            prepare(second.model_copy(update={"operation_id": separate.operation_id}))


def test_bath_house_saved_roster_journey(scene_case, tmp_path, monkeypatch):  # noqa: F811
    """Exercise the domain after interpretation, with an exact synthetic producer."""
    import json
    from tests.test_world_mechanics_associations import FIXTURES, accept_test_creature
    from tests.test_combat_scene_templates import create
    from apps.live_control_server.services import statblock_saved_revision as saved
    from application_state.combat_encounters import service
    from application_state.combat_encounters.types import (
        CreateCombatEncounterRequest,
        SaveCombatEncounterRequest,
    )

    p = scene_case
    stats = {"Burrower": (14, 22), "Stitch Golem": (17, 48), "Drain Stalker": (12, 9)}
    revisions = {}
    for number, (name, (ac, hp)) in enumerate(stats.items(), 10):
        definition = json.loads((FIXTURES / "create-request.json").read_text())[
            "definition"
        ]
        definition["identity"]["name"] = name
        definition["defenses"]["armor_classes"][0]["value"] = ac
        definition["vitality"]["hit_points"] = dict(
            method="fixed", fixed_value=hp, formula=None, displayed_average=hp
        )
        _, _, rev = accept_test_creature(tmp_path, definition, name=name, number=number)
        revisions[rev.statblock_id, rev.revision_id] = rev

    class Producer:
        def get_exact_revision(self, statblock_id, revision_id):
            return revisions[statblock_id, revision_id]

        def close(self):
            pass

    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(tmp_path))
    monkeypatch.setattr(saved, "build_statblock_v1_client", Producer)
    sources = {
        name: (draft, locator)
        for name, draft, locator in saved.iter_saved_mechanics(tmp_path, world_id=WORLD)
    }
    assert sources.keys() == stats.keys()

    def save_card(quantity, count, expected=None):
        phrases = ["Four Burrowers", "Two Stitch Golems", quantity + " Drain Stalkers"]
        body = f"{phrases[0]} drop from the rafters. {phrases[1]} guard the stairs and {phrases[2]} circle the pool. If the fight drags on, more might arrive. The house itself starts to shake.\n"
        markdown = V2_SOURCE_MARKDOWN.replace(
            "### The Gate\n", "### The Gate\n\n" + body
        )
        markdown += "\n<!-- dmb-playable-element:v2 kind=scene id=scene:bridge -->\n### The Gate\n\nOther foes.\n"
        p.obj, p.rev = commit_plan(
            str(p.obj.work_object_id),
            markdown,
            expected_world_id=WORLD,
            expected_revision=p.obj.object_revision,
        )
        pin = dict(
            p.body["pin"],
            work_revision_id=p.rev.work_revision_id,
            revision_n=p.rev.revision_n,
            content_sha256=p.rev.content_sha256,
        )
        rows = []
        for name, quote, n in zip(stats, phrases, [4, 2, count], strict=True):
            draft, locator = sources[name]
            start = body.index(quote)
            rows.append(
                dict(
                    draft_id=draft,
                    locator=locator,
                    count=n,
                    start=start,
                    end=start + len(quote),
                    quote=quote,
                )
            )
        return roster.PrepareSceneRosterRequest(
            operation_id=uuid4(),
            pin=pin,
            body_sha256=sha256(body.encode()).hexdigest(),
            expected=expected,
            title="Bath House",
            rows=rows,
        )

    req = save_card("a pair of", 2)
    sibling = create(
        p,
        dict(
            p.body, pin=dict(req.pin.model_dump(mode="json"), scene_id="scene:bridge")
        ),
    )
    assert sibling.status_code == 200, sibling.text
    other = sibling.json()["encounter"]
    other["draft"]["entities"] = [
        dict(id="guard", name="Gate guard", order=1, hp=12, max_hp=12)
    ]
    guard = service.save_encounter(
        world_id=WORLD,
        encounter_id=other["encounter_id"],
        request=SaveCombatEncounterRequest(expected_revision=1, draft=other["draft"]),
    )
    unrelated = service.create_encounter(
        world_id=WORLD, request=CreateCombatEncounterRequest(title="Elsewhere")
    )

    def tracker(key):
        return service.get_encounter(world_id=WORLD, encounter_id=key)

    def check(result, n):
        assert result.roster_count == 6 + n
        record = tracker(result.encounter_id)
        assert (
            record.model_dump(mode="json", by_alias=True) == read(p).json()["encounter"]
        )
        actors = record.draft.entities
        assert len(actors) == 6 + n
        by_name = {a.name: a for a in actors}
        for name, total in zip(stats, [4, 2, n], strict=True):
            for index in range(1, total + 1):
                actor = by_name[f"{name} {index}"]
                assert (actor.ac, actor.hp) == stats[name]
                assert actor.mechanics_snapshot.locator == sources[name][1]
                assert actor.team == "enemy" and actor.init is None
        sibling_view = p.client.get(
            f"{p.base}/{p.obj.work_object_id}/scenes/scene:bridge?world_id={WORLD}"
        )
        assert sibling_view.status_code == 200, sibling_view.text
        assert sibling_view.json()["encounter"] == guard.model_dump(
            mode="json", by_alias=True
        )
        assert tracker(guard.encounter_id) == guard
        assert tracker(unrelated.encounter_id) == unrelated
        return record

    first = prepare(req)
    original = check(first, 2)
    assert prepare(req) == first
    again = prepare(followup(req, first))
    assert again.outcome == "reused" and check(again, 2) == original
    draft = original.draft.model_dump(mode="json")
    draft["entities"][-1]["notes"] = "Holds the key"
    edited = service.save_encounter(
        world_id=WORLD,
        encounter_id=first.encounter_id,
        request=SaveCombatEncounterRequest(expected_revision=1, draft=draft),
    )
    final = prepare(
        save_card(
            "three",
            3,
            roster.ExpectedEncounter(
                encounter_id=edited.encounter_id, revision=edited.revision
            ),
        )
    )
    assert final.encounter_id == first.encounter_id
    updated = check(final, 3)
    assert updated.draft.entities[:8] == edited.draft.entities


def test_runtime_can_read_and_append_but_not_rewrite_receipts(selected):
    from pathlib import Path

    import psycopg

    grant = (
        Path(__file__).parents[2] / "deploy/production/grant-scene-roster-receipt.sql"
    ).read_text()
    result = prepare(selected.selection)
    with psycopg.connect(selected.dsn) as conn, conn.transaction(force_rollback=True):
        if not conn.execute(
            "SELECT 1 FROM pg_roles WHERE rolname='dmb_app_runtime'"
        ).fetchone():
            conn.execute("CREATE ROLE dmb_app_runtime")
        # This temporary role did not exist when 0262 installed the World
        # guard. Reproduce its grant and the existing reads used by 0268.
        conn.execute("GRANT USAGE ON SCHEMA combat, workspace TO dmb_app_runtime")
        conn.execute(
            "GRANT SELECT (world_id, encounter_id) ON combat.scene_template TO dmb_app_runtime"
        )
        conn.execute(
            "GRANT SELECT (world_id, request, cleaned_at, receipt, phase_xid) "
            "ON workspace.purge_operation TO dmb_app_runtime"
        )
        conn.execute(
            "GRANT EXECUTE ON FUNCTION workspace.check_world_write(text, boolean) "
            "TO dmb_app_runtime"
        )
        conn.execute("REVOKE ALL ON combat.scene_roster_receipt FROM dmb_app_runtime")
        with (
            pytest.raises(psycopg.errors.RaiseException, match="read and append"),
            conn.transaction(),
        ):
            conn.execute(
                "GRANT UPDATE (actors) ON combat.scene_roster_receipt TO dmb_app_runtime"
            )
            conn.execute(grant)
        with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
            conn.execute("SET LOCAL ROLE dmb_app_runtime")
            conn.execute("SELECT actors FROM combat.scene_roster_receipt")
        conn.execute(grant)
        conn.execute(grant)
        # A clean App restore does not provision cluster logins. pg_dump
        # includes policy role names even when ACLs are omitted.
        assert conn.execute("""
            SELECT count(*) FROM pg_policy
            WHERE polrelid='combat.scene_roster_receipt'::regclass
              AND polroles <> ARRAY[0::oid]
        """).fetchone() == (0,)
        conn.execute("SET LOCAL ROLE dmb_app_runtime")
        append = """
            INSERT INTO combat.scene_roster_receipt
                (operation_id, request_digest, encounter_id, revision, roster_count, outcome, actors)
            SELECT %s, request_digest, encounter_id, revision, roster_count, 'reused', actors
            FROM combat.scene_roster_receipt WHERE operation_id=%s
            RETURNING encounter_id, revision, roster_count
            """
        params = (uuid4(), selected.selection.operation_id)
        with psycopg.connect(selected.dsn) as claimant:
            claimant.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended('buddy-world:' || %s, 0))",
                (WORLD,),
            )
            with pytest.raises(psycopg.errors.LockNotAvailable), conn.transaction():
                conn.execute(append, params)
        inserted = conn.execute(append, params).fetchone()
        assert inserted == (result.encounter_id, result.revision, result.roster_count)
        assert conn.execute("DELETE FROM combat.scene_roster_receipt").rowcount == 0
        for statement in (
            "UPDATE combat.scene_roster_receipt SET actors=actors WHERE false",
            "TRUNCATE combat.scene_roster_receipt",
        ):
            with (
                pytest.raises(psycopg.errors.InsufficientPrivilege),
                conn.transaction(),
            ):
                conn.execute(statement)


@pytest.mark.parametrize(("target", "removed"), [(WORLD, 1), ("other", 0)])
def test_verified_world_cleanup_only_removes_its_receipts(scene_case, target, removed):  # noqa: F811
    from pathlib import Path

    import psycopg

    from tests.application_state.test_world_session_cleanup import _claim, _session_fixture

    _session_fixture(scene_case)
    with psycopg.connect(scene_case.dsn) as conn:
        conn.execute("""
            INSERT INTO combat.scene_roster_receipt
            SELECT gen_random_uuid(), 'sha256:'||repeat('c',64), encounter_id,
                   revision, 1, 'created', '{}'::jsonb FROM combat.scene_template_version
        """)
    _claim(scene_case.dsn, world=target)
    with psycopg.connect(scene_case.dsn) as conn, conn.transaction(force_rollback=True):
        if not conn.execute("SELECT 1 FROM pg_roles WHERE rolname='dmb_app_runtime'").fetchone():
            conn.execute("CREATE ROLE dmb_app_runtime")
        conn.execute("GRANT USAGE ON SCHEMA combat, workspace TO dmb_app_runtime")
        conn.execute("GRANT SELECT ON combat.scene_template, workspace.purge_operation TO dmb_app_runtime")
        conn.execute("GRANT EXECUTE ON FUNCTION workspace.check_world_write(text, boolean) TO dmb_app_runtime")
        conn.execute((Path(__file__).parents[2] / "deploy/production/grant-scene-roster-receipt.sql").read_text())
        conn.execute("SET LOCAL ROLE dmb_app_runtime")
        assert conn.execute("DELETE FROM combat.scene_roster_receipt").rowcount == 0
        conn.execute("RESET ROLE")
        conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now()")
        conn.execute("SET LOCAL ROLE dmb_app_runtime")
        assert conn.execute("DELETE FROM combat.scene_roster_receipt").rowcount == removed


def test_card_groups_without_space_use_distinct_saved_spans(selected, monkeypatch):
    import asyncio
    from types import SimpleNamespace
    from apps.live_control_server.services import conversation_roster, roster_selection

    selected.obj, selected.rev = commit_plan(str(selected.obj.work_object_id),
        selected.rev.markdown.replace("Two stronger keepers", "2 Ironhide Brutes,3 goblins"),
        expected_world_id=WORLD, expected_revision=selected.obj.object_revision)

    async def extract(action, state, *, validate, **kwargs):
        assert state["card_words"]["5"] == ","
        return validate({"rows": [
            dict(creatures=["creature_0"], count=2, first_word=2, last_word=4),
            dict(creatures=[], count=3, first_word=6, last_word=7),
        ]})[0]

    async def check(action, request, project):
        assert [row["quote"] for row in request.state["proposed_roster"]] == ["2 Ironhide Brutes", "3 goblins"]
        return dict(grounding="supported", group_0="unique", group_1="missing")

    monkeypatch.setattr(roster_selection, "resolve_arguments", extract)
    monkeypatch.setattr(roster_selection, "decide_arguments", check)
    action = SimpleNamespace(calls=[], trace=None, observe=None, transport=None, renew=lambda: None)
    review = asyncio.run(conversation_roster.select_card_roster(action, world_id=WORLD,
        origin=_origin(selected), operation_id=uuid4(), authorize=lambda world: None))
    row = review.matches[0].row
    assert row.quote == "2 Ironhide Brutes" and row.start == 2 and row.end == 19
    assert review.gaps[0].quote == "3 goblins" and read(selected).json() is None


def test_saved_lineup_reads_only_current_authorized_encounter(selected):
    from application_state.combat_encounters.roster_evidence import RosterTarget, read_saved_lineup
    from application_state.combat_encounters.service import save_encounter
    from application_state.combat_encounters.types import SaveCombatEncounterRequest

    request = selected.selection
    first = prepare(request)
    target = RosterTarget(world_id=WORLD, encounter=followup(request, first).expected,
                          card=request.pin)
    tracker = target.model_copy(update={"card": None})

    def fetch(pin, authorize=lambda world: None, world=WORLD):
        with unit_of_work(selected.dsn) as conn:
            return read_saved_lineup(conn, world_id=world, target=pin, authorize=authorize)

    before = read(selected).json()
    for pin in (target, tracker):
        saved = fetch(pin)
        assert saved.target == pin
        assert saved.names == ("Stronger keeper 1", "Stronger keeper 2")
        assert set(saved.model_dump()) == {"target", "names", "title"}
        with pytest.raises(ApplicationStateConflictError, match="access"):
            fetch(pin, world="elsewhere")
        permissions = iter([None, False])
        with pytest.raises(ApplicationStateConflictError, match="access"):
            fetch(pin, authorize=lambda world: next(permissions))
    with pytest.raises(ApplicationStateConflictError, match="on this card"):
        fetch(target.model_copy(update={"card": request.pin.model_copy(update={"scene_id": "scene:other"})}))
    with pytest.raises(ApplicationStateConflictError, match="Adventure changed"):
        fetch(target.model_copy(update={"card": request.pin.model_copy(update={"work_revision_id": uuid4()})}))
    with pytest.raises(ApplicationStateConflictError, match="saved encounter"):
        fetch(target.model_copy(update={"encounter": target.encounter.model_copy(update={"encounter_id": uuid4()})}))
    assert read(selected).json() == before
    draft = before["encounter"]["draft"]
    draft["entities"][0].update(name="First watch", notes="Private note")
    edited = save_encounter(world_id=WORLD, encounter_id=first.encounter_id,
        request=SaveCombatEncounterRequest(expected_revision=1, draft=draft))
    for pin in (target, tracker):
        with pytest.raises(ApplicationStateConflictError, match="changed"):
            fetch(pin)
        new = pin.model_copy(update={"encounter": pin.encounter.model_copy(update={"revision": edited.revision})})
        saved = fetch(new)
        assert saved.names == ("First watch", "Stronger keeper 2")
        assert "Private note" not in saved.model_dump_json()

    current = target.encounter.model_copy(update={"revision": edited.revision})
    commit_plan(str(selected.obj.work_object_id), selected.rev.markdown + "Later change.\n",
                expected_world_id=WORLD, expected_revision=selected.obj.object_revision)
    with pytest.raises(ApplicationStateConflictError, match="playable revision mismatch"):
        fetch(target.model_copy(update={"encounter": current}))
    assert fetch(tracker.model_copy(update={"encounter": current})).names == saved.names


def test_saved_lineup_rejects_session_owned_encounter(scene_case):
    from application_state.combat_encounters.roster_evidence import RosterTarget, read_saved_lineup
    from application_state.play.session_encounters import materialize_encounter
    from tests.application_state.test_run_scene_encounters_postgres import materialization_case

    run_id, request, _ = materialization_case(scene_case)
    fight = materialize_encounter(world_id=WORLD, run_id=run_id,
                                  scene_id="scene:gate", request=request)["encounter"]
    pin = RosterTarget(world_id=WORLD, encounter=roster.ExpectedEncounter(
        encounter_id=fight.encounter_id, revision=fight.revision))
    with unit_of_work(scene_case.dsn) as conn:
        with pytest.raises(ApplicationStateConflictError, match="owning session"):
            read_saved_lineup(conn, world_id=WORLD, target=pin, authorize=lambda world: None)


def test_saved_lineup_answer_pins_original_adventure_revision(selected):
    from application_state.agent_conversation.inventory_answer import read_lineup
    from tests.test_saved_lineup_origin import payload, submitted

    first = prepare(selected.selection)
    body = payload("plan")
    body["owner_scope"]["world_id"] = body["graph_request"]["world_id"] = WORLD
    body["saved_lineup"] = followup(selected.selection, first).expected.model_dump(mode="json")
    body["origin_work"] = dict(_origin(selected).model_dump(mode="json", by_alias=True), scene_saved=True)
    intent = submitted(body)

    def lookup():
        with unit_of_work(selected.dsn) as conn:
            return read_lineup(conn, intent, lambda world: world == WORLD)

    assert lookup().names == ("Stronger keeper 1", "Stronger keeper 2")
    commit_plan(str(selected.obj.work_object_id), selected.rev.markdown + "New plans.\n",
                expected_world_id=WORLD, expected_revision=selected.obj.object_revision)
    with pytest.raises(ApplicationStateConflictError):
        lookup()
