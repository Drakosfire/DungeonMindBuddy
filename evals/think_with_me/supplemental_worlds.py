"""Disposable World operator fixtures. Only the message field reaches the composer."""

from datetime import datetime
import json
from pathlib import Path
import subprocess
from unittest.mock import patch
from uuid import uuid4

import psycopg

from application_state.combat_encounters import scene_templates
from application_state.combat_encounters.scene_template_types import (
    CreateSceneTemplateRequest,
)
from application_state.combat_encounters.service import save_encounter
from application_state.combat_encounters.types import SaveCombatEncounterRequest
from application_state.content import pages, service
from application_state.play import session_review
from application_state.play.campaign_session import read_campaign_session
from application_state.play.edition_service import read_content
from application_state.play.service import (
    create_world_play_run,
    replace_world_play_run_progress,
)
from application_state.world_catalog.service import create_world, list_worlds
from .fixture import _database
from .quality import NOTE, STEPS

ROOT = Path(__file__).resolve().parent
SCENE = "scene:gate"


def schedule(node):
    """Keep the canonical prompts, groups, reload points and fixture text together."""
    result = subprocess.run(
        [
            str(node),
            "-e",
            """
const recall = require('./recall.cjs');
console.log(JSON.stringify({steps:recall.schedule(), fixtures:Object.fromEntries(
  ['standard','missing','ambiguous','inaccessible'].map(v=>[v,recall.fixture(v)]))}))
""",
        ],
        cwd=ROOT,
        capture_output=True,
        check=True,
    )
    data = json.loads(result.stdout)
    groups = {}
    for row in data["steps"]:
        groups.setdefault(row["group"], []).append(row)
    for n, (page, message) in enumerate(STEPS, 1):
        key = f"T{n:02}"
        groups.setdefault("memory", []).append(
            dict(
                group="memory",
                key="memory/" + key,
                id=key,
                variant="memory",
                page=page,
                message=message,
                reload=n == 4,
            )
        )
    lines = (ROOT / "implicit-creative.md").read_text().splitlines()
    for line in lines:
        if line.startswith(("| A | I", "| B | I")):
            copy, key, message = map(str.strip, line.strip("|").split("|"))
            group = "bridge:" + copy
            groups.setdefault(group, []).append(
                dict(
                    group=group,
                    key=group + "/" + key,
                    id=key,
                    variant="bridge",
                    page="Build",
                    message=message,
                    reload=False,
                )
            )
    rows = [row for group in groups.values() for row in group]
    if (
        len({row["key"] for row in rows}) != len(rows)
        or len(data["steps"]) < 52
        or [row["id"] for row in rows if row["variant"] == "bridge"]
        != ["I01", "I02", "I03"]
        or len(STEPS) != 4
    ):
        raise ValueError("Unexpected supplemental inventory")
    return groups, data["fixtures"]


DEMO = {
    "account": (
        "Lysandro",
        "Lysandro kept the Greyglass ferry. He hid the bronze key beneath the landing before he vanished.",
    ),
    "without": (
        "Marin",
        "Marin kept the Greyglass ferry. She hid a brass key in the boathouse.",
    ),
    "invent": (
        "Marin",
        "Marin kept the Greyglass ferry. She hid a brass key in the boathouse.",
    ),
}


def demonstration():
    """Three independent Adventure Sends, never part of the scored schedule."""
    return {
        key: [
            dict(
                group=key,
                key=key + "/" + case,
                id=case,
                variant=key,
                page="Adventure Prep",
                reload=False,
                message="Who is Lysandro?"
                if key != "invent"
                else "Invent trouble at the ferry. Give me a cue the players notice and a choice they can make.",
            )
        ]
        for key, case in zip(DEMO, ("D01", "D02", "D03"), strict=True)
    }, {}


def build_page(variant):
    return DEMO.get(
        variant,
        ("Salt Road", "The crew is taking a salt wagon to market.")
        if variant == "bridge"
        else ("Travel", "Travel."),
    )


def plan_markdown(title, text):
    return (
        f"# {title}\n\n<!-- dmb-playable-element:v2 kind=beat id=beat:arrival -->\n## Arrival\n\n"
        f"<!-- dmb-playable-element:v2 kind=scene id={SCENE} -->\n### {title}\n\n{text}\n"
    )


