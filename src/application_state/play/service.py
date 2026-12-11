"""Play Runtime service: one UoW for create+manifest, CAS progress, and rebase."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from uuid import UUID

from application_state.cli import assert_at_head
from application_state.config import load_runtime_dsn
from application_state.content.playable_admission import (
    admit_playable_revision,
    require_world_runbook_rebase_source,
    resolve_pinned_playable_revision,
)
from application_state.content.types import WorkRevision
from application_state.errors import (
    ApplicationStateConflictError,
    ApplicationStateIntegrityError,
    ApplicationStateNotFoundError,
    ApplicationStateValidationError,
)
from application_state.play import repository as repo
from application_state.play.types import (
    PlayActiveRun,
    PlayRun,
    PlayRunAggregate,
    PlayRunManifest,
    WorldPlayRunAggregate,
)
from application_state.unit_of_work import unit_of_work

EMPTY_PROGRESS: dict = {
    "current_scene_id": None,
    "current_beat_id": None,
    "resolved_beat_ids": [],
    "selections": {},
    "notes_by_element_id": {},
}


def _as_uuid(value: UUID | str, *, field_name: str) -> UUID:
    if isinstance(value, UUID):
        return value
    try:
        parsed = UUID(str(value))
    except (AttributeError, TypeError, ValueError) as exc:
        raise ApplicationStateValidationError(f"{field_name} must be a UUID") from exc
    if str(value) != str(parsed):
        raise ApplicationStateValidationError(f"{field_name} must be a canonical UUID")
    return parsed


def _require_world_id(value: str) -> str:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ApplicationStateValidationError("world_id must be non-empty and canonical")
    return value


def _require_campaign_run(run: PlayRun) -> None:
    if run.world_id is not None:
        raise ApplicationStateNotFoundError(f"Play Run not found: {run.run_id}")
    if run.campaign_id is None or not run.campaign_id.strip():
        raise ApplicationStateIntegrityError(
            "campaign Play Run is missing its required campaign owner"
        )


def _resolve_world_run_pin(conn, run: PlayRun, *, world_id: str) -> WorkRevision:
    """Verify the run row against its canonical exact committed revision owner."""
    requested_world_id = _require_world_id(world_id)
    if run.world_id is None:
        if run.campaign_id is not None:
            raise ApplicationStateNotFoundError(f"Play Run not found: {run.run_id}")
        raise ApplicationStateIntegrityError("Play Run has no stored owner")
    if run.campaign_id is not None or not run.world_id.strip():
        raise ApplicationStateIntegrityError("Play Run owner columns are inconsistent")
    if run.world_id != requested_world_id:
        raise ApplicationStateNotFoundError(
            f"Play Run not found in World {requested_world_id}: {run.run_id}"
        )
    revision = resolve_pinned_playable_revision(
        conn,
        run.playable_work_object_id,
        run.playable_revision_n,
        run.playable_work_revision_id,
        run.playable_content_sha256,
        expected_world_id=requested_world_id,
    )
    if revision.world_id != requested_world_id:
        raise ApplicationStateIntegrityError(
            "Play Run binding does not match its exact World-owned playable revision"
        )
    return revision


def _require_positive_revision(value: int, *, field_name: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise ApplicationStateValidationError(f"{field_name} must be a positive integer")
    return value


def _iso_z(value: datetime) -> str:
    stamp = value if value.tzinfo is not None else value.replace(tzinfo=UTC)
    return stamp.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _binding_matches(run: PlayRun, *, artifact_id: UUID, revision_n: int, sha256: str) -> bool:
    return (
        run.playable_work_object_id == artifact_id
        and run.playable_revision_n == revision_n
        and run.playable_content_sha256 == sha256
    )


def _require_coherent_manifest(run: PlayRun, manifest: PlayRunManifest | None) -> PlayRunManifest:
    if manifest is None:
        raise ApplicationStateIntegrityError(
            "READY Play Run is missing its required sealed manifest"
        )
    if (
        manifest.playable_work_object_id != run.playable_work_object_id
        or manifest.playable_revision_n != run.playable_revision_n
        or manifest.playable_work_revision_id != run.playable_work_revision_id
        or manifest.playable_content_sha256 != run.playable_content_sha256
    ):
        raise ApplicationStateIntegrityError(
            "play.run_manifest identity does not match the Run binding"
        )
    return manifest


def _derive_manifest_document(
    markdown: str,
    *,
    run_id: UUID,
    playable_artifact_id: UUID,
    playable_revision: int,
    playable_content_sha256: str,
    sealed_at: datetime,
) -> dict:
    from apps.live_control_server.services.play_run_reference_manifest import (
        PlayRunReferenceManifestError,
        derive_sealed_manifest,
    )

    try:
        manifest = derive_sealed_manifest(
            markdown,
            run_id=str(run_id),
            playable_artifact_id=str(playable_artifact_id),
            playable_revision=playable_revision,
            playable_content_sha256=playable_content_sha256,
            sealed_at=_iso_z(sealed_at),
        )
    except PlayRunReferenceManifestError as exc:
        raise ApplicationStateValidationError(str(exc), status_code=exc.status_code) from exc
    return manifest.model_dump(mode="json", exclude_none=True)


def _parse_manifest_document(payload: dict, *, run_id: UUID):
    from apps.live_control_server.services.play_run_reference_manifest import (
        PlayRunReferenceManifestError,
        parse_manifest_payload,
    )

    try:
        return parse_manifest_payload(payload, run_id=str(run_id))
    except PlayRunReferenceManifestError as exc:
        raise ApplicationStateIntegrityError(str(exc), status_code=exc.status_code) from exc


def _require_same_grammar(
    source_payload: dict, target_payload: dict, *, run_id: UUID
) -> None:
    source = _parse_manifest_document(source_payload, run_id=run_id)
    target = _parse_manifest_document(target_payload, run_id=run_id)
    if source.schema_version != target.schema_version:
        raise ApplicationStateConflictError(
            "cross-grammar Play Run rebase is fail-closed"
        )


def require_persisted_progress_integrity(
    progress: dict, manifest_payload: dict, *, run_id: UUID
) -> None:
    """Reject unreadable stored manifests and corrupt stored progress.

    Empty progress does not skip manifest-document proof. Stored progress is
    never canonicalized on read, replay, or mutation.
    """
    from apps.live_control_server.services.play_run_registry import (
        PlayRunProgress,
        PlayRunRegistryError,
        _admit_progress,
        _progress_is_empty,
    )

    parsed_manifest = _parse_manifest_document(manifest_payload, run_id=run_id)
    try:
        parsed_progress = PlayRunProgress.model_validate(progress)
    except Exception as exc:
        raise ApplicationStateIntegrityError(
            f"persisted Play Run progress is malformed: {exc}"
        ) from exc
    if _progress_is_empty(parsed_progress):
        return
    try:
        admitted = _admit_progress(
            parsed_progress, manifest=parsed_manifest, status_code=500
        )
    except PlayRunRegistryError as exc:
        raise ApplicationStateIntegrityError(str(exc), status_code=500) from exc
    if parsed_progress.resolved_beat_ids != admitted.resolved_beat_ids:
        raise ApplicationStateIntegrityError(
            "persisted resolved_beat_ids must be duplicate-free and lexicographically sorted"
        )


def require_persisted_aggregate_integrity(
    run: PlayRun, manifest: PlayRunManifest | None
) -> PlayRunManifest:
    """Fail-closed proof of a readable, replayable, or mutable Runtime aggregate."""
    coherent = _require_coherent_manifest(run, manifest)
    require_persisted_progress_integrity(
        run.progress, coherent.manifest, run_id=run.run_id
    )
    return coherent


def _readable_aggregate(run: PlayRun, manifest: PlayRunManifest | None) -> PlayRunAggregate:
    coherent = require_persisted_aggregate_integrity(run, manifest)
    return PlayRunAggregate(run=run, manifest=coherent)


def _admit_progress_payload(
    progress: dict,
    manifest_payload: dict,
    *,
    run_id: UUID,
    status_code: int,
    existing_progress: dict | None = None,
) -> dict:
    canonical = {
        "current_scene_id": progress.get("current_scene_id"),
        "current_beat_id": progress.get("current_beat_id"),
        "resolved_beat_ids": sorted(set(progress.get("resolved_beat_ids") or [])),
        "selections": dict(progress.get("selections") or {}),
        "notes_by_element_id": dict(progress.get("notes_by_element_id") or {}),
    }
    incoming_empty = (
        canonical["current_scene_id"] is None
        and canonical["current_beat_id"] is None
        and canonical["resolved_beat_ids"] == []
        and canonical["selections"] == {}
        and canonical["notes_by_element_id"] == {}
        and not progress.get("group_scene_ids")
        and progress.get("active_group") is None
        and not progress.get("party_positions")
        and not progress.get("group_locations")
        and not progress.get("session_forks")
        and progress.get("active_fork_id") is None
    )
    if incoming_empty:
        parsed = _parse_manifest_document(manifest_payload, run_id=run_id)
        existing_beat = None
        if isinstance(existing_progress, dict):
            existing_beat = existing_progress.get("current_beat_id")
        if (
            getattr(parsed, "schema_version", None)
            == "dmb_play_run_reference_manifest_v2"
            and existing_beat
        ):
            raise ApplicationStateValidationError(
                "v2 current_beat_id cannot be cleared once READY"
            )
        return canonical
    from apps.live_control_server.services.play_run_registry import (
        PlayRunProgress,
        PlayRunRegistryError,
        _admit_progress,
    )

    parsed = _parse_manifest_document(manifest_payload, run_id=run_id)
    try:
        admitted = _admit_progress(
            PlayRunProgress.model_validate(progress),
            manifest=parsed,
            status_code=status_code,
        )
    except PlayRunRegistryError as exc:
        raise ApplicationStateConflictError(str(exc), status_code=exc.status_code) from exc
    return admitted.model_dump(mode="json")


def _validate_session_fork_transition(previous: dict, next_progress: dict) -> None:
    old = {fork["fork_id"]: fork for fork in previous.get("session_forks", ())}
    new = {fork["fork_id"]: fork for fork in next_progress.get("session_forks", ())}
    was_active = previous.get("active_fork_id")
    active = next_progress.get("active_fork_id")
    if not old and not new and was_active is None and active is None:
        return

    def reject(detail):
        raise ApplicationStateValidationError(detail)

    new_ids = new.keys() - old.keys()
    if old.keys() - new.keys() or len(new_ids) > 1:
        reject("Add one session fork at a time and retain existing forks")
    for identifier, fork in new.items():
        prior = old.get(identifier)
        if prior is None:
            if was_active is not None or fork["from_scene_id"] != previous.get("current_scene_id"):
                reject("A new fork must start at the current prepared Scene")
        else:
            if any(fork[key] != prior[key] for key in ("title", "cue", "from_scene_id")):
                reject("A saved fork must retain its cue and starting Scene")
            if fork["rejoin_scene_id"] != prior["rejoin_scene_id"] and not (
                identifier == was_active and prior["rejoin_scene_id"] is None
                and fork["rejoin_scene_id"] is not None
            ):
                reject("Choose an unset rejoin Scene while the fork is current")
        if fork["visited"] != ((prior is not None and prior["visited"]) or identifier == active):
            reject("A fork is visited when Play enters it")
    if was_active is not None and active != was_active and (
        active is not None or new[was_active]["rejoin_scene_id"] is None
        or next_progress.get("current_scene_id") != new[was_active]["rejoin_scene_id"]
    ):
        reject("Rejoin the fork’s prepared Scene before moving elsewhere")
    if was_active is None and active is not None and previous.get("current_scene_id") != new[active]["from_scene_id"]:
        reject("Enter a fork from its prepared starting Scene")


def create_play_run(
    *,
    run_id: UUID | str,
    playable_artifact_id: UUID | str,
    expected_playable_revision: int,
    expected_playable_content_sha256: str,
) -> PlayRunAggregate:
    canonical_run_id = _as_uuid(run_id, field_name="run_id")
    artifact_id = _as_uuid(playable_artifact_id, field_name="playable_artifact_id")
    revision_n = _require_positive_revision(
        expected_playable_revision, field_name="expected_playable_revision"
    )
    dsn = load_runtime_dsn()
    assert_at_head(dsn=dsn)
    with unit_of_work(dsn) as conn:
        existing = repo.get_run(conn, canonical_run_id)
        if existing is not None:
            _require_campaign_run(existing)
            aggregate = _readable_aggregate(
                existing, repo.get_manifest(conn, canonical_run_id)
            )
            if _binding_matches(
                existing,
                artifact_id=artifact_id,
                revision_n=revision_n,
                sha256=expected_playable_content_sha256,
            ):
                return aggregate
            raise ApplicationStateConflictError(
                "run_id is already bound to a different Playable revision"
            )
        admitted = admit_playable_revision(
            conn,
            artifact_id,
            revision_n,
            expected_playable_content_sha256,
            require_current=True,
            require_clean=True,
        )
        now = repo.now_utc()
        document = _derive_manifest_document(
            admitted.work_revision.markdown,
            run_id=canonical_run_id,
            playable_artifact_id=artifact_id,
            playable_revision=admitted.work_revision.revision_n,
            playable_content_sha256=admitted.work_revision.content_sha256,
            sealed_at=now,
        )
        run = repo.insert_run(
            conn,
            PlayRun(
                run_id=canonical_run_id,
                campaign_id=admitted.work_object.campaign_id,
                playable_work_object_id=artifact_id,
                playable_revision_n=admitted.work_revision.revision_n,
                playable_work_revision_id=admitted.work_revision.work_revision_id,
                playable_content_sha256=admitted.work_revision.content_sha256,
                run_revision=1,
                progress=dict(EMPTY_PROGRESS),
                created_at=now,
                updated_at=now,
            ),
        )
        manifest = repo.insert_manifest(
            conn,
            PlayRunManifest(
                run_id=canonical_run_id,
                playable_work_object_id=artifact_id,
                playable_revision_n=admitted.work_revision.revision_n,
                playable_work_revision_id=admitted.work_revision.work_revision_id,
                playable_content_sha256=admitted.work_revision.content_sha256,
                manifest=document,
                sealed_at=now,
            ),
        )
        return PlayRunAggregate(run=run, manifest=manifest)


def create_world_play_run(*, world_id: str, run_id: UUID | str, request, authorize_creation=None):
    from application_state.play.session_encounters import create_session
    from application_state.play.session_encounter_types import WorldSessionCreateRequest
    return create_session(world_id=world_id, run_id=run_id,
                          request=WorldSessionCreateRequest.model_validate(request),
                          **({"authorize_creation": authorize_creation} if authorize_creation is not None else {}))


def get_play_run_aggregate(run_id: UUID | str) -> PlayRunAggregate:
    canonical_run_id = _as_uuid(run_id, field_name="run_id")
    dsn = load_runtime_dsn()
    assert_at_head(dsn=dsn)
    with unit_of_work(dsn) as conn:
        run = repo.get_run(conn, canonical_run_id)
        if run is None:
            raise ApplicationStateNotFoundError(f"Play Run not found: {canonical_run_id}")
        _require_campaign_run(run)
        return _readable_aggregate(run, repo.get_manifest(conn, canonical_run_id))


def get_world_play_run_aggregate(
    run_id: UUID | str, *, world_id: str
) -> WorldPlayRunAggregate:
    canonical_run_id = _as_uuid(run_id, field_name="run_id")
    canonical_world_id = _require_world_id(world_id)
    dsn = load_runtime_dsn()
    assert_at_head(dsn=dsn)
    with unit_of_work(dsn) as conn:
        run = repo.get_run(conn, canonical_run_id)
        if run is None:
            raise ApplicationStateNotFoundError(f"Play Run not found: {canonical_run_id}")
        resolved_world_id = _resolve_world_run_pin(
            conn, run, world_id=canonical_world_id
        ).world_id
        aggregate = _readable_aggregate(run, repo.get_manifest(conn, canonical_run_id))
        return WorldPlayRunAggregate(
            run=aggregate.run,
            manifest=aggregate.manifest,
            world_id=resolved_world_id,
        )


def get_play_run_manifest(run_id: UUID | str) -> PlayRunManifest:
    return get_play_run_aggregate(run_id).manifest


def get_world_play_run_manifest(
    run_id: UUID | str, *, world_id: str
) -> PlayRunManifest:
    return get_world_play_run_aggregate(run_id, world_id=world_id).manifest


def replay_play_run_manifest(run_id: UUID | str) -> PlayRunManifest:
    """Idempotent proof/read of the already-sealed row. Never derives a missing manifest."""
    return get_play_run_manifest(run_id)


def list_play_run_aggregates(
    *,
    campaign_id: str | None = None,
    playable_artifact_id: UUID | str | None = None,
) -> list[PlayRunAggregate]:
    artifact = (
        None
        if playable_artifact_id is None
        else _as_uuid(playable_artifact_id, field_name="playable_artifact_id")
    )
    dsn = load_runtime_dsn()
    assert_at_head(dsn=dsn)
    with unit_of_work(dsn) as conn:
        runs = repo.list_runs(
            conn,
            campaign_id=campaign_id,
            playable_work_object_id=artifact,
        )
        aggregates: list[PlayRunAggregate] = []
        for run in runs:
            _require_campaign_run(run)
            aggregates.append(
                _readable_aggregate(run, repo.get_manifest(conn, run.run_id))
            )
        return aggregates


def list_world_play_run_aggregates(
    *,
    world_id: str,
    playable_artifact_id: UUID | str | None = None,
) -> list[WorldPlayRunAggregate]:
    canonical_world_id = _require_world_id(world_id)
    artifact = (
        None
        if playable_artifact_id is None
        else _as_uuid(playable_artifact_id, field_name="playable_artifact_id")
    )
    dsn = load_runtime_dsn()
    assert_at_head(dsn=dsn)
    with unit_of_work(dsn) as conn:
        runs = repo.list_runs(
            conn,
            owner="world",
            world_id=canonical_world_id,
            playable_work_object_id=artifact,
        )
        source_ids = list({run.playable_work_object_id for run in runs})
        titles = dict(conn.execute(
            "SELECT work_object_id, title FROM content.work_object "
            "WHERE work_object_id = ANY(%s) AND world_id = %s "
            "AND campaign_id IS NULL AND status = 'active' AND kind IN ('plan', 'runbook')",
            (source_ids, canonical_world_id),
        ).fetchall()) if source_ids else {}
        # The object and retained revision stay locked for this transaction.
        # Only identical owner and pin fields can share their verification.
        verified = set()
        for run in runs:
            pin = (
                run.world_id, run.campaign_id, run.playable_work_object_id,
                run.playable_revision_n, run.playable_work_revision_id, run.playable_content_sha256,
            )
            if pin not in verified:
                _resolve_world_run_pin(conn, run, world_id=canonical_world_id)
                verified.add(pin)

        manifests = repo.list_manifests(conn, [run.run_id for run in runs])
        return [
            WorldPlayRunAggregate(
                run=run,
                manifest=require_persisted_aggregate_integrity(run, manifests.get(run.run_id)),
                world_id=canonical_world_id,
                active_source_title=titles.get(run.playable_work_object_id),
            )
            for run in runs
        ]


def replace_play_run_progress(
    *,
    run_id: UUID | str,
    expected_run_revision: int,
    progress: dict,
) -> PlayRun:
    return _replace_play_run_progress(
        run_id=run_id,
        expected_run_revision=expected_run_revision,
        progress=progress,
        world_id=None,
    )


def replace_world_play_run_progress(
    *,
    world_id: str,
    run_id: UUID | str,
    expected_run_revision: int,
    progress: dict,
    authorize_world: Callable[[], None] | None = None,
    authorize_transaction: Callable | None = None,
) -> WorldPlayRunAggregate:
    result = _replace_play_run_progress(
        run_id=run_id,
        expected_run_revision=expected_run_revision,
        progress=progress,
        world_id=world_id,
        authorize_world=authorize_world,
        authorize_transaction=authorize_transaction,
    )
    if not isinstance(result, WorldPlayRunAggregate):
        raise ApplicationStateIntegrityError(
            "World PlayRun progress update lost its resolved owner"
        )
    return result


def _replace_play_run_progress(
    *,
    run_id: UUID | str,
    expected_run_revision: int,
    progress: dict,
    world_id: str | None,
    authorize_world: Callable[[], None] | None = None,
    authorize_transaction: Callable | None = None,
) -> PlayRun | WorldPlayRunAggregate:
    canonical_run_id = _as_uuid(run_id, field_name="run_id")
    canonical_world_id = None if world_id is None else _require_world_id(world_id)
    expected = _require_positive_revision(
        expected_run_revision, field_name="expected_run_revision"
    )
    dsn = load_runtime_dsn()
    assert_at_head(dsn=dsn)
    with unit_of_work(dsn) as conn:
        # Keep Run-before-pointer order aligned with recoverable Trash.
        run = repo.lock_run(conn, canonical_run_id)
        if run is None:
            raise ApplicationStateNotFoundError(f"Play Run not found: {canonical_run_id}")
        resolved_world_id = (
            None
            if canonical_world_id is None
            else _resolve_world_run_pin(conn, run, world_id=canonical_world_id).world_id
        )
        if canonical_world_id is None:
            _require_campaign_run(run)
        manifest = require_persisted_aggregate_integrity(
            run, repo.get_manifest(conn, canonical_run_id)
        )

        def result(updated_run: PlayRun) -> PlayRun | WorldPlayRunAggregate:
            if resolved_world_id is None:
                return updated_run
            return WorldPlayRunAggregate(
                run=updated_run,
                manifest=manifest,
                world_id=resolved_world_id,
            )

        admitted = _admit_progress_payload(
            progress,
            manifest.manifest,
            run_id=canonical_run_id,
            status_code=422,
            existing_progress=run.progress,
        )
        if authorize_world is not None:
            authorize_world()
        if authorize_transaction is not None:
            authorize_transaction(conn, resolved_world_id)
        if expected == run.run_revision and admitted == run.progress:
            return result(run)
        if expected == run.run_revision - 1 and admitted == run.progress:
            return result(run)
        if expected != run.run_revision:
            raise ApplicationStateConflictError(
                "run_revision does not match the current Play Run"
            )
        _validate_session_fork_transition(run.progress, admitted)
        updated = repo.cas_replace_progress(
            conn,
            run_id=canonical_run_id,
            expected_run_revision=expected,
            progress=admitted,
            updated_at=repo.now_utc(),
        )
        if updated is None:
            raise ApplicationStateConflictError(
                "run_revision does not match the current Play Run"
            )
        return result(updated)


def rebase_play_run(
    *,
    run_id: UUID | str,
    expected_run_revision: int,
    target_playable_revision: int,
    target_playable_content_sha256: str,
) -> PlayRunAggregate:
    result = _rebase_play_run(
        run_id=run_id,
        expected_run_revision=expected_run_revision,
        target_playable_revision=target_playable_revision,
        target_playable_content_sha256=target_playable_content_sha256,
        world_id=None,
    )
    if not isinstance(result, PlayRunAggregate):
        raise ApplicationStateIntegrityError("campaign PlayRun rebase returned a World owner")
    return result


def rebase_world_play_run(
    *,
    world_id: str,
    run_id: UUID | str,
    expected_run_revision: int,
    target_playable_revision: int,
    target_playable_content_sha256: str,
    authorize_world=None,
) -> WorldPlayRunAggregate:
    result = _rebase_play_run(
        run_id=run_id,
        expected_run_revision=expected_run_revision,
        target_playable_revision=target_playable_revision,
        target_playable_content_sha256=target_playable_content_sha256,
        world_id=world_id,
        authorize_world=authorize_world,
    )
    if not isinstance(result, WorldPlayRunAggregate):
        raise ApplicationStateIntegrityError("World PlayRun rebase lost its resolved owner")
    return result


def _rebase_play_run(
    *,
    run_id: UUID | str,
    expected_run_revision: int,
    target_playable_revision: int,
    target_playable_content_sha256: str,
    world_id: str | None,
    authorize_world=None,
) -> PlayRunAggregate | WorldPlayRunAggregate:
    canonical_run_id = _as_uuid(run_id, field_name="run_id")
    canonical_world_id = None if world_id is None else _require_world_id(world_id)
    expected = _require_positive_revision(
        expected_run_revision, field_name="expected_run_revision"
    )
    target_n = _require_positive_revision(
        target_playable_revision, field_name="target_playable_revision"
    )
    dsn = load_runtime_dsn()
    assert_at_head(dsn=dsn)
    with unit_of_work(dsn) as conn:
        # Keep Run-before-pointer order aligned with recoverable Trash.
        run = repo.lock_run(conn, canonical_run_id)
        if run is None:
            raise ApplicationStateNotFoundError(f"Play Run not found: {canonical_run_id}")
        resolved_world_id = (
            None
            if canonical_world_id is None
            else _resolve_world_run_pin(conn, run, world_id=canonical_world_id).world_id
        )
        if canonical_world_id is None:
            _require_campaign_run(run)
        if conn.execute("SELECT 1 FROM play.session_preparation WHERE run_id=%s", (canonical_run_id,)).fetchone() is not None or conn.execute("SELECT 1 FROM combat.run_scene_encounter WHERE run_id=%s", (canonical_run_id,)).fetchone() is not None:
            raise ApplicationStateConflictError("Session with captured encounter preparation cannot be rebased")
        from application_state.play.edition_repository import get_edition
        if get_edition(conn, canonical_run_id, lock=True) is not None:
            raise ApplicationStateConflictError("Run with local content editions cannot be rebased")
        if canonical_world_id is not None:
            require_world_runbook_rebase_source(
                conn,
                run.playable_work_object_id,
                expected_world_id=canonical_world_id,
            )
        manifest = require_persisted_aggregate_integrity(
            run, repo.get_manifest(conn, canonical_run_id)
        )

        def result(
            updated_run: PlayRun, updated_manifest: PlayRunManifest
        ) -> PlayRunAggregate | WorldPlayRunAggregate:
            if resolved_world_id is None:
                return PlayRunAggregate(run=updated_run, manifest=updated_manifest)
            return WorldPlayRunAggregate(
                run=updated_run,
                manifest=updated_manifest,
                world_id=resolved_world_id,
            )

        same_target = (
            run.playable_revision_n == target_n
            and run.playable_content_sha256 == target_playable_content_sha256
        )
        if same_target:
            if run.run_revision == expected:
                return result(run, manifest)
            if (
                run.run_revision == expected + 1
                and run.rebased_from_run_revision == expected
            ):
                return result(run, manifest)
            raise ApplicationStateConflictError(
                "run_revision does not match the current Play Run"
            )
        if expected != run.run_revision:
            raise ApplicationStateConflictError(
                "run_revision does not match the current Play Run"
            )
        if target_n <= run.playable_revision_n:
            raise ApplicationStateConflictError(
                "target_playable_revision must be strictly newer than the current Playable revision"
            )
        admitted = admit_playable_revision(
            conn,
            run.playable_work_object_id,
            target_n,
            target_playable_content_sha256,
            expected_world_id=canonical_world_id,
            require_current=False,
            require_clean=False,
        )
        if canonical_world_id is None and admitted.work_object.campaign_id != run.campaign_id:
            raise ApplicationStateConflictError(
                "workspace campaign_id does not match the Run campaign"
            )
        if (
            canonical_world_id is not None
            and admitted.work_revision.world_id != resolved_world_id
        ):
            raise ApplicationStateConflictError(
                "target Runbook revision does not belong to the Run World"
            )
        now = repo.now_utc()
        document = _derive_manifest_document(
            admitted.work_revision.markdown,
            run_id=canonical_run_id,
            playable_artifact_id=run.playable_work_object_id,
            playable_revision=admitted.work_revision.revision_n,
            playable_content_sha256=admitted.work_revision.content_sha256,
            sealed_at=now,
        )
        _require_same_grammar(manifest.manifest, document, run_id=canonical_run_id)
        _admit_progress_payload(
            run.progress, document, run_id=canonical_run_id, status_code=409
        )
        if authorize_world is not None:
            authorize_world()
        updated = repo.update_run_binding(
            conn,
            run_id=canonical_run_id,
            expected_run_revision=expected,
            playable_revision_n=admitted.work_revision.revision_n,
            playable_work_revision_id=admitted.work_revision.work_revision_id,
            playable_content_sha256=admitted.work_revision.content_sha256,
            rebased_from_run_revision=run.run_revision,
            updated_at=now,
        )
        if updated is None:
            raise ApplicationStateConflictError(
                "run_revision does not match the current Play Run"
            )
        replaced = repo.replace_manifest(
            conn,
            PlayRunManifest(
                run_id=canonical_run_id,
                playable_work_object_id=run.playable_work_object_id,
                playable_revision_n=admitted.work_revision.revision_n,
                playable_work_revision_id=admitted.work_revision.work_revision_id,
                playable_content_sha256=admitted.work_revision.content_sha256,
                manifest=document,
                sealed_at=now,
            ),
        )
        return result(updated, replaced)


def get_play_active_run() -> PlayActiveRun | None:
    dsn = load_runtime_dsn()
    assert_at_head(dsn=dsn)
    with unit_of_work(dsn) as conn:
        active = repo.get_active_run(conn)
        if active is None:
            return None
        run = repo.get_run(conn, active.run_id)
        if run is None:
            raise ApplicationStateIntegrityError(
                "active Play Run pointer references a missing Run"
            )
        if run.world_id is not None:
            if run.campaign_id is not None:
                raise ApplicationStateIntegrityError(
                    "active Play Run has inconsistent owner columns"
                )
            return None
        if run.campaign_id is None or not run.campaign_id.strip():
            raise ApplicationStateIntegrityError(
                "active campaign Play Run is missing its required campaign owner"
            )
        return active


def get_world_play_active_run(*, world_id: str) -> PlayActiveRun | None:
    canonical_world_id = _require_world_id(world_id)
    dsn = load_runtime_dsn()
    assert_at_head(dsn=dsn)
    with unit_of_work(dsn) as conn:
        active = repo.get_active_run(conn, scope_key=f"world:{canonical_world_id}")
        if active is None:
            return None
        run = repo.get_run(conn, active.run_id)
        if run is None:
            raise ApplicationStateIntegrityError(
                "active Play Run pointer references a missing Run"
            )
        try:
            _resolve_world_run_pin(conn, run, world_id=canonical_world_id)
        except ApplicationStateNotFoundError:
            return None
        _readable_aggregate(run, repo.get_manifest(conn, active.run_id))
        return active


def set_play_active_run(run_id: UUID | str) -> PlayActiveRun:
    canonical_run_id = _as_uuid(run_id, field_name="run_id")
    dsn = load_runtime_dsn()
    assert_at_head(dsn=dsn)
    with unit_of_work(dsn) as conn:
        run = repo.lock_run(conn, canonical_run_id)
        if run is None:
            raise ApplicationStateNotFoundError(f"Play Run not found: {canonical_run_id}")
        _require_campaign_run(run)
        require_persisted_aggregate_integrity(run, repo.get_manifest(conn, canonical_run_id))
        current = repo.lock_active_run(conn)
        if current is not None and current.run_id == canonical_run_id:
            return current
        return repo.upsert_active_run(
            conn,
            run_id=canonical_run_id,
            selected_at=repo.now_utc(),
        )


def set_world_play_active_run(
    world_id: str, run_id: UUID | str, *, authorize_world: Callable[[], None] | None = None,
    authorize_transaction: Callable | None = None,
) -> PlayActiveRun:
    canonical_world_id = _require_world_id(world_id)
    canonical_run_id = _as_uuid(run_id, field_name="run_id")
    dsn = load_runtime_dsn()
    assert_at_head(dsn=dsn)
    with unit_of_work(dsn) as conn:
        run = repo.lock_run(conn, canonical_run_id)
        if run is None:
            raise ApplicationStateNotFoundError(f"Play Run not found: {canonical_run_id}")
        _resolve_world_run_pin(conn, run, world_id=canonical_world_id)
        _readable_aggregate(run, repo.get_manifest(conn, canonical_run_id))
        scope_key = f"world:{canonical_world_id}"
        current = repo.lock_active_run(conn, scope_key=scope_key)
        if authorize_world is not None:
            authorize_world()
        if authorize_transaction is not None:
            authorize_transaction(conn, canonical_world_id)
        if current is not None and current.run_id == canonical_run_id:
            active = current
        else:
            active = repo.upsert_active_run(
                conn,
                run_id=canonical_run_id,
                selected_at=repo.now_utc(),
                scope_key=scope_key,
            )
        return active


def clear_play_active_run() -> None:
    dsn = load_runtime_dsn()
    assert_at_head(dsn=dsn)
    with unit_of_work(dsn) as conn:
        repo.delete_active_run(conn)
