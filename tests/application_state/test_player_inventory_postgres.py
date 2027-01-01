from uuid import uuid4
import pytest

from application_state import player_inventory as db, player_sheets as sheets
from application_state.errors import ApplicationStateConflictError
from tests.application_state.test_graph_support import _seed_worlds


def test_inventory_reload_and_scope(application_state_dsn):
    _seed_worlds()
    scope = sheets.Scope(world_id="harbor", native_world_id="native:harbor")

    def save(expected):
        sheets.append(
            scope,
            pc_id="pc",
            expected=expected,
            operation_id=uuid4(),
            sheet=sheets.Sheet(name="Scout", level=1, extraction="manual"),
            pdf=b"%PDF-a",
        )

    save(0)
    args = (scope, 3, "pc", "a")
    write = dict(
        revision=1,
        graph="r",
        expected=0,
        operation=uuid4(),
        payload=dict(key="graph:i", observation={"quantity": 2}),
    )
    db.append(*args, **write)
    (first,) = db.history(*args)
    assert first["observation"] == {"quantity": 2} and first["version"] == 1
    for other in ((scope, 4, "pc", "a"), (scope, 3, "pc", "b"), (scope, 3, "j", "a")):
        assert db.history(*other) == []
    for extra in ({}, {"expected": 1}, {"operation": uuid4()}):
        with pytest.raises(ApplicationStateConflictError):
            db.append(*args, **(write | extra))
    save(1)
    with pytest.raises(ApplicationStateConflictError):
        db.append(*args, **(write | dict(expected=1, operation=uuid4())))
    with pytest.raises(ApplicationStateConflictError):
        db.append(scope, 4, "pc", "a", **(write | dict(revision=2)))
    assert db.history(*args) == [first]


def test_graph_review_and_later_evidence(application_state_dsn, monkeypatch):
    from fastapi import HTTPException
    from types import SimpleNamespace as Object
    from dungeonmind.application.vnext.builder import _parse_assertion_rows
    from apps.live_control_server.services.player_inventory import service
    from tests.test_player_inventory import assertion, world

    _seed_worlds()
    scope = sheets.Scope(world_id="harbor", native_world_id="native:harbor")
    sheets.append(
        scope,
        pc_id="pc",
        expected=0,
        operation_id=uuid4(),
        sheet=sheets.Sheet(name="Scout", level=1, extraction="manual"),
        pdf=b"%PDF-a",
    )
    rows = world()
    pin = Object(
        managed_world_id="harbor",
        native_world_id="native:harbor",
        binding_version=3,
        revision_id="r",
    )
    listing = Object(
        identity=Object(space_id=pin.native_world_id, revision_id="r"),
        completeness=Object(status="complete"),
    )

    def present(*args, **kwargs):
        values = _parse_assertion_rows(
            rows,
            {"pc", "i", "chest"},
            {ref: None for a in rows for ref in a.metadata.evidence_ref_ids},
            audience_schema=False,
        )
        return {}, pin, listing, values.values(), None

    monkeypatch.setattr(service.inspection, "presentation_records", present)
    monkeypatch.setattr(service.inspection.native, "binding", lambda _: {})

    def read(**kwargs):
        return service.read(scope, 3, None, "pc", "native:harbor", 3, 1, "a", **kwargs)

    data = read()
    body = service.Correction(
        pc_id="pc",
        native_world_id="native:harbor",
        binding_version=3,
        revision=1,
        campaign="a",
        graph_revision="r",
        expected=0,
        operation_id=uuid4(),
        key=data["items"][0]["key"],
        observation=dict(session=7, state="carried", quantity=3, note="GM counted"),
    )
    read(correction=body)
    assert read()["items"][0]["quantity"] == 3
    assert read(through=6)["items"][0]["quantity"] is None
    with pytest.raises(HTTPException) as stale:
        read(correction=body)
    assert stale.value.status_code == 409
    rows.append(assertion("new", "i", "located_in", "chest", 9, "a"))
    pin.revision_id = listing.identity.revision_id = "next"
    (item,) = read()["items"]
    assert item["stale"] and item["place"] == "chest" and len(item["reviews"]) == 1
    with pytest.raises(HTTPException) as graph_change:
        read(correction=body.model_copy(update={"expected": 1}))
    assert graph_change.value.status_code == 409
    rows[:] = world()[:-1]
    (retired,) = read()["items"]
    assert retired["stale"] and not retired["available"] and retired["reviews"]
    assert not db.campaigns(scope, 3, "other")
    assert not db.campaigns(scope, 4, "pc")
    listing.completeness.status = "partial"
    with pytest.raises(HTTPException) as partial:
        read()
    assert partial.value.status_code == 503


