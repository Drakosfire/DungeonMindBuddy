from uuid import uuid4

import pytest
from pydantic import ValidationError

from application_state.errors import (
    ApplicationStateConflictError,
    ApplicationStateValidationError,
)
from application_state.player_sheets import Scope, Sheet, append, history, source


def test_equipment_reader_preserves_revisions_without_enabling_writes(application_state_dsn, monkeypatch):
    from contextlib import nullcontext
    from types import SimpleNamespace
    import json
    from apps.live_control_server.routes import players

    scope = Scope(world_id="test", native_world_id="one")
    plain = dict(name="Scout", level=4, extraction="manual")
    record = dict(program="a"*64, picks=dict(crew=["compass"]))
    observed = dict(plain, equipment_choices=record)
    monkeypatch.setattr(players, "authorized", lambda *_: nullcontext((SimpleNamespace(subject="gm"), scope, 1)))
    monkeypatch.setattr(players.store, "reserve", lambda *_: pytest.fail("Unexpected write"))
    def refused(sheet, expected):
        body = dict(native_world_id="one", binding_version=1, graph_revision="r",
                    operation_id=str(uuid4()), expected=expected, pc_id="pc1", sheet=sheet)
        with pytest.raises(players.HTTPException) as held:
            players.save(None, "test", json.dumps(body).encode()+b"\n%PDF-test", True)
        assert held.value.status_code == 409 and "read-only" in held.value.detail
    refused(observed, 0)
    for index, data in enumerate([plain, observed]):
        append(scope, pc_id="pc1", expected=index, operation_id=uuid4(),
               sheet=Sheet(**data), pdf=b"%PDF-test")
    refused(plain, 2)
    latest, original = history(scope, "pc1")
    assert history(scope) == [latest]
    assert latest.sheet.model_dump()["equipment_choices"] == record
    assert "equipment_choices" not in original.sheet.model_dump()


def test_private_revision_lineage(application_state_dsn):
    scope = Scope(world_id="test", native_world_id="one")
    sheet = Sheet(name="Scout", level=4, extraction="widgets", current_hp=0)
    request = dict(
        pc_id="pc1", expected=0, operation_id=uuid4(), sheet=sheet, pdf=b"%PDF-first"
    )
    first = append(scope, **request)
    assert first.sheet.current_hp == 0 and first.sheet.max_hp is None
    correction = append(
        scope,
        **(
            request
            | dict(
                expected=1,
                operation_id=uuid4(),
                sheet=sheet.model_copy(update={"max_hp": 31}),
            )
        ),
    )
    latest = append(
        scope,
        **(
            request
            | dict(
                expected=2,
                operation_id=uuid4(),
                pdf=b"%PDF-next",
                sheet=sheet.model_copy(update={"level": 5, "max_hp": 39}),
            )
        ),
    )
    assert history(scope) == [latest]
    assert history(scope, "pc1") == [latest, correction, first]
    assert append(scope, **request) == first
    assert source(scope, "pc1", 1) == source(scope, "pc1", 2) == request["pdf"]
    assert source(scope, "pc1", 3) == b"%PDF-next"
    assert source(scope, "pc2", 1) is None
    for other in [
        Scope(world_id="other", native_world_id="one"),
        Scope(world_id="test", native_world_id="two"),
    ]:
        assert history(other) == [] and source(other, "pc1", 1) is None
    for changed in [
        dict(operation_id=uuid4()),
        dict(pdf=b"%PDF-other"),
        dict(sheet=correction.sheet),
        dict(pc_id="pc2"),
    ]:
        with pytest.raises(ApplicationStateConflictError):
            append(scope, **(request | changed))
    with pytest.raises(ApplicationStateValidationError):
        append(scope, **(request | dict(pdf=b"invalid")))
    assert history(scope) == [latest]


@pytest.mark.parametrize(
    "override",
    [
        {"name": " "},
        {"level": 0},
        {"current_hp": False},
        {"abilities": {"foo": 10}},
        {"extra": "unknown"},
    ],
)
def test_closed_snapshot(override):
    with pytest.raises(ValidationError):
        Sheet.model_validate(
            dict(name="Scout", level=4, extraction="manual") | override
        )


def test_two_writers_cannot_fork_history(application_state_dsn):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    scope = Scope(world_id="test", native_world_id="one")
    ready = Barrier(2, timeout=10)

    def save(hp):
        ready.wait()
        try:
            return append(
                scope, pc_id="pc1", expected=0, operation_id=uuid4(),
                sheet=Sheet(name="Scout", level=1, extraction="manual", max_hp=hp),
                pdf=b"%PDF-example",
            )
        except ApplicationStateConflictError:
            return None

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(save, [10, 11]))
    assert results.count(None) == 1
    assert history(scope, "pc1") == [result for result in results if result]