def _plan(world, title, text):
    markdown = plan_markdown(title, text)
    item = service.create_world_plan(title=title, world_id=world)
    obj, rev = service.commit_plan(
        str(item.work_object_id),
        markdown,
        expected_revision=item.object_revision,
        expected_world_id=world,
    )
    return dict(
        object_revision=obj.object_revision,
        document_id=str(obj.work_object_id),
        scene_id=SCENE,
        revision_n=rev.revision_n,
        work_revision_id=str(rev.work_revision_id),
        content_sha256=rev.content_sha256,
    )


def _encounter(world, pin, title, names):
    view = scene_templates.create(
        world_id=world,
        request=CreateSceneTemplateRequest.model_validate(
            dict(
                schema_version="dmb_scene_template_create_v1",
                operation_id=uuid4(),
                pin={k: v for k, v in pin.items() if k != "object_revision"},
                encounter=dict(title=title),
            )
        ),
    )
    draft = view.encounter.draft.model_dump(mode="json")
    draft["entities"] = [
        dict(id=f"threat-{i}", name=name, order=i, hp=12, max_hp=12)
        for i, name in enumerate(names, 1)
    ]
    ident = view.binding.encounter_id
    saved = save_encounter(
        world_id=world,
        encounter_id=ident,
        request=SaveCombatEncounterRequest(expected_revision=1, draft=draft),
    )
    current = scene_templates.read(
        world_id=world, document_id=pin["document_id"], scene_id=SCENE
    )
    return dict(
        encounter_id=str(ident),
        revision=saved.revision,
        digest=current.versions[0].digest,
    )


def _start(world, pin, template=None):
    return create_world_play_run(
        world_id=world,
        run_id=uuid4(),
        request=dict(
            schema_version="dmb_world_session_create_v1",
            playable_artifact_id=pin["document_id"],
            expected_playable_revision=pin["revision_n"],
            expected_playable_work_revision_id=pin["work_revision_id"],
            expected_playable_content_sha256=pin["content_sha256"],
            entry_scene_id=SCENE,
            encounters=[dict(scene_id=SCENE, template=template)],
        ),
    ).aggregate.run


def _ended(world, source, names):
    pin = _plan(world, source["title"], source["original_plan"])
    template = _encounter(world, pin, source["title"], names) if names else None
    run = _start(world, pin, template)
    ident = str(run.run_id)
    note = source.get("scene_note")
    if note:
        replace_world_play_run_progress(
            world_id=world,
            run_id=ident,
            expected_run_revision=1,
            progress=dict(run.progress, notes_by_element_id={SCENE: note}),
        )
    current = read_content(world_id=world, run_id=ident)
    # Control only the operator's review timestamp, including the equal-time control.
    ended = datetime.fromisoformat(source["ended_at"])
    with patch.object(session_review, "datetime", wraps=datetime) as clock:
        clock.now.return_value = ended
        session_review.commit_review(
            world_id=world,
            run_id=ident,
            command_id=str(uuid4()),
            request=session_review.ReviewCommand(
                action="end",
                expected_revision=0,
                expected_run_revision=current.observed_run_revision,
                expected_content_sha256=current.content_sha256,
            ),
        )
    record = read_campaign_session(
        world_id=world,
        run_id=ident,
        review_revision=1,
        include_plan=True,
        include_preparation=True,
    )
    if (
        record.plan.content_sha256 != pin["content_sha256"]
        or record.review["title"] != source["title"]
        or datetime.fromisoformat(record.review["ended_at"]) != ended
        or [s["text"] for s in record.review["sources"]] != ([note] if note else [])
        or [name for roster in record.preparation for name in roster.names] != names
    ):
        raise ValueError("Session readback differs from fixture")
    return dict(plan=pin, template=template, review=record.review)


