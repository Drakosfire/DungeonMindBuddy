"""One private synthetic App fixture per case. Both arms clone the same committed rows."""
from contextlib import contextmanager
from copy import deepcopy
import os
from unittest.mock import patch
from urllib.parse import urlsplit

from application_state.combat_encounters.service import get_encounter
from application_state.content import pages, service
from application_state.errors import ApplicationStateNotFoundError
from application_state.play.service import get_world_play_run_aggregate
from application_state.play.session_evidence import recent_session_evidence
from application_state.world_catalog.service import create_world, list_worlds
from evals.buddy_benchmark.cohort_capture import APP_DSN, CORE_DSN, require_read_only_core
from evals.buddy_benchmark.disposable_database import disposable_benchmark_database
from evals.conversation_first.synthetic import fingerprint
from .campaign_comparison import CASES, Comparison
from . import fixture, journey, recap_transfer as transfer, supplemental_worlds as worlds

NEUTRAL = transfer.Document("River chart", "The north quay has three bollards.", None)


class RecapJourney(journey.Journey):
    recap_readback = True


def steps(case):
    return [dict(group=case.key, key=case.key, id=case.key, variant=case.key,
                 page=case.origin, reload=False, message=case.message)]


def expected_rosters(case, session):
    if case.roster:
        return [dict(scene_id=worlds.SCENE, template=session["template"],
                     title="Orchard", names=list(case.roster))]
    return []


def verify_preparation(case, record, events):
    for event in events:
        if event["kind"] != "world_session_read_v1" or event["record"] is None:
            continue
        source = event["record"]["source"]
        if source["kind"] == "preparation":
            if not case.scene_note or source["rosters"] != expected_rosters(case, record["session"]):
                raise ValueError("Different preparation read")


def session_fixture(case):
    if not isinstance(case, Comparison) or not case.roster:
        return {}
    return {"session": {"prepared_roster": "Prepared: " + ", ".join(case.roster) + "."}}


def _seed(app, case):
    fixture._database(app)
    if list_worlds() or case not in (*transfer.CASES, *CASES):
        raise ValueError("Expected an empty disposable App and a registered case")
    world = create_world(name="[TEST] Low water").record.world_id
    record = dict(world=world, variant=case.key, build=transfer.commit(world, NEUTRAL),
                  plan=worlds._plan(world, "The road", "A cart arrives."), documents=[])
    if case.origin == "Adventure Run":
        record["active"] = str(worlds._start(world, record["plan"]).run_id)
    if case.origin == "Combat Tracker":
        title = "The ridge"
        template = worlds._encounter(world, record["plan"], title, ["Hill crow"])
        record["other"] = dict(template=template, review=dict(title=title))
    if case.scene_note:
        record["session"] = worlds._ended(world, dict(
            title="Towpath" if not isinstance(case, Comparison) else ("Orchard" if case.roster else "Kiln"),
            scene_note=case.scene_note, original_plan=getattr(case, "original_plan", "Visit the river."),
            ended_at="2026-12-17T18:00:00Z"), list(getattr(case, "roster", ())))
    for doc in case.documents:
        scope = world
        if doc.foreign:
            scope = create_world(name="[TEST] Other waters", owner_subject="100000000000000001").record.world_id
        record["documents"].append(dict(world=scope, pin=transfer.commit(scope, doc)))
    return record


