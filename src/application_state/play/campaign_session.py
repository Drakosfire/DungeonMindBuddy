"""Read the evidence for one selected, completed World session.

Authorization belongs to the caller. Discovery uses recent_session_evidence_index.
The review, the source pinned at Run creation and the preparation receipt have
different evidentiary value. Never merge roster names into session notes.
"""
from dataclasses import dataclass

from application_state.cli import assert_connection_at_head
from application_state.content.playable_admission import read_pinned_playable_revision
from application_state.content.types import WorkRevision, sha256_utf8
from application_state.errors import (
    ApplicationStateIntegrityError, ApplicationStateNotFoundError, ApplicationStateValidationError,
)
from application_state.play import repository, session_encounters
from application_state.play.edition_service import _origin
from application_state.play.edition_types import EditionOrigin
from application_state.play.service import _as_uuid, _require_world_id
from application_state.play.session_encounter_types import TemplatePin, WorldSessionCreateRequest
from application_state.play.session_evidence import evidence
from application_state.unit_of_work import unit_of_work


@dataclass(frozen=True)
class PreparedRoster:
    scene_id: str
    template: TemplatePin
    title: str
    names: tuple[str, ...]


@dataclass(frozen=True)
class CampaignSession:
    review: dict
    plan: WorkRevision | None
    # None means no capture available or requested. An explicit empty capture is ().
    preparation: tuple[PreparedRoster, ...] | None


def _preparation(conn, world_id, run_id, origin):
    receipt = session_encounters._receipt(conn, world_id, run_id)
    if receipt is None:
        return None
    run = repository.get_run(conn, run_id)
    session_encounters.require_receipt_run(run, receipt)
    if _origin(run) != origin:
        raise ApplicationStateIntegrityError("Session preparation belongs to another playable revision")
    selected = WorldSessionCreateRequest.model_validate(receipt["request"]).encounters
    scenes = receipt["preparation"]["scenes"]
    if len(scenes) != len(selected):
        raise ApplicationStateIntegrityError("Session preparation scene count changed")
    result = []
    for choice, scene in zip(selected, scenes, strict=True):
        pin = choice.template
        expected = pin.model_dump(mode="json") if pin else None
        if scene["scene_id"] != choice.scene_id or scene["template"] != expected:
            raise ApplicationStateIntegrityError("Session preparation differs from the selected encounter")
        if pin:
            result.append(PreparedRoster(choice.scene_id, pin, scene["title"], tuple(scene["enemies"])))
    return tuple(result)


def read_campaign_session(*, world_id, run_id, review_revision,
                          include_plan=False, include_preparation=False) -> CampaignSession:
    """Require a current index selection. Never substitute a newer review or another Run."""
    world = _require_world_id(world_id)
    key = _as_uuid(run_id, field_name="run_id")
    if type(review_revision) is not int or review_revision < 1:
        raise ApplicationStateValidationError("Select a positive session review revision")
    if type(include_plan) is not bool or type(include_preparation) is not bool:
        raise ApplicationStateValidationError("Invalid campaign source selection")

    with unit_of_work() as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        # A selected session may involve several pinned records. Bound each
        # statement so a locked source cannot hold the conversation open.
        conn.execute("SET LOCAL statement_timeout = '1s'")
        assert_connection_at_head(conn)
        row = conn.execute(
            """SELECT e.revision_n, e.payload - 'draft_markdown', r.playable_work_object_id
                FROM play.session_review_revision e JOIN play.run r USING (run_id)
                WHERE r.world_id = %s AND r.run_id = %s AND r.lifecycle_status = 'active'
                ORDER BY e.revision_n DESC LIMIT 1""", (world, key),
        ).fetchone()
        if row is None or row[0] != review_revision or row[1]["status"] != "ended":
            raise ApplicationStateNotFoundError("Completed session unavailable in this World")
        content = row[1]["checkpoint"]["content"]
        origin = EditionOrigin.model_validate(content["origin"])
        if (content["world_id"] != world or content["run_id"] != str(key)
                or origin.playable_artifact_id != str(row[2])):
            raise ApplicationStateIntegrityError("Session review does not match its Run")
        pinned = content["source"] == "pinned"
        if (content["source"] not in {"pinned", "edition"}
                or pinned != (content["edition_revision"] == 0)
                or pinned != (content["edition_revision_id"] is None)
                or sha256_utf8(content["markdown"]) != content["content_sha256"]
                or (pinned and content["content_sha256"] != origin.playable_content_sha256)):
            raise ApplicationStateIntegrityError("Session checkpoint does not match its recorded source")
        review = evidence(row[1], world, key, review_revision)
        # A legacy Runbook may have been rebased after the GM ended play.
        plan = None
        if include_plan:
            plan = read_pinned_playable_revision(
                conn, origin.playable_artifact_id, origin.playable_revision,
                origin.playable_work_revision_id, origin.playable_content_sha256, expected_world_id=world,
            ).revision
        preparation = _preparation(conn, world, key, origin) if include_preparation else None
        return CampaignSession(review, plan, preparation)