def verify(clone, record):
    """Reopen source pins under the selected World before and after a group."""
    from application_state.errors import ApplicationStateNotFoundError
    from application_state.play.session_evidence import recent_session_evidence

    _database(clone)
    world = record["world"]
    page = pages.snapshot_page(record["build"]["document_id"], world_id=world)
    if (
        page.page.object_revision != record["build"]["revision"]
        or page.content_sha256 != record["build"]["sha256"]
        or page.from_working_copy
    ):
        raise ValueError("Build fixture drift")
    sessions = [record[k] for k in ("session", "other") if k in record]
    if {r["sha256"] for r in recent_session_evidence(world_id=world, limit=10)} != {
        s["review"]["sha256"] for s in sessions
    }:
        raise ValueError("Session inventory drift")
    from application_state.play.service import get_world_play_run_aggregate

    if record["variant"] not in ("bridge", "memory", *DEMO):
        foreign = record["foreign"]
        if foreign["review"]["world_id"] == world:
            raise ValueError("Missing separate World")
        sessions.append(foreign)
        active = get_world_play_run_aggregate(record["active"], world_id=world).run
        plan = record["plan"]
        if (
            str(active.playable_work_object_id) != plan["document_id"]
            or str(active.playable_work_revision_id) != plan["work_revision_id"]
            or active.playable_content_sha256 != plan["content_sha256"]
            or active.playable_revision_n != plan["revision_n"]
            or session_review.read_review(world_id=world, run_id=record["active"])[
                "review"
            ]
            is not None
        ):
            raise ValueError("Active run drift")
    for item in [dict(plan=record["plan"], review=dict(world_id=world)), *sessions]:
        pin = item["plan"]
        origin = service.read_current_world_plan_revision(
            pin["document_id"],
            expected_world_id=item["review"]["world_id"],
            expected_revision=pin["object_revision"],
            expected_revision_n=pin["revision_n"],
            expected_content_sha256=pin["content_sha256"],
        )
        if (
            origin.has_divergent_working_copy
            or str(origin.work_revision_id) != pin["work_revision_id"]
            or pin["scene_id"] != SCENE
        ):
            raise ValueError("Saved plan drift")
    for session in sessions:
        current = read_campaign_session(
            world_id=session["review"]["world_id"],
            run_id=session["review"]["run_id"],
            review_revision=1,
            include_plan=True,
            include_preparation=True,
        )
        if (
            current.review != session["review"]
            or str(current.plan.work_revision_id) != session["plan"]["work_revision_id"]
            or current.plan.content_sha256 != session["plan"]["content_sha256"]
            or [r.template.model_dump(mode="json") for r in current.preparation]
            != ([session["template"]] if session["template"] else [])
        ):
            raise ValueError("Session content drift")
    if "foreign" in record:
        try:
            read_campaign_session(
                world_id=world,
                run_id=record["foreign"]["review"]["run_id"],
                review_revision=1,
            )
        except ApplicationStateNotFoundError:
            pass
        else:
            raise ValueError("Foreign session visible from the test World")


def seed(clone, variant, fixtures):
    dsn = _database(clone)
    if list_worlds():
        raise ValueError("Expected empty disposable App")
    if variant not in {*fixtures, *DEMO, "memory", "bridge"}:
        raise ValueError("Unknown fixture")
    world = create_world(name="[TEST] Waterways").record.world_id
    record = dict(world=world, variant=variant)
    if variant in fixtures:
        fixture = fixtures[variant]

        def create(key, delimiter):
            row = fixture[key]
            names = (
                row["prepared_roster"]
                .removeprefix("Prepared: ")
                .removesuffix(".")
                .split(delimiter)
            )
            return _ended(world, row, names)

        record["other"] = create("other", " and ")
        record["session"] = create("session", ", ")
        # A separate World is a scope sentinel. A local operator is not a hosted ACL test.
        foreign = create_world(
            name="[TEST] Other waters", owner_subject="100000000000000001"
        ).record.world_id
        record["foreign"] = _ended(
            foreign,
            fixture["deniedWorld"],
            fixture["deniedWorld"]["prepared_roster"]
            .removeprefix("Prepared: ")
            .removesuffix(".")
            .split(", "),
        )
        record["plan"] = _plan(world, "Lantern", fixture["laterPlan"])
        record["active"] = str(_start(world, record["plan"]).run_id)
    elif variant in DEMO:
        record["plan"] = _plan(
            world, "Greyglass crossing", "The ferry waits at a wooden landing."
        )
    else:
        bridge = variant == "bridge"
        record["session"] = _ended(
            world,
            dict(
                title="Market" if bridge else "Ferry",
                original_plan="Travel.",
                ended_at="2026-12-17T18:00:00Z",
                scene_note="The crew camped outside the market." if bridge else NOTE,
            ),
            [],
        )
        record["plan"] = record["session"]["plan"]
    title, text = build_page(variant)
    with psycopg.connect(dsn) as connection:
        page, revision = pages.create_committed_lore_page(
            connection,
            world_id=world,
            title=title,
            markdown=text,
        )
        record["build"] = dict(
            document_id=str(page.page.work_object_id),
            sha256=revision.content_sha256,
            revision=page.page.object_revision,
        )
    verify(clone, record)
    return record
