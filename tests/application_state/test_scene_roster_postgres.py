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