def test_reservation_precedes_graph_dispatch(application_state_dsn):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from application_state.player_sheets import reserve

    scope = Scope(world_id="test", native_world_id="one")
    key = uuid4()
    ready = Barrier(2, timeout=10)

    def attempt(digest):
        ready.wait()
        try:
            with reserve(scope, key, digest):
                return digest
        except ApplicationStateConflictError:
            return None

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(attempt, ["create", "link"]))
    assert results.count(None) == 1
    with reserve(scope, key, next(result for result in results if result)):
        pass


def test_player_runtime_grants(application_state_dsn, application_state_database):
    import psycopg
    from psycopg import sql
    from application_state.cli import upgrade_to_head
    from tests.application_state.database_fixture import empty_app_state

    with psycopg.connect(application_state_dsn) as conn:
        if not conn.execute("SELECT 1 FROM pg_roles WHERE rolname='dmb_app_runtime'").fetchone():
            pytest.skip("Isolated database does not provision the hosted App role")

    # The pristine fixture is restored without ACLs. Exercise the real migration.
    with empty_app_state(application_state_database) as dsn:
        upgrade_to_head(dsn=dsn)
        with psycopg.connect(dsn) as conn:
            conn.execute("SET LOCAL ROLE dmb_app_runtime")
            for table in ("player_sheet_source", "player_sheet_save", "player_sheet_revision", "character_draft", "character_decision"):
                name = sql.Identifier("public", table)
                conn.execute(sql.SQL("INSERT INTO {} SELECT * FROM {} WHERE false").format(name, name))
                for denied in ("DELETE FROM {} WHERE false", "UPDATE {} SET world_id=world_id WHERE false"):
                    with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
                        conn.execute(sql.SQL(denied).format(name))


def test_level_free_history_and_mixed_roster(application_state_dsn):
    scope = Scope(world_id="pilot-test", native_world_id="one")
    for pc, level in (("Scout", 4), ("Pilot", None)):
        append(scope, pc_id=pc, expected=0, operation_id=uuid4(),
               sheet=Sheet(name=pc, level=level, extraction="manual"), pdf=b"%PDF-test")
    assert {row.pc_id: row.sheet.level for row in history(scope)} == {
        "Scout": 4, "Pilot": None,
    }
    assert history(scope, "Pilot")[0].sheet.level is None


def _character(conn, scope, owner):
    conn.execute("""INSERT INTO public.character_draft
        (world_id,native_world_id,pc_id,revision,owner_id,base,original)
        VALUES (%s,%s,'scout',1,%s,'base','{}')""", (*scope.params(), owner))
    conn.execute("""INSERT INTO public.character_decision
        (world_id,native_world_id,pc_id,revision,owner_id,base,sequence,version,operation_id,decision)
        VALUES (%s,%s,'scout',1,%s,'base',1,'version',gen_random_uuid(),'{}')""", (*scope.params(), owner))


def _sheet(scope):
    return append(scope, pc_id="scout", expected=0, operation_id=uuid4(),
                  sheet=Sheet(name="Scout", level=4, extraction="widgets"), pdf=b"%PDF-same")


def _player_world():
    from application_state.world_catalog import service
    from tests.application_state.test_world_catalog_postgres import _catalog

    world = _catalog().records[-1].model_copy(update={"access_grants": [], "owner_subject": "owner"})
    service.save_world(world, expected_revision=0)
    return Scope(world_id="reviewed", native_world_id="native:reviewed")