def test_private_grants(application_state_dsn):
    from importlib import import_module
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import create_engine
    import psycopg

    migration = import_module(
        "application_state.migrations.versions.20261228_0303_player_inventory"
    )
    engine = create_engine(
        "postgresql+psycopg://", creator=lambda: psycopg.connect(application_state_dsn)
    )
    try:
        with (
            engine.connect() as conn,
            Operations.context(MigrationContext.configure(conn)),
        ):
            conn.exec_driver_sql(
                "ALTER TABLE public.player_inventory_observation RENAME TO previous_observation"
            )
            if not conn.exec_driver_sql(
                "SELECT 1 FROM pg_roles WHERE rolname='dmb_app_runtime'"
            ).scalar():
                conn.exec_driver_sql("CREATE ROLE dmb_app_runtime NOLOGIN")
            conn.exec_driver_sql(
                "ALTER DEFAULT PRIVILEGES GRANT ALL ON TABLES TO dmb_app_runtime, PUBLIC"
            )
            migration.upgrade()
            conn.exec_driver_sql("SET LOCAL ROLE dmb_app_runtime")
            conn.exec_driver_sql("SELECT * FROM public.player_inventory_observation")
            assert not conn.exec_driver_sql("""SELECT has_table_privilege(current_user,
                'public.player_inventory_observation', 'UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER')""").scalar_one()
    finally:
        engine.dispose()


def project_for_storage(query):
    """The isolated storage job has no installed execution worker."""
    q=query["economy"]
    choices={}
    balances={"slot":{"left":1}}
    for k,label,op in [("action","Action","Attack"),("bonus","Bonus Action","bonus"),("response","Reaction","respond")]:
        left=int(not any(r["pool"]==k for r in q["receipts"]))
        balances[k]=dict(label=label,left=left)
        choices[op]=[dict(receipts=[dict(actor=q["actor"],pool=k,event=q["event"],
            window=q["windows"]["own"],units=1,capacity=1,parent=q["event"],sequence=1)])] if left else []
    return dict(status="quoted",choices=choices,balances=balances)