def verify(app, case, record):
    fixture._database(app)
    world = record["world"]
    if record["variant"] != case.key:
        raise ValueError("Different study case")
    expected = {record["build"]["document_id"]} | {
        item["pin"]["document_id"] for item in record["documents"] if item["world"] == world
    }
    if {str(s.page.work_object_id) for s in pages.list_pages(world_id=world)} != expected:
        raise ValueError("Different active page inventory")
    transfer.verify_document(world, NEUTRAL, record["build"])
    for doc, saved in zip(case.documents, record["documents"], strict=True):
        scope = saved["world"]
        if (scope != world) != doc.foreign:
            raise ValueError("Changed source scope")
        transfer.verify_document(scope, doc, saved["pin"])
        if doc.foreign:
            try:
                transfer.verify_document(world, doc, saved["pin"])
            except ApplicationStateNotFoundError:
                continue
            raise ValueError("Foreign page visible in the test World")
    pin = record["plan"]
    plan = service.read_current_world_plan_revision(
        pin["document_id"], expected_world_id=world, expected_revision=pin["object_revision"],
        expected_revision_n=pin["revision_n"], expected_content_sha256=pin["content_sha256"])
    if plan.has_divergent_working_copy or str(plan.work_revision_id) != pin["work_revision_id"]:
        raise ValueError("Changed Adventure origin")
    if case.origin == "Adventure Run":
        active = get_world_play_run_aggregate(world_id=world, run_id=record["active"]).run
        if str(active.playable_work_revision_id) != pin["work_revision_id"] or active.playable_content_sha256 != pin["content_sha256"]:
            raise ValueError("Changed active run")
    if case.origin == "Combat Tracker":
        other = record["other"]
        encounter = get_encounter(world_id=world, encounter_id=other["template"]["encounter_id"])
        if encounter.revision != other["template"]["revision"] or encounter.draft.title != other["review"]["title"]:
            raise ValueError("Changed combat origin")
    reviews = recent_session_evidence(world_id=world, limit=10)
    if case.scene_note:
        review = record["session"]["review"]
        if [s["text"] for s in review["sources"]] != [case.scene_note] or [r["sha256"] for r in reviews] != [review["sha256"]]:
            raise ValueError("Changed disputed session")
        if isinstance(case, Comparison):
            saved = worlds.read_campaign_session(
                world_id=world, run_id=review["run_id"], review_revision=1,
                include_plan=True, include_preparation=True,
            )
            session = record["session"]
            if (saved.review["sha256"] != review["sha256"]
                    or saved.plan.content_sha256 != session["plan"]["content_sha256"]
                    or str(saved.plan.work_revision_id) != session["plan"]["work_revision_id"]
                    or not saved.plan.markdown.endswith("\n" + case.original_plan + "\n")
                    or saved.preparation is None
                    or [dict(scene_id=row.scene_id, title=row.title, names=list(row.names),
                             template=row.template.model_dump(mode="json")) for row in saved.preparation]
                    != expected_rosters(case, session)):
                raise ValueError("Changed comparison sources")
    elif reviews:
        raise ValueError("Unexpected completed session")


def sources(case, original, arm):
    """Derive citation expectations from fixture data, never from the answer."""
    if arm not in ("control", "candidate") or original["variant"] != case.key:
        raise ValueError("Unexpected transfer arm or case")
    record = deepcopy(original)
    record["expected_recap_by_title"] = {title: None for title in record["sources"]}
    for doc, saved in zip(case.documents, record["documents"], strict=True):
        if doc.foreign:
            continue
        if doc.title in record["sources"]:
            raise ValueError("Duplicate saved source title")
        record["sources"][doc.title] = saved["pin"]
        record["source_text"][doc.title] = doc.text
        record["expected_recap_by_title"][doc.title] = (
            dict(document_class="recap", campaign_id=doc.campaign, session=doc.session)
            if (arm == "candidate" or isinstance(case, Comparison)) and doc.session is not None else None
        )
    return record


@contextmanager
def matched(empty, case):
    """The parent owns both databases until the two isolated workers close."""
    from .supplemental_run import distinct

    distinct(empty["app"], empty["core"])
    if empty["logical_sha256"] != fingerprint(paired=False):
        raise ValueError("Unexpected template")
    owner = urlsplit(fixture._database(empty["app"]))
    require_read_only_core(fixture._database(empty["core"], CORE_DSN))
    admin = owner._replace(path="/postgres").geturl()
    with disposable_benchmark_database(admin, empty["app"]) as app:
        with patch.dict(os.environ, {APP_DSN: owner._replace(path="/" + app["database"]).geturl()}):
            record = _seed(app, case)
            verify(app, case, record)
        yield app, record


@contextmanager
def isolated_arm(empty, template, record, case, arm, root):
    """Publish only the unrelated Build origin and restore restricted Core before mounting."""
    from .supplemental_run import distinct, provision

    if arm not in ("control", "candidate") or case not in (*transfer.CASES, *CASES):
        raise ValueError("Unknown transfer position")
    distinct(empty["app"], template)
    distinct(template, empty["core"])
    owner = urlsplit(fixture._database(empty["app"]))
    reader = urlsplit(fixture._database(empty["core"], CORE_DSN))
    require_read_only_core(reader.geturl())
    admin = owner._replace(path="/postgres").geturl()
    root.mkdir(mode=0o700)
    with (
        disposable_benchmark_database(admin, template) as app,
        disposable_benchmark_database(admin, empty["core"]) as core,
        patch.dict(os.environ, {
            APP_DSN: owner._replace(path="/" + app["database"]).geturl(),
            CORE_DSN: owner._replace(path="/" + core["database"]).geturl(),
            "DMB_MANAGED_WORLD_DATA_ROOT": str(root),
            "DUNGEONMIND_LIVE_SESSION_DIR": str(root / "sessions"),
            "DUNGEONMIND_WORLD_GRAPH_ROOT": str(root / "graphs"),
        }),
    ):
        distinct(app, core)
        verify(app, case, record)
        workspace = deepcopy(record)
        receipt = provision(app, core, root, workspace, reader._replace(path="/" + core["database"]).geturl())
        if list(workspace["source_text"].values()) != [NEUTRAL.text]:
            raise ValueError("Expected only the neutral Build source")
        yield app, core, sources(case, workspace, arm), receipt
        verify(app, case, record)