def test_world_player_cleanup_keeps_identical_pdf_and_rolls_back(application_state_dsn):
    import psycopg
    from application_state.player_sheets import reserve
    from tests.application_state.test_world_saved_work_cleanup import _receipt, _guard

    scope = _player_world()
    other = Scope(world_id="other", native_world_id="native:other")
    old = Scope(world_id="reviewed", native_world_id="native:previous")
    for target in (scope, other, old):
        _sheet(target)
        with psycopg.connect(application_state_dsn) as conn:
            _character(conn, target, "hosted_dms:owner")
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("""INSERT INTO public.player_inventory_observation
            (world_id,native_world_id,pc_id,binding_version,campaign,version,operation_id,sheet_revision,graph_revision,payload)
            VALUES (%s,%s,'scout',1,'',1,gen_random_uuid(),1,'r','{}')""",scope.params())
    key = uuid4()
    from tests.application_state.test_purge_journal import _insert
    with reserve(scope, key, "a"*64), psycopg.connect(application_state_dsn, autocommit=True) as peer:
        assert peer.execute("SELECT operation_id FROM public.player_sheet_save").fetchone() == (key,)
        with pytest.raises(psycopg.errors.LockNotAvailable, match="concurrent writer"):
            _insert(peer, "reviewed", "native:reviewed", target_kind="world")
    operation = _receipt(application_state_dsn)
    with pytest.raises(ApplicationStateConflictError, match="being removed"):
        with reserve(scope, key, "a"*64):
            pytest.fail("late dispatch")
    with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
        _sheet(Scope(world_id="reviewed", native_world_id="native:late"))
    mark = "UPDATE workspace.purge_operation SET cleaned_at=now() WHERE operation_id=%s"
    with _guard() as (conn, _):
        with conn.transaction(force_rollback=True):
            conn.execute(mark, (operation,))
            assert conn.execute("SELECT world_id FROM public.player_sheet_source").fetchall() == [("other",)]
            assert conn.execute("SELECT count(*) FROM public.player_inventory_observation").fetchone() == (0,)
        assert conn.execute("SELECT count(*) FROM public.player_inventory_observation").fetchone() == (1,)
        assert conn.execute("SELECT count(*) FROM public.character_decision").fetchone() == (3,)
        conn.execute(mark, (operation,))
    with psycopg.connect(application_state_dsn) as conn:
        for table in ("character_decision", "character_draft", "player_sheet_revision", "player_sheet_source"):
            assert conn.execute(f"SELECT world_id FROM public.{table}").fetchall() == [("other",)]
        assert conn.execute("SELECT count(*) FROM public.player_sheet_save").fetchone() == (0,)
    assert source(other, "scout", 1) == b"%PDF-same"


def test_foreign_character_blocks_preview_and_claim(application_state_dsn):
    import psycopg
    from application_state.world_catalog.purge_content import world_content_stamp
    from tests.application_state.test_world_saved_work_cleanup import _receipt, _guard

    scope = _player_world()
    _sheet(scope)
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("REVOKE EXECUTE ON FUNCTION workspace.private_conversation_stamp(text,text,text) FROM PUBLIC")
        conn.execute("REVOKE EXECUTE ON FUNCTION workspace.guest_graph_blocked(text,text,text) FROM PUBLIC")
        _character(conn, scope, "hosted_dms:another")
    with _guard() as (conn, binding):
        with pytest.raises(ApplicationStateConflictError, match="another owner"):
            world_content_stamp(conn, binding)
    with pytest.raises(psycopg.errors.CheckViolation, match="another owner"):
        _receipt(application_state_dsn)
    assert source(scope, "scout", 1) == b"%PDF-same"


def test_player_cleanup_uses_only_journal_permissions(application_state_dsn):
    import psycopg
    from psycopg import sql
    from tests.application_state.test_world_saved_work_cleanup import _receipt, _guard

    scope = _player_world()
    _sheet(scope)
    operation = _receipt(application_state_dsn)
    role = sql.Identifier("player_cleanup_" + uuid4().hex)
    with _guard() as (conn, _):
        with conn.transaction(force_rollback=True):
            conn.execute(sql.SQL("CREATE ROLE {} NOLOGIN").format(role))
            conn.execute(sql.SQL("GRANT USAGE ON SCHEMA workspace,public TO {}").format(role))
            conn.execute(sql.SQL("GRANT SELECT,UPDATE(cleaned_at) ON workspace.purge_operation TO {}").format(role))
            conn.execute(sql.SQL("SET LOCAL ROLE {}").format(role))
            with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
                conn.execute("DELETE FROM public.player_sheet_source")
            conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now() WHERE operation_id=%s", (operation,))
            conn.execute("RESET ROLE")
            assert conn.execute("SELECT count(*) FROM public.player_sheet_source").fetchone() == (0,)
    assert source(scope, "scout", 1) == b"%PDF-same"