def test_item_transaction(application_state_dsn, monkeypatch):
    """Pay, fail CAS, retry, reopen and undo against a real isolated App database."""
    from datetime import UTC, datetime
    from application_state.combat_encounters import service, repository
    from application_state.combat_encounters.placement import Placement
    from application_state.combat_encounters.types import (
        CreateCombatEncounterRequest, PlayerSheetPin, SaveCombatEncounterRequest,
        CombatEncounterDraft, CombatEntity,
    )
    from application_state.unit_of_work import checked_unit_of_work
    from apps.live_control_server.services import combat_cast, combat_items as c
    from apps.live_control_server.services.player_inventory import stock
    from tests.test_item_actions import setup

    _seed_worlds()
    scope = sheets.Scope(world_id="harbor", native_world_id="native:harbor")
    host = sheets.append(scope, pc_id="pc", expected=0, operation_id=uuid4(), pdf=b"%PDF-test",
        sheet=sheets.Sheet(name="Scout",level=3,extraction="manual"))
    pin = PlayerSheetPin(pc_id="pc",initiative_bonus=None, revision=1, operation_id=host.operation_id, native_world_id=scope.native_world_id)
    draft = CombatEncounterDraft(title="Trial",active_turn_entity_id="a",entities=[
        CombatEntity(id="a",name="Scout",order=1,player_sheet=pin,hp=5,max_hp=12,team="pc")])
    world=scope.world_id
    enc=service.create_encounter(world_id=world,request=CreateCombatEncounterRequest()).encounter_id
    service.save_encounter(world_id=world, encounter_id=enc,verified_player_world=scope.native_world_id,
        request=SaveCombatEncounterRequest(expected_revision=1,draft=draft))
    with checked_unit_of_work() as conn:
        saved=repository.assign_placement(conn,world_id=world,encounter_id=enc,expected=2,now=datetime.now(UTC),
            placement=Placement(native_world_id=scope.native_world_id,binding_version=3,graph_revision="g",
                campaign="a",session=4,relation="session",timeline="t"))
    args=(scope,3,"pc","a")
    _,_,x,items=setup()
    dose=items[-1]
    dose["reviews"][-1]["version"]=1
    db.append(*args,revision=1,graph="g",expected=0,operation=uuid4(),
        payload=dict(key="dose",basis="r",name="dose",observation=dose["reviews"][-1]["observation"]))
    def projection(*_):
        rows=db.history(*args)
        return dict(items=items,graph_revision="g",stock_pin=c.inventory.token(saved,"pc",rows,[],"g"))
    monkeypatch.setattr(c.inventory,"read",projection)
    op=x.model_copy(update=dict(mode="drink",target="a",item="dose",feet=0,ammunition=None,revision=3,stock_pin=projection()["stock_pin"]))
    def worker(data):
        if "economy" in data:
            return project_for_storage(data)
        ledger=data["item"]["snapshot"]["ledger"]
        ledger["stock"]["a"]["quantity"]["s"]=1
        return dict(status="settled",ledger=ledger,restored=4,after=dict(state=dict(hp=9)))
    monkeypatch.setattr(c.attack_worker,"ask",worker)
    def execute(check=lambda:None):
        return c.handle(scope,3,None,enc,op,check)
    def reopen():
        return service.get_encounter(world_id=world,encounter_id=enc)
    monkeypatch.setattr(c.inventory,"sheet_facts",lambda *_:("new",[],[]))
    with pytest.raises(ApplicationStateConflictError,match="World changed"):
        execute()
    monkeypatch.setattr(c.inventory,"sheet_facts",lambda *_:("g",[],[]))
    calls=[]
    def stop():
        calls.append(True)
        if len(calls)==2:
            raise ApplicationStateConflictError("late failure")
    with pytest.raises(ApplicationStateConflictError,match="late failure"):
        execute(stop)
    assert reopen()==saved and len(db.history(*args))==1
    assert execute()==execute()
    assert reopen().draft.entities[0].hp==9
    def units():
        from copy import deepcopy
        return stock.subtract([deepcopy(dose)],db.history(*args),4)[0]["quantity"]
    assert units()==1
    undo=combat_cast.Undo(revision=4,undo=op.cast)
    assert combat_cast.handle(scope,"owner",enc,undo,lambda:None)==combat_cast.handle(scope,"owner",enc,undo,lambda:None)
    assert units()==2 and reopen().draft.entities[0].hp==5
    db.append(*args,revision=1,graph="g",expected=3,operation=uuid4(),
        payload=dict(key="graph:item",observation=dict(session=2,state="carried")))
    with checked_unit_of_work() as conn:
        with pytest.raises(ApplicationStateConflictError,match="competing"):
            db.require_uncontested(conn,scope,3,"other","graph:item",saved.placement)


@pytest.mark.parametrize("printed", [True, False, "replace", "order", "adjust", "activate", "free", "standard", "owners"])
def test_recognized_attack(application_state_dsn, monkeypatch, printed):
    """No prior GM reviews. Debit the printed stack exactly once across encounters."""
    import os
    import shutil
    from datetime import UTC, datetime
    from application_state.combat_encounters import service, repository
    from application_state.combat_encounters.placement import Placement
    from application_state.combat_encounters.types import (
        CreateCombatEncounterRequest,
        PlayerSheetPin,
        SaveCombatEncounterRequest,
        CombatEncounterDraft,
        CombatEntity,
    )
    from application_state.unit_of_work import checked_unit_of_work
    from apps.live_control_server.services import combat_cast, combat_items as c
    worker = os.environ.get("BUDDY_ATTACK_WORKER") or shutil.which("buddy-attacks")
    if worker:
        monkeypatch.setenv("BUDDY_ATTACK_WORKER", worker)
    else:
        monkeypatch.setattr(c.attack_worker, "ask", project_for_storage)
    from tests.test_player_inventory import assertion

    _seed_worlds()
    scope = sheets.Scope(world_id="harbor", native_world_id="native:harbor")
    sheet = sheets.Sheet(
        name="Scout",
        classes="Rogue 5, Fighter 1" if printed=="free" else "",
        level=6,
        extraction="manual",
        proficiency=3,
        abilities={"str": 8, "dex": 14},
        attacks="Crossbow, Light · +5 · 1d8+2 Piercing",
        inventory="Crossbow, Light\nCrossbow Bolts (20)" if printed else "Crossbow, Light",
    )
    principal = None
    if printed == "owners":
        if not os.environ.get("BUDDY_ATTACK_WORKER"):
            pytest.skip("installed worker replay")
        from types import SimpleNamespace
        from apps.live_control_server.services import ranked_selection
        principal = SimpleNamespace(subject="owner")
        sheet.classes = "Fighter 1 / Rogue 5"
        sheet.starting_class = "fighter"
        sheet.attacks = "Shortbow · +5 · 1d6+2 Piercing"
        sheet.inventory = "Shortbow\nArrows (20)"
        sheet.equipment_choices = sheets.FeatureChoices(
            program=ranked_selection.PROGRAM,
            picks=dict(
                fighter_weapon_mastery=["equipment_weapon_shortbow", "equipment_weapon_dagger", "equipment_weapon_mace"],
                rogue_weapon_mastery=["equipment_weapon_shortbow", "equipment_weapon_mace"],
            ),
        )
    host = sheets.append(
        scope,
        pc_id="pc",
        expected=0,
        operation_id=uuid4(),
        sheet=sheet,
        pdf=b"%PDF-fixture",
    )
    pin = PlayerSheetPin(
        pc_id="pc",
        initiative_bonus=None,
        revision=1,
        operation_id=host.operation_id,
        native_world_id=scope.native_world_id,
    )
    draft = CombatEncounterDraft(
        title="Trial",
        active_turn_entity_id="a",
        entities=[
            CombatEntity(
                id="a",
                name="Scout",
                order=1,
                player_sheet=pin,
                hp=10,
                max_hp=10,
                team="pc",
            ),
            CombatEntity(
                id="b", name="Target", order=2, hp=12, max_hp=12, ac=12, team="enemy"
            ),
        ],
    )

    def place():
        enc = service.create_encounter(
            world_id=scope.world_id, request=CreateCombatEncounterRequest()
        ).encounter_id
        service.save_encounter(
            world_id=scope.world_id,
            encounter_id=enc,
            verified_player_world=scope.native_world_id,
            request=SaveCombatEncounterRequest(expected_revision=1, draft=draft),
        )
        with checked_unit_of_work() as conn:
            return repository.assign_placement(
                conn,
                world_id=scope.world_id,
                encounter_id=enc,
                expected=2,
                now=datetime.now(UTC),
                placement=Placement(
                    native_world_id=scope.native_world_id,
                    binding_version=3,
                    graph_revision="g",
                    campaign="a",
                    session=4,
                    relation="session",
                    timeline="t",
                ),
            )

    from apps.live_control_server.services import immediate as grants
    if printed in ("activate", "free", "standard"):
        if not os.environ.get("BUDDY_ATTACK_WORKER"):
            pytest.skip("installed worker replay")
        draft.entities[0].ac=19
        k = next(k for k, p in grants.activations.profiles().items() if bool(p.get("payment")) == (printed=="activate") and (printed=="activate" or p["source"]["class"]=="rogue"))
        monkeypatch.setattr(grants,"_features",lambda *_:([],None,[],[k]))
    directed = printed in ("replace", "order")
    if printed=="adjust":
        if not os.environ.get("BUDDY_ATTACK_WORKER"):
            pytest.skip("installed worker replay")
        entry, = c.interventions.profiles()
        monkeypatch.setattr(grants,"adjustment",lambda *_:entry)
    if directed:
        if not os.environ.get("BUDDY_ATTACK_WORKER"):
            pytest.skip("installed worker replay")
        key = next(k for k, g in grants.release()["grants"].items() if g["operation"] == printed)
        monkeypatch.setattr(grants, "owner_data", lambda *_: ([key], dict(classes="Fighter 6"), []))
        draft.entities.append(CombatEntity(id="leader", name="Leader", order=3, hp=15, max_hp=15, team="ally"))
        draft.active_turn_entity_id = "leader"

    saved = place()
    other = place()
    facts = [assertion("pc", "pc", "classification", "player_character")]
    monkeypatch.setattr(c.inventory, "sheet_facts", lambda *_: ("g", facts, ["a"]))
    monkeypatch.setattr(c.inventory, "verify", lambda *_: None)

    def view(s):
        return c.inventory.read(
            scope,
            3,
            principal,
            s,
            c.inventory.Request(
                expected_revision=s.revision,
                pc_id="pc",
                revision=1,
                operation_id=host.operation_id,
            ),
        )

    def remaining():
        if printed:
            return next(i for i in view(other)["items"] if i["key"] == "sheet:1:2")["quantity"]
        current = repository_read()
        entries = view(current)["items"]
        if len(entries) == 1:
            assert entries[0]["recognition"]["can_count_ammo"]
            return None
        stack = next(i for i in entries if i["source"] == "gm")
        assert c.grants.prepared(stack, 1)
        assert not next(i for i in entries if i["source"]=="sheet")["recognition"].get("can_count_ammo")
        assert next(i for i in view(other)["items"] if i["source"] == "gm")["uncertain"]
        return stack["quantity"]

    def repository_read():
        with checked_unit_of_work() as conn:
            return combat_cast._standard(conn, scope.world_id, saved.encounter_id)

    if printed in ("activate", "free", "standard"):
        def call(x,auth=lambda:None):
            return grants.handle(scope,3,saved.encounter_id,x,auth)
        projection = grants.Inspect(actor="a",directions=True,revision=saved.revision)
        def revoked():
            raise ApplicationStateConflictError("late revocation")
        with pytest.raises(ApplicationStateConflictError,match="late revocation"):
            call(projection,revoked)
        with pytest.raises(ApplicationStateConflictError):
            call(projection.model_copy(update={"revision":saved.revision+1}))
        together=call(projection)
        assert together["economy"] == view(saved)["economy"]
        if printed=="standard":
            actions=grants.standard_actions
            menu=call(actions.Inspect(actor="a",standard=True,revision=saved.revision))
            assert together["menu"]==menu
            assert len(menu["roots"])==12 and len(menu["grants"][0]["roots"])==3
            use=actions.Use(actor="a",form="extend",grant=k,cast=uuid4(),commit=True,
                            facts={"speed":30},revision=saved.revision)
            def denied():
                raise ApplicationStateConflictError("late failure")
            with pytest.raises(ApplicationStateConflictError,match="late failure"):
                call(use,denied)
            assert repository_read()==saved
            assert call(use)==call(use)
            updated=repository_read()
            assert updated.draft.effects.active[0].standard.value==30
            forged=updated.draft.model_copy(deep=True)
            forged.effects.active[0].standard.value=80
            from application_state.errors import ApplicationStateValidationError
            with pytest.raises(ApplicationStateValidationError):
                service.save_encounter(world_id=scope.world_id,encounter_id=saved.encounter_id,
                    verified_player_world=scope.native_world_id,
                    request=SaveCombatEncounterRequest(expected_revision=updated.revision,draft=forged))
            combat_cast.handle(scope,"owner",saved.encounter_id,combat_cast.Undo(
                revision=updated.revision,undo=use.cast),lambda:None)
            final=repository_read()
            assert not final.draft.effects.active and all(e.voided for e in final.draft.expenditures)
            return
        read=grants.Inspect(actor="a",directions=True,revision=saved.revision)
        offer,=call(read)["abilities"]
        assert offer["hold"] is None and offer["remaining"]==(4 if printed=="activate" else None)
        use=grants.activations.Use(actor="a",activate=k,face=5 if printed=="activate" else None,
                                    cast=uuid4(),commit=True,revision=saved.revision)
        def deny():
            raise ApplicationStateConflictError("late failure")
        with pytest.raises(ApplicationStateConflictError,match="late failure"):
            call(use,deny)
        assert not repository_read().draft.expenditures
        assert call(use)==call(use)
        updated=repository_read()
        if printed=="free":
            effect, = updated.draft.effects.active
            assert effect.name == "Disengaged" and effect.activation.until == "turn_end"
            assert [e.pool for e in updated.draft.expenditures] == ["bonus"]
            again, = call(read.model_copy(update={"revision":updated.revision}))["abilities"]
            assert "spent" in again["hold"]
            combat_cast.handle(scope,"owner",saved.encounter_id,combat_cast.Undo(
                revision=updated.revision,undo=use.cast),lambda:None)
            final=repository_read()
            assert not final.draft.effects.active and all(e.voided for e in final.draft.expenditures)
            return
        assert len(updated.draft.effects.active)==2 and remaining()==20
        again,=call(read.model_copy(update={"revision":updated.revision}))["abilities"]
        assert again["remaining"]==3 and "spent" in again["hold"]
        forged=updated.draft.model_copy(deep=True)
        forged.effects.active[1].activation.value=8
        from application_state.errors import ApplicationStateValidationError
        with pytest.raises(ApplicationStateValidationError):
            service.save_encounter(world_id=scope.world_id,encounter_id=saved.encounter_id,
                verified_player_world=scope.native_world_id,
                request=SaveCombatEncounterRequest(expected_revision=updated.revision,draft=forged))
        assert updated.draft.last_cast.ability=="Evasive Footwork"
        combat_cast.handle(scope,"owner",saved.encounter_id,combat_cast.Undo(revision=updated.revision,undo=use.cast),lambda:None)
        final=repository_read()
        assert not final.draft.effects.active and all(e.voided for e in final.draft.expenditures)
        return
    initial = 20 if printed else None

    op = c.Use(
        revision=3,
        cast=uuid4(),
        item="sheet:1:1",
        actor="a",
        target="b",
        stock_pin=view(saved)["stock_pin"],
        ammunition="sheet:1:2" if printed else None,
        record_ammo=None if printed else True,
        opening=None if printed else 20,
        mode="ranged",
        feet=20,
        hands=2,
        commit=True,
        answers=[],
    )

    if directed:
        quoted = grants.inspect(scope,3,saved,"leader")
        assert quoted[0]["choices"] == [{"actor":"a","hold":None}]
        choice = grants.Selection(owner="leader", grant=key, signal="hear" if printed=="replace" else None)
        op=op.model_copy(update={"direction":choice})

    def run():
        return c.handle(scope, 3, principal, saved.encounter_id, op, lambda: None)

    if printed == "owners":
        from apps.live_control_server.services.player_inventory import display
        monkeypatch.setattr(display, "sheet_facts", lambda *_: ("g", facts, ["a"]))

        def player_weapon():
            response = c.inventory.service.read(
                scope, 3, principal, "pc", scope.native_world_id, 3, 1, "a"
            )
            return next(i["recognition"] for i in response["items"] if i["key"] == op.item)

        with monkeypatch.context() as outage:
            def timeout(*_):
                raise ApplicationStateConflictError("worker unavailable")

            outage.setattr(c.attack_worker, "ask", timeout)
            assert "mastery" not in player_weapon()
            with pytest.raises(ApplicationStateConflictError, match="worker unavailable"):
                run()
        assert player_weapon()["mastery"] == "Vex"
        offered = view(saved)
        assert offered["training"]
        weapon = next(i for i in offered["items"] if i["key"] == op.item)
        assert weapon["recognition"]["mastery"] == "Vex"
        for value in [15, 2]:
            ask = run()
            assert ask["status"] == "ask" and remaining() == 20
            op.answers.append(c.Answer(request=ask["request"], value=[value]))
        assert run() == run() and remaining() == 19
        result = repository_read().draft
        assert result.entities[1].hp == 8
        assert [e.standard.kind for e in result.effects.active] == ["against"]
        undo = combat_cast.Undo(revision=4, undo=op.cast)
        for _ in range(2):
            combat_cast.handle(scope, "owner", saved.encounter_id, undo, lambda: None)
            restored = repository_read().draft
            assert not restored.effects.active and restored.entities[1].hp == 12
            assert remaining() == 20
        return

    if printed=="adjust":
        for value, kind in [([4],"attack"),([1,5],"intervention"),([2],"damage")]:
            ask=run()
            assert ask["decision"]["kind"]==kind and remaining()==20
            op.answers.append(c.Answer(request=ask["request"],value=value))
        calls=[]
        def rollback():
            calls.append(True)
            if len(calls)==2:
                raise ApplicationStateConflictError("late failure")
        with pytest.raises(ApplicationStateConflictError,match="late failure"):
            c.handle(scope,3,None,saved.encounter_id,op,rollback)
        assert remaining()==20 and not repository_read().draft.expenditures
        assert run()==run() and remaining()==19
        final=repository_read()
        assert final.draft.entities[1].hp==8
        assert sum(e.units for e in final.draft.expenditures if e.pool=="dice")==1
        combat_cast.handle(scope,"owner",saved.encounter_id,combat_cast.Undo(revision=4,undo=op.cast),lambda:None)
        final=repository_read()
        assert remaining()==20 and final.draft.entities[1].hp==12
        assert all(r.voided for r in final.draft.expenditures)
        return
    if directed:
        ask=run()
        assert ask["status"]=="ask" and remaining()==initial
        op.answers.append(c.Answer(request=ask["request"], value=[12] if printed=="replace" else [1,12]))
        damage=run()
        op.answers.append(c.Answer(request=damage["request"],value=[2,3] if printed=="replace" else [2]))
        calls=[]
        def fail():
            calls.append(True)
            if len(calls)==2:
                raise ApplicationStateConflictError("late failure")
        with pytest.raises(ApplicationStateConflictError,match="late failure"):
            c.handle(scope,3,None,saved.encounter_id,op,fail)
        assert remaining()==20 and not repository_read().draft.expenditures
        assert run()==run() and remaining()==19
        final=repository_read()
        assert final.draft.entities[1].hp==(5 if printed=="replace" else 8)
        assert final.draft.active_turn_entity_id=="leader"
        assert {r.actor for r in final.draft.expenditures}=={"leader","a"}
        with pytest.raises(ApplicationStateConflictError):
            c.handle(scope,3,None,saved.encounter_id,op.model_copy(update={"cast":uuid4()}),lambda:None)
        combat_cast.handle(scope,"owner",saved.encounter_id,combat_cast.Undo(revision=4,undo=op.cast),lambda:None)
        final=repository_read()
        assert remaining()==20 and final.draft.entities[1].hp==12
        assert all(r.voided for r in final.draft.expenditures)
        decline=grants.Decline(actor="a",direction=choice,revision=final.revision,cast=uuid4(),decline=True,commit=True)
        for _ in range(2):
            grants.handle(scope,3,saved.encounter_id,decline,lambda:None)
        assert {r.actor for r in repository_read().draft.expenditures if not r.voided}=={"leader"}
        assert remaining()==20
        return

    if os.environ.get("BUDDY_ATTACK_WORKER"):
        prompt = run()
        assert prompt["status"] == "ask" and remaining() == initial
        op.answers.append(c.Answer(request=prompt["request"], value=[1]))
    else:

        def miss(data):
            if "economy" in data:
                return project_for_storage(data)
            ledger = data["item"]["snapshot"]["ledger"]
            ledger["stock"]["a"]["ammo"]["Bolt"] -= 1
            return dict(status="settled", ledger=ledger, strike={"critical": False})

        monkeypatch.setattr(c.attack_worker, "ask", miss)
    if not printed:
        calls = []
        def stop():
            calls.append(True)
            if len(calls) == 2:
                raise ApplicationStateConflictError("late failure")
        with pytest.raises(ApplicationStateConflictError, match="late failure"):
            c.handle(scope, 3, None, saved.encounter_id, op, stop)
        assert not db.history(scope, 3, "pc", "a")
    ready = view(saved)["item_turn"]
    assert ready == dict(round=saved.draft.round,
                        attack=dict(cost="Action", spent=False),
                        restore=dict(cost="Bonus Action", spent=False))
    assert remaining() == initial and run() == run() and remaining() == 19
    assert view(repository_read())["item_turn"] == dict(ready, attack=dict(cost="Action", spent=True))
    assert view(other)["item_turn"] == ready
    undo = combat_cast.Undo(revision=4, undo=op.cast)
    for _ in range(2):
        combat_cast.handle(scope, "owner", saved.encounter_id, undo, lambda: None)
        assert remaining() == 20
        assert view(repository_read())["item_turn"] == ready