@pytest.mark.parametrize("change", [
    "UPDATE workspace.managed_world SET owner_subject='another' WHERE world_id='reviewed'",
    "UPDATE workspace.world_native_binding SET native_world_id='native:other' WHERE world_id='reviewed'",
])
def test_player_cleanup_rechecks_authority(application_state_dsn, change):
    import psycopg
    from tests.application_state.test_world_saved_work_cleanup import _receipt

    scope = _player_world()
    _sheet(scope)
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        # A stale operation predating catalog protection still cannot finish.
        assert conn.execute(change).rowcount == 1
        operation = _receipt(application_state_dsn)
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
            conn.execute(change)
        with pytest.raises(psycopg.errors.CheckViolation, match="binding changed"):
            conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now() WHERE operation_id=%s", (operation,))
        assert conn.execute("SELECT cleaned_at FROM workspace.purge_operation").fetchone() == (None,)
    assert source(scope, "scout", 1) == b"%PDF-same"

def test_class_choice_revisions(application_state_dsn, monkeypatch):
    import os
    import json
    from contextlib import nullcontext
    from types import SimpleNamespace
    from apps.live_control_server.routes import players

    import shutil

    worker = os.environ.get("BUDDY_ATTACK_WORKER") or shutil.which("buddy-attacks")
    if not worker:
        pytest.skip("installed release")
    monkeypatch.setenv("BUDDY_ATTACK_WORKER", worker)
    scope = Scope(world_id="test", native_world_id="one")
    owner = SimpleNamespace(subject="example")
    monkeypatch.setattr(
        players, "authorized", lambda *_: nullcontext((owner, scope, 1))
    )
    monkeypatch.setattr(players, "check", lambda *_: None)
    monkeypatch.setattr(players, "validate_pdf", lambda *_: None)
    monkeypatch.setattr(
        players, "catalog", lambda *_: {"characters": [{"id": "pilot"}]}
    )

    def save(request):
        return players.save(
            None, "test", json.dumps(request).encode() + b"\n%PDF-test", True
        )

    sheet = dict(
        name="Example",
        level=6,
        classes="Fighter 3 / Wizard 3",
        extraction="manual",
        abilities={"con": 14},
    )
    request = dict(
        native_world_id="one",
        binding_version=1,
        graph_revision="r",
        operation_id=str(uuid4()),
        expected=0,
        pc_id="pilot",
        sheet=sheet,
    )
    original = save(request)
    changed = dict(
        sheet,
        starting_class="wizard",
        subclasses={"wizard": "evoker", "fighter": "champion"},
    )
    next_request = dict(request, operation_id=str(uuid4()), expected=1, sheet=changed)
    current = save(next_request)
    assert (
        current.revision == 2
        and save(next_request) == current
        and save(request) == original
    )
    with pytest.raises(ApplicationStateConflictError):
        save(dict(next_request, sheet=dict(changed, starting_class="fighter")))
    assert history(scope, "pilot") == [current, original]
    now, then = players.compare_progression(history(scope, "pilot"))
    assert now["progression"]["growth"]["base"] == 44
    assert then["progression"]["growth"]["hold"] == "initial_source"
    for k in ("wizard", "fighter"):
        assert now["progression"]["milestones"][k]["selected"]
        assert then["progression"]["milestones"][k]["pending"]

    path = dict(order=["wizard", "fighter"] * 3)
    with pytest.raises(players.HTTPException) as mismatch:
        save(dict(request, expected=2, operation_id=str(uuid4()),
                  sheet=dict(changed, starting_class="fighter", class_path=path)))
    assert mismatch.value.status_code == 422
    assert history(scope, "pilot") == [current, original]
    previous = [current, original]
    for version, score in enumerate([None, 12, 13], 3):
        obs = [] if score is None else [dict(rank=2, scores={"int": score, "dex": 13})]
        update = dict(request, expected=version-1, operation_id=str(uuid4()),
                      sheet=dict(changed, class_path=dict(path, observations=obs)))
        revision = save(update)
        assert save(update) == revision and revision.revision == version
        previous.insert(0, revision)
    snapshots = history(scope, "pilot")
    assert snapshots == previous
    views = players.compare_progression(snapshots)
    assert [v["progression"]["class_path"]["entries"][0]["met"]
            for v in views[:3]] == [True, False, None]
    assert all("class_path" not in v["progression"] for v in views[3:])
    assert all(v["progression"]["growth"]["base"] == 44 for v in views[:4])
    assert save(request) == original

    mixed = dict(changed, species="Gnome",background="Criminal",class_path=path)
    from application_state.player_sheets import Sheet
    initial = players.elective_choices.begin(Sheet(**mixed), None)
    choices = dict(**initial["identity"], choices=[dict(
        source="fighter_fighting_style", rank=2, choice="feat_archery")])
    payload = dict(request, expected=5, operation_id=str(uuid4()),
                   sheet=dict(mixed, elective_choices=choices))
    selected = save(payload)
    assert save(payload)==selected and selected.revision==6
    stale = dict(payload,expected=6,operation_id=str(uuid4()),sheet=dict(
        payload["sheet"],class_path=dict(order=["wizard"]*3+["fighter"]*3)))
    with pytest.raises(players.HTTPException) as invalid:
        save(stale)
    assert invalid.value.status_code==422
    fresh = dict(stale, sheet=dict(stale["sheet"], elective_choices=dict(
        choices,choices=[dict(source="fighter_fighting_style",rank=4,choice="feat_defense")])))
    corrected=save(fresh)
    assert corrected.revision==7 and save(fresh)==corrected
    revisions=history(scope,"pilot")
    assert revisions==[corrected,selected,*previous]
    views=players.compare_progression(revisions)
    assert [(v["progression"]["feats"][-1]["rank"],v["progression"]["feats"][-1]["label"])
            for v in views[:2]]==[(4,"Defense"),(2,"Archery")]
    assert all("feats" not in v["progression"] for v in views[2:])

    # Earned comparisons and an observed roll belong to this revision.
    assignment=dict(program="4b2f46aa7e9de9463e34b7be0a52e77bf93f0fd06b44823206976fb56e660a90",
        method="array",domain="background_criminal",
        base=dict(strength=12,dexterity=8,constitution=15,intelligence=14,wisdom=10,charisma=13),
        delta=dict(strength=0,dexterity=0,constitution=2,intelligence=1,wisdom=0,charisma=0))
    earned=dict(fresh["sheet"],starting_scores=assignment)
    ident=players.elective_choices.begin(Sheet(**{**earned,"elective_choices":None}),None)["identity"]
    def revision(roll):
        record=dict(**ident,choices=earned["elective_choices"]["choices"],gains=["fixed",roll,10,1,1])
        return dict(fresh,expected=7,operation_id=str(uuid4()),sheet=dict(earned,elective_choices=record))
    with pytest.raises(players.HTTPException) as wrong_die:
        save(revision(7))
    assert wrong_die.value.status_code==422
    trial=revision(6)
    saved=save(trial)
    assert saved.revision==8 and save(trial)==saved
    views=players.compare_progression(history(scope,"pilot"))
    assert len(views)==8 and all("advancement" not in v["progression"] for v in views[1:])
    latest=views[0]["progression"]
    assert latest["advancement"]["growth"]["pools"]=={"6":3,"10":3}
    assert latest["advancement"]["entries"][0]["met"] is False
    assert latest["class_path"]["entries"][0]["met"] is None

    # Only decisions are stored. A fixed tool is restored by the worker on replay.
    from apps.live_control_server.services import training_grants
    joining=dict(sheet,level=3,classes="Wizard 2 / Rogue 1",starting_class="wizard",
        class_path=dict(order=["wizard","rogue","wizard"]),species="Gnome",background="Sage",
        abilities=dict(str=8,dex=14,con=13,int=15,wis=12,cha=10))
    menu=training_grants.menu(Sheet(**joining))
    picks=dict(program=menu["program"],owner=menu["owner"],domain=menu["domain"],
        selected=["skill_arcana","skill_insight"],grants=dict(program=menu["grants"],awards=[
            dict(source="rogue_multiclass/skill",rank=2,witness="",selected=["skill_stealth"]),
            dict(source="rogue_expertise",rank=2,witness="",selected=["skill_stealth","skill_insight"]),
            dict(source="wizard_scholar",rank=3,witness="",selected=["skill_arcana"])]))
    write=dict(request,expected=8,operation_id=str(uuid4()),sheet=dict(joining,starting_skills=picks))
    saved=save(write)
    assert saved.revision==9 and save(write)==saved
    moved=dict(request,expected=9,operation_id=str(uuid4()),sheet=dict(
        write["sheet"],class_path=dict(order=["wizard","wizard","rogue"])))
    with pytest.raises(players.HTTPException) as rejected:
        save(moved)
    assert rejected.value.status_code==422
    pages=players.compare_progression(history(scope,"pilot"))
    assert len(pages)==9 and "training_awards" not in pages[1]["progression"]
    assert pages[0]["progression"]["training_awards"][1]["items"]==["Thieves' Tools"]
    assert pages[0]["progression"]["core_skills"]["Stealth"]["value"]==6

    # Both classes can use the same label. An upgrade follows the exact observed source.
    from apps.live_control_server.services.feature_choices import PROGRAM

    def feature_write(expected, classes, picks):
        return dict(request, expected=expected, operation_id=str(uuid4()), sheet=dict(
            sheet, level=14, classes=classes, feature_choices=dict(program=PROGRAM, picks=picks)))

    one = {"cleric_blessed_strikes": ["cleric_potent_spellcasting"]}
    both = dict(one, druid_elemental_fury=["druid_potent_spellcasting"])
    start = feature_write(9, "Druid 7 / Cleric 7", both)
    pair = save(start)
    assert save(start) == pair and pair.revision == 10
    with pytest.raises(players.HTTPException) as stale:
        save(feature_write(10, "Cleric 14", both))
    assert stale.value.status_code == 422
    correction = feature_write(10, "Cleric 14", one)
    single = save(correction)
    assert save(correction) == single and single.revision == 11
    pages = players.compare_progression(history(scope, "pilot"))
    assert len(pages) == 11
    assert [p["sheet"]["feature_choices"]["picks"] for p in pages[:2]] == [one, both]
    assert all("feature_choices" not in p["sheet"] for p in pages[2:])
    def improvements(page):
        return [e["improvements"] for row in page["progression"]["milestones"].values()
                for e in row["entries"] if "improvements" in e]
    assert improvements(pages[0]) == [["Potent Spellcasting"]]
    assert improvements(pages[1]) == []