def test_bond_events_never_mask_competing_custody(application_state_dsn):
    from types import SimpleNamespace
    from application_state.unit_of_work import checked_unit_of_work

    _seed_worlds()
    scope = sheets.Scope(world_id="harbor", native_world_id="native:harbor")
    sheets.append(
        scope, pc_id="other", expected=0, operation_id=uuid4(),
        sheet=sheets.Sheet(name="Scout",level=1,extraction="manual"), pdf=b"%PDF-a",
    )
    args=(scope,3,"other","a")
    for i,payload in enumerate([
        dict(key="graph:i",observation=dict(state="carried",session=5)),
        dict(key="graph:i",observation=dict(session=6),bond_event={"target":1}),
    ]):
        db.append(*args,revision=1,graph="r",expected=i,operation=uuid4(),payload=payload)
    p=SimpleNamespace(campaign="a",session=6,prior=None)
    with pytest.raises(ApplicationStateConflictError,match="competing"):
        with checked_unit_of_work() as conn:
            db.require_uncontested(conn,scope,3,"pc","graph:i",p)


def test_dated_attunement_save_release_retry_and_undo(
    application_state_dsn, monkeypatch
):
    from fastapi import HTTPException
    from pydantic import ValidationError
    from apps.live_control_server.services.player_inventory import (
        bond_recording,
        display,
        service,
    )
    from tests.test_inventory_references import _active, _begin, correction
    from tests.test_player_inventory import world, assertion
    import os, shutil

    worker = os.environ.get("BUDDY_ATTACK_WORKER") or shutil.which("buddy-attacks")
    if not worker:
        pytest.skip("installed worker replay")
    monkeypatch.setenv("BUDDY_ATTACK_WORKER", worker)
    _seed_worlds()
    scope = sheets.Scope(world_id="harbor", native_world_id="native:harbor")
    sheets.append(
        scope,
        pc_id="pc",
        expected=0,
        operation_id=uuid4(),
        sheet=sheets.Sheet(
            name="Scout", level=1, classes="Druid 1", extraction="manual"
        ),
        pdf=b"%PDF-a",
    )
    rows = world()
    args = (scope, 3, None, "pc", "native:harbor", 3, 1, "a", 7)
    source = lambda *_: ("r", rows, ["a"])
    monkeypatch.setattr(service, "admitted", source)
    monkeypatch.setattr(display, "sheet_facts", source)
    c = correction(
        "magic_pearl_power",
        native_world_id="native:harbor",
        revision=1,
        graph_revision="r",
    )
    service.read(*args[:-1], correction=c)

    def load():
        return service.read(*args)

    def record(**changes):
        return bond_recording.Record(
            **(
                dict(
                    native_world_id="native:harbor",
                    binding_version=3,
                    pc_id="pc",
                    revision=1,
                    campaign="a",
                    session=7,
                    expected=load()["expected"],
                    graph_revision="r",
                    operation_id=uuid4(),
                )
                | changes
            )
        )

    def save(body, cb=lambda: None):
        return bond_recording.save(scope, 3, None, body, cb)

    inv = load()
    token = inv["items"][0]["reference"]["instance"]
    start = dict(
        view=inv["active_view"],
        instance=token,
        active=[],
        complete=True,
        check=_begin(),
    )
    with pytest.raises(ValidationError):
        record(observation=start | dict(complete=False))
    with pytest.raises(ValidationError):
        record(observation=start, undo=1)
    with pytest.raises(HTTPException):
        save(record(observation=start | dict(check=_begin(minutes=59))))
    denied = record(observation=start)

    def revoked():
        raise HTTPException(403, "Access changed")

    with pytest.raises(HTTPException):
        save(denied, revoked)
    assert load()["expected"] == 1
    assert save(denied) == save(denied) == dict(version=2)
    assert load()["attunement"]["active"] == [token]
    with pytest.raises(ApplicationStateConflictError):
        save(record(undo=2, operation_id=denied.operation_id))
    with pytest.raises(HTTPException):
        save(record(observation=start))
    end = start | dict(
        view=load()["active_view"],
        active=[token],
        check=_active("release") | dict(blocked=False, rest=_begin()["rest"]),
    )
    assert save(record(observation=end)) == dict(version=3)
    assert load()["attunement"]["active"] == []
    for other in [dict(undo=2), dict(undo=3, session=8), dict(undo=3, expected=2)]:
        with pytest.raises(ApplicationStateConflictError):
            save(record(**other))
    with pytest.raises(ValidationError):
        record(undo=3, session=2147483648)
    assert record(undo=3, session=2147483647).session == 2147483647
    sheets.append(
        scope,
        pc_id="other",
        expected=0,
        operation_id=uuid4(),
        sheet=sheets.Sheet(name="Other", level=1, extraction="manual"),
        pdf=b"%PDF-b",
    )

    def claim(expected, state):
        db.append(
            scope,
            3,
            "other",
            "a",
            revision=1,
            graph="r",
            expected=expected,
            operation=uuid4(),
            payload=dict(
                key=inv["items"][0]["key"], observation=dict(state=state, session=7)
            ),
        )

    undo = record(undo=3)
    claim(0, "carried")
    with pytest.raises(ApplicationStateConflictError, match="competing"):
        save(undo)
    assert load()["expected"] == 3
    claim(1, "transferred")
    assert save(undo) == save(undo) == dict(version=4)
    assert load()["attunement"]["active"] == [token]
    assert load()["items"] == inv["items"]
    assert save(denied) == dict(version=2)
    assert load()["expected"] == 4
    rows.append(assertion("give", "next", "holds", "i", 7, "a"))
    assert load()["attunement"] == dict(review=True)
    with pytest.raises(HTTPException):
        save(record(observation=end))
    assert load()["expected"] == 4

    sheets.append(
        scope,
        pc_id="pc",
        expected=1,
        operation_id=uuid4(),
        sheet=sheets.Sheet(
            name="Scout", level=2, classes="Druid 2", extraction="manual"
        ),
        pdf=b"%PDF-c",
    )
    assert save(undo) == dict(version=4)
    assert save(denied) == dict(version=2)