def test_starting_score_revisions(application_state_dsn, monkeypatch):
    import os
    import json
    from contextlib import nullcontext
    from types import SimpleNamespace
    from apps.live_control_server.routes import players

    import shutil

    worker = os.environ.get("BUDDY_ATTACK_WORKER") or shutil.which("buddy-attacks")
    if not worker:
        pytest.skip("installed release")
    monkeypatch.setenv("BUDDY_ATTACK_WORKER", worker)
    scope = Scope(world_id="test", native_world_id="one")
    owner = SimpleNamespace(subject="example")
    monkeypatch.setattr(
        players, "authorized", lambda *_: nullcontext((owner, scope, 1))
    )
    monkeypatch.setattr(players, "check", lambda *_: None)
    monkeypatch.setattr(players, "validate_pdf", lambda *_: None)
    monkeypatch.setattr(
        players, "catalog", lambda *_: {"characters": [{"id": "pilot"}]}
    )

    def save(request):
        return players.save(
            None, "test", json.dumps(request).encode() + b"\n%PDF-test", True
        )

    from apps.live_control_server.services.starting_scores import options, construct
    from application_state.player_sheets import StartingScores

    profile = options()

    def revision(order, expected):
        assignment = StartingScores(
            program=profile["program"],
            method="array",
            domain="background_acolyte",
            delta=profile["domains"]["background_acolyte"]["adjustments"][order],
            base=dict(zip(profile["axes"], [8, 14, 13, 15, 12, 10], strict=True)),
        )
        sheet = construct(assignment)
        del sheet["remaining"]
        sheet.update(
            name="Pilot",
            level=1,
            classes="Wizard 1",
            extraction="manual",
            starting_scores=assignment.model_dump(mode="json"),
        )
        return dict(
            native_world_id="one",
            binding_version=1,
            graph_revision="r",
            pc_id="pilot",
            operation_id=str(uuid4()),
            expected=expected,
            sheet=sheet,
        )

    first, second = revision(0, 0), revision(1, 1)
    before = save(first)
    after = save(second)
    assert save(first) == before and save(second) == after
    assert history(scope, "pilot") == [after, before]
    assert after.sheet.starting_scores != before.sheet.starting_scores
    with pytest.raises(ApplicationStateConflictError):
        save(dict(second, sheet=first["sheet"]))

    from apps.live_control_server.services.starting_skills import options as training

    menu = training("Wizard 1", 1, "Acolyte")
    third = revision(1, 2)
    third["sheet"].update(
        skills={"Insight": 7},
        starting_skills=dict(
            program=menu["program"], owner=menu["owner"], domain=menu["domain"],
            selected=["skill_arcana", "skill_insight"],
        ),
    )
    trained = save(third)
    fourth = revision(1, 3)
    fourth["sheet"].update(
        skills={"Insight": 7},
        starting_skills=dict(
            third["sheet"]["starting_skills"], selected=["skill_arcana", "skill_history"]
        ),
    )
    corrected = save(fourth)
    assert save(fourth) == corrected and save(third) == trained
    assert save(first) == before
    latest, earlier, *rest = players.compare_progression(history(scope, "pilot"))
    assert earlier["progression"]["core_skills"]["Insight"]["sources"] == ["Acolyte", "Wizard"]
    assert latest["progression"]["core_skills"]["Insight"]["sources"] == ["Acolyte"]
    assert latest["sheet"]["skills"] == earlier["sheet"]["skills"] == {"Insight": 7}
    assert all("core_skills" not in row["progression"] for row in rest)
    with pytest.raises(ApplicationStateConflictError):
        save(dict(fourth, sheet=third["sheet"]))

    from apps.live_control_server.services.training_grants import menu as grants

    fifth = revision(1, 4)
    base = fourth["sheet"]["starting_skills"]
    profile = grants(corrected.sheet)
    origin = dict(source="human_skillful", rank=0, witness="", selected=["skill_history"])
    award = dict(source="wizard_scholar", rank=2, witness="", selected=["skill_history"])

    def choose(*awards):
        return dict(base, grants=dict(program=profile["grants"], awards=list(awards)))

    fifth["sheet"].update(species="Human", starting_skills=choose(origin), skills={"Insight": 7})
    human = save(fifth)
    advanced = dict(fifth["sheet"], level=2, classes="Wizard 2")
    del advanced["starting_scores"]
    sixth = dict(fifth, operation_id=str(uuid4()), expected=5, sheet=advanced)
    with pytest.raises(players.HTTPException) as exc:
        save(sixth)
    assert exc.value.status_code == 422
    advanced["starting_skills"] = choose(origin, award)
    scholar = save(sixth)
    assert save(sixth) == scholar and save(fifth) == human and save(third) == trained
    latest, previous, *rest = players.compare_progression(history(scope, "pilot"))
    assert latest["progression"]["core_skills"]["History"]["sources"] == ["Wizard", "Human", "Scholar"]
    assert previous["progression"]["core_skills"]["History"]["sources"] == ["Wizard", "Human"]
    assert latest["sheet"]["skills"] == previous["sheet"]["skills"] == {"Insight": 7}
    assert all("training_awards" not in row["progression"] for row in rest)

    from apps.live_control_server.services.elective_choices import inspect

    identity = inspect(scholar.sheet)["identity"]
    picks = [dict(source="human_versatile", rank=0, choice="feat_alert"),
             dict(source="wizard_ability_feat", rank=4, choice="feat_grappler")]
    promoted = dict(advanced, classes="Wizard 4", level=4, elective_choices=dict(**identity, choices=picks))
    seventh = dict(sixth, operation_id=str(uuid4()), expected=6, sheet=promoted)
    with pytest.raises(players.HTTPException) as exc:
        save(seventh)
    assert exc.value.status_code == 422
    picks[1]["scores"] = {"str": 13}
    earned = save(seventh)
    assert save(seventh) == earned and save(sixth) == scholar
    latest, *prior = players.compare_progression(history(scope, "pilot"))
    assert [v["label"] for v in latest["progression"]["feats"]] == ["Magic Initiate", "Alert", "Grappler"]
    assert all("feats" not in row["progression"] for row in prior)
    assert latest["sheet"]["abilities"] == prior[0]["sheet"]["abilities"]
    assert latest["progression"]["core_skills"]["History"]["sources"] == ["Wizard", "Human", "Scholar"]

    # Reconstruct from the original assignment without importing the later observation.
    from apps.live_control_server.services import score_history
    selected = [picks[0], dict(source="wizard_ability_feat", rank=4,
                              choice="feat_ability_score_improvement", increase={"int": 2})]
    baseline = fifth["sheet"]["starting_scores"]
    rebuilt = dict(promoted, starting_scores=baseline,
                   elective_choices=dict(**identity, advances=score_history._PROGRAM, choices=selected))
    eighth = dict(seventh, operation_id=str(uuid4()), expected=7, sheet=rebuilt)
    selected[1]["increase"]["int"] = 3
    with pytest.raises(players.HTTPException) as exc:
        save(eighth)
    assert exc.value.status_code == 422
    selected[1]["increase"]["int"] = 2
    replay = save(eighth)
    assert save(eighth) == replay and save(seventh) == earned and save(fifth) == human
    latest, *prior = players.compare_progression(history(scope, "pilot"))
    path = latest["progression"]["advancement"]
    assert path["scores"]["int"] == latest["sheet"]["abilities"]["int"] + 2
    assert path["changes"][0]["increase"] == {"int": 2}
    assert latest["sheet"]["abilities"] == prior[0]["sheet"]["abilities"]
    assert all("advancement" not in row["progression"] for row in prior)

    # Optional observations belong to this revision only. Printed HP stays independent.
    growth_choices = [selected[0], dict(selected[1], increase={"con": 2})]
    observations = dict(rebuilt["elective_choices"], choices=growth_choices)
    observed = dict(rebuilt, max_hp=40, current_hp=9, elective_choices=observations)
    ninth = dict(eighth, operation_id=str(uuid4()), expected=8, sheet=observed)
    for wrong in ([1, 1], [7, 1, 1], [0, 1, 1]):
        observations["gains"] = wrong
        with pytest.raises(players.HTTPException) as exc:
            save(ninth)
        assert exc.value.status_code == 422
    observations["gains"] = ["fixed", 1, 1]
    verified = save(ninth)
    assert save(ninth) == verified and save(eighth) == replay
    observations["gains"] = [1, 1, 1]
    with pytest.raises(ApplicationStateConflictError):
        save(ninth)
    latest, prior, *_ = players.compare_progression(history(scope, "pilot"))
    assert latest["sheet"]["elective_choices"]["gains"] == ["fixed", 1, 1]
    assert latest["sheet"]["max_hp"] == 40 and latest["sheet"]["current_hp"] == 9
    assert "growth" not in prior["progression"]["advancement"]
    assert latest["progression"]["advancement"]["growth"] == {
        "pools": {"6": 4}, "base": 20,
        "history": [[2, 5, 0, 12], [3, 2, 0, 14], [4, 2, 4, 20]],
    }
    # Replay the minimum case through a fresh snapshot using the printed die.
    low = dict(baseline, base=dict(baseline["base"], constitution=8, strength=13))
    tenth = dict(ninth, expected=9, operation_id=str(uuid4()), sheet=dict(observed, starting_scores=low))
    revised = save(tenth)
    assert save(tenth) == revised
    latest, previous, *_ = players.compare_progression(history(scope, "pilot"))
    assert latest["progression"]["advancement"]["growth"]["history"][-1] == [4, 1, 4, 12]
    assert previous["progression"]["advancement"]["growth"]["base"] == 20


    # A complete source list survives retries and remains separate from printed facts.
    mixed = dict(name="Pilot", level=3, classes="Wizard 1 / Sorcerer 2",
                 extraction="manual", spellcasting="Printed spell")
    menus = players.spell_rosters.menu(mixed["classes"], 3)
    def observation(owner, offset):
        menu = menus["sources"][owner]
        spells = [o["id"] for o in menu["options"] if o["tier"]]
        free = [o["id"] for o in menu["options"] if not o["tier"]]
        picks = dict(rank=menu["rank"], program=menus["program"],
                     cantrips=free[:menu["cantrips"]],
                     prepared=spells[offset:offset+menu["prepared"]])
        if menu["book"]:
            picks["collection"] = spells[:menu["prepared"]+2]
        return picks

    lists = dict(wizard=observation("wizard", 0), sorcerer=observation("sorcerer", 0))
    eleventh = dict(tenth, expected=10, operation_id=str(uuid4()), sheet=dict(mixed, spell_rosters=lists))
    recorded = save(eleventh)
    other = dict(lists, wizard=observation("wizard", 1))
    twelfth = dict(eleventh, expected=11, operation_id=str(uuid4()), sheet=dict(mixed, spell_rosters=other))
    changed = save(twelfth)
    assert save(eleventh) == recorded and save(twelfth) == changed
    with pytest.raises(ApplicationStateConflictError):
        save(dict(eleventh, sheet=twelfth["sheet"]))
    latest, previous, prior, *_ = players.compare_progression(history(scope, "pilot"))
    assert "spell_rosters" not in prior["sheet"]
    assert latest["sheet"]["spellcasting"] == previous["sheet"]["spellcasting"] == "Printed spell"
    now, then = (r["progression"]["spell_rosters"] for r in (latest, previous))
    for entry in (latest, previous):
        assert entry["sheet"]["spell_rosters"]["wizard"]["collection"] == lists["wizard"]["collection"]
    assert len(now["wizard"]["unprepared"]) == len(then["wizard"]["unprepared"]) == 2
    assert sorted(now["wizard"]["prepared"] + now["wizard"]["unprepared"]) == sorted(
        then["wizard"]["prepared"] + then["wizard"]["unprepared"]
    )
    assert now["wizard"] != then["wizard"] and now["sorcerer"] == then["sorcerer"]
