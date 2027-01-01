"""Transactional service for durable Combat encounters."""

from __future__ import annotations

import re
import json
from datetime import UTC, datetime
from uuid import UUID, uuid4

from application_state.cli import assert_at_head
from application_state.combat_encounters import repository as repo
from application_state.combat_encounters.rulesets import load_ruleset, ruleset_digest
from application_state.combat_encounters.manual_encounters import (
    AnyCombatRecord, AnyCreateEncounterRequest, AnySaveEncounterRequest,
    CreateManualEncounterRequest, ManualEncounterRecord, SaveManualEncounterRequest,
    empty_manual_draft,
)
from application_state.combat_encounters.manual_profiles import manual_profile_digest
from application_state.combat_encounters.types import (
    CombatEncounterDraft,
    CombatEncounterPickerRecord,
    CombatEncounterRecord,
    CombatWorldIdentity,
    CreateCombatEncounterRequest,
    SaveCombatEncounterRequest,
    SavedCombatMechanicsSnapshot,
)
from application_state.config import load_runtime_dsn
from application_state.errors import (
    ApplicationStateConflictError,
    ApplicationStateNotFoundError,
    ApplicationStateValidationError,
)
from application_state.unit_of_work import unit_of_work

_WORLD_ID = re.compile(r"^[a-z][a-z0-9_-]{0,62}$")


def _world_id(value: str) -> str:
    if not isinstance(value, str) or not _WORLD_ID.fullmatch(value):
        raise ApplicationStateValidationError("world_id must be a canonical managed World id")
    return value


def _encounter_id(value: UUID | str) -> UUID:
    try:
        parsed = value if isinstance(value, UUID) else UUID(str(value))
    except (TypeError, ValueError, AttributeError) as exc:
        raise ApplicationStateValidationError("encounter_id must be a UUID") from exc
    if str(value) != str(parsed):
        raise ApplicationStateValidationError("encounter_id must be a canonical UUID")
    return parsed


def _now() -> datetime:
    return datetime.now(UTC)


def create_encounter(
    *, world_id: str, request: AnyCreateEncounterRequest, placement=None, authorize=None
) -> AnyCombatRecord:
    canonical_world_id = _world_id(world_id)
    if request.position and (not placement or any(
        getattr(placement, k) != getattr(request.position, k) for k in type(request.position).model_fields
    )):
        raise ApplicationStateValidationError("Unverified encounter position")
    if placement:
        if request.campaign_id not in (None, placement.campaign) or request.session not in (None, placement.session):
            raise ApplicationStateValidationError("Encounter conflicts with timeline")
        request = request.model_copy(update={"campaign_id": placement.campaign, "session": placement.session})
    if isinstance(request, CreateManualEncounterRequest):
        now = _now()
        record = ManualEncounterRecord(
            encounter_id=uuid4(), placement=placement, world_id=canonical_world_id,
            campaign_id=request.campaign_id, session=request.session, revision=1,
            ruleset=request.profile, ruleset_digest=manual_profile_digest(request.profile),
            draft=empty_manual_draft(request.profile, request.title),
            created_at=now, updated_at=now,
        )
        dsn = load_runtime_dsn()
        assert_at_head(dsn=dsn)
        with unit_of_work(dsn) as conn:
            saved = repo.insert_encounter(conn, record)
            if authorize:
                authorize()
            return saved
    try:
        ruleset = load_ruleset(request.ruleset_id)
    except ValueError as exc:
        raise ApplicationStateValidationError(str(exc)) from exc
    now = _now()
    record = CombatEncounterRecord(
        encounter_id=uuid4(), placement=placement,
        world_id=canonical_world_id,
        campaign_id=request.campaign_id,
        session=request.session,
        revision=1,
        ruleset=ruleset,
        ruleset_digest=ruleset_digest(ruleset),
        draft=CombatEncounterDraft(title=request.title),
        created_at=now,
        updated_at=now,
    )
    dsn = load_runtime_dsn()
    assert_at_head(dsn=dsn)
    with unit_of_work(dsn) as conn:
        saved = repo.insert_encounter(conn, record)
        if authorize:
            authorize()
        return saved


def get_encounter(*, world_id: str, encounter_id: UUID | str, scope=None) -> AnyCombatRecord:
    canonical_world_id = _world_id(world_id)
    canonical_encounter_id = _encounter_id(encounter_id)
    dsn = load_runtime_dsn()
    assert_at_head(dsn=dsn)
    with unit_of_work(dsn) as conn:
        from application_state.combat_encounters.access import guard
        guard(conn, world_id=canonical_world_id, encounter_id=canonical_encounter_id, scope=scope)
        record = repo.get_encounter(
            conn, encounter_id=canonical_encounter_id, world_id=canonical_world_id
        )
        if record is None:
            raise ApplicationStateNotFoundError(
                f"Combat encounter not found in World {canonical_world_id}"
            )
        _require_integrity(record)
        return record


def list_encounters(*, world_id: str) -> list[AnyCombatRecord]:
    canonical_world_id = _world_id(world_id)
    dsn = load_runtime_dsn()
    assert_at_head(dsn=dsn)
    with unit_of_work(dsn) as conn:
        records = repo.list_encounters(conn, world_id=canonical_world_id)
        for record in records:
            _require_integrity(record)
        return records


def list_encounter_picker(*, world_id: str) -> list[CombatEncounterPickerRecord]:
    canonical_world_id = _world_id(world_id)
    dsn = load_runtime_dsn()
    assert_at_head(dsn=dsn)
    with unit_of_work(dsn) as conn:
        return repo.list_encounter_picker(conn, world_id=canonical_world_id)


def save_encounter(
    *, world_id: str, encounter_id: UUID | str, request: AnySaveEncounterRequest,
    verified_world_identities: dict[str, CombatWorldIdentity] | None = None,
    verified_mechanics_snapshots: dict | None = None,
    verified_player_world: str | None = None,
    verified_rule_actors: dict | None = None,
    scope=None,
    authorize=None,
    verify_pool=None,
    verify_action=None,
) -> AnyCombatRecord:
    canonical_world_id = _world_id(world_id)
    canonical_encounter_id = _encounter_id(encounter_id)
    dsn = load_runtime_dsn()
    assert_at_head(dsn=dsn)
    with unit_of_work(dsn) as conn:
        from application_state.combat_encounters.access import guard
        guard(conn, world_id=canonical_world_id, encounter_id=canonical_encounter_id, scope=scope, for_mutation=True)
        before = repo.get_encounter(
            conn, encounter_id=canonical_encounter_id, world_id=canonical_world_id
        )
        if before is None:
            raise ApplicationStateNotFoundError(
                f"Combat encounter not found in World {canonical_world_id}"
            )
        _require_integrity(before)
        if before.revision != request.expected_revision:
            raise ApplicationStateConflictError("Combat encounter changed since it was opened; reload before saving")
        manual = isinstance(before, ManualEncounterRecord)
        if manual != isinstance(request, SaveManualEncounterRequest):
            raise ApplicationStateValidationError("Save draft version must match the pinned encounter")
        if manual:
            # Validate membership, types, pacing and World against the server's
            # immutable profile, never a client-supplied replacement profile.
            try:
                ManualEncounterRecord.model_validate({
                    **before.model_dump(mode="python"), "draft": request.draft,
                })
            except ValueError as exc:
                raise ApplicationStateValidationError(str(exc)) from exc
        existing = {entity.id: entity for entity in before.draft.entities}
        from application_state.mechanics_revisions.purge import require_available_statblocks
        require_available_statblocks(conn, (
            entity.mechanics_snapshot.locator.statblock_id
            for entity in request.draft.entities
            if entity.id not in existing and entity.mechanics_snapshot is not None
        ))
        if verified_rule_actors and (scope is not None or conn.execute(
            "SELECT 1 FROM combat.scene_template WHERE encounter_id=%s", (canonical_encounter_id,)
        ).fetchone()):
            raise ApplicationStateValidationError("Choose rules creatures in standard Combat")
        new_snapshots = []
        for entity in request.draft.entities:
            prior = existing.get(entity.id)
            if not manual and entity.rule_actor != (
                prior.rule_actor if prior else (verified_rule_actors or {}).get(entity.id)
            ):
                raise ApplicationStateValidationError("Saved rules creature source cannot be changed")
            if not manual and prior is not None and entity.player_sheet != prior.player_sheet:
                raise ApplicationStateValidationError("Saved player revision cannot be changed")
            if not manual and prior is None and (pin := entity.player_sheet) is not None:
                if (pin.native_world_id != verified_player_world or entity.team != "pc"
                        or entity.source != "manual" or entity.world_identity or entity.mechanics_snapshot
                        or entity.provenance or entity.statblock_path or entity.statblock_artifact_id
                        or entity.statblock_title or entity.corpus_fingerprint):
                    raise ApplicationStateValidationError("Invalid player sheet source")
                row = conn.execute(
                    "SELECT sheet->'initiative' FROM public.player_sheet_revision "
                    "WHERE world_id=%s AND native_world_id=%s AND pc_id=%s "
                    "AND revision=%s AND operation_id=%s",
                    (canonical_world_id, pin.native_world_id, pin.pc_id, pin.revision, pin.operation_id),
                ).fetchone()
                if not row or row[0] != pin.initiative_bonus:
                    raise ApplicationStateValidationError("Player revision could not be verified")
            if entity.deleted_mechanics != (prior.deleted_mechanics if prior is not None else None):
                raise ApplicationStateValidationError("Deleted statblock references are managed by the server")
            if entity.mechanics_snapshot is not None and prior is None:
                if isinstance(entity.mechanics_snapshot, SavedCombatMechanicsSnapshot):
                    raise ApplicationStateValidationError("Saved mechanics overrides require explicit adoption for an existing actor")
                if (verified_mechanics_snapshots or {}).get(entity.id) != entity.mechanics_snapshot:
                    raise ApplicationStateValidationError("New mechanics snapshot must be independently verified")
                from application_state.combat_encounters.types import AcceptedCombatMechanicsSnapshot, ConversationVariantCombatSnapshot
                if isinstance(entity.mechanics_snapshot, (AcceptedCombatMechanicsSnapshot, ConversationVariantCombatSnapshot)):
                    if entity.mechanics_snapshot.managed_world_id != canonical_world_id:
                        raise ApplicationStateValidationError("Accepted mechanics belong to a different World")
                    if not manual and (entity.source != "manual" or entity.provenance or entity.statblock_artifact_id or entity.statblock_path or entity.statblock_title or entity.corpus_fingerprint or entity.tags):
                        raise ApplicationStateValidationError("Direct accepted mechanics cannot claim another source")
                else:
                    new_snapshots.append(entity.mechanics_snapshot)
            if prior is not None and entity.mechanics_snapshot != prior.mechanics_snapshot:
                raise ApplicationStateValidationError("Saved combatant mechanics snapshot cannot be changed")
            if prior is not None:
                if entity.world_identity != prior.world_identity:
                    raise ApplicationStateValidationError("Saved combatant source identity cannot be changed")
                if not manual and (entity.world_identity, entity.provenance, entity.statblock_artifact_id,
                    entity.statblock_path, entity.statblock_title, entity.corpus_fingerprint, entity.source) != (
                    prior.world_identity, prior.provenance, prior.statblock_artifact_id,
                    prior.statblock_path, prior.statblock_title, prior.corpus_fingerprint, prior.source):
                    raise ApplicationStateValidationError("Saved combatant source identity cannot be changed")
            elif entity.world_identity is not None:
                if (verified_world_identities or {}).get(entity.id) != entity.world_identity:
                    raise ApplicationStateValidationError("New World combatant identity must be verified")
                if not manual and (entity.source != "manual" or entity.provenance or entity.statblock_artifact_id or entity.statblock_path or entity.statblock_title or entity.corpus_fingerprint or entity.tags):
                    raise ApplicationStateValidationError("World identity alone supplies no statblock mechanics")
        from application_state.world_mechanics.service import verify_current_slots
        verify_current_slots(conn, world_id=canonical_world_id, snapshots=new_snapshots)
        if authorize is not None:
            authorize()
        if not manual and (before.draft.expenditures or
                (request.draft.effects and request.draft.effects.retcon)):
            from .effects import preserve_starts
            preserve_starts(before.draft, request.draft)
        if getattr(request.draft, "effects", None):
            old = before.draft.effects
            prior = {e.id: e for e in old.active if e.activation or e.standard or e.capability} if old else {}
            for e in request.draft.effects.active:
                if e.capability:
                    source = prior.get(e.id)
                    if (manual or not source or not source.capability
                            or source.model_copy(update={"rounds_left":e.rounds_left}) != e
                            or e.rounds_left > source.rounds_left):
                        raise ApplicationStateValidationError("Use the sheet to grant or move an effect")
                if (e.activation or e.standard) and (manual or prior.get(e.id) != e):
                    raise ApplicationStateValidationError("Use the character sheet to activate an ability")
                if e.standard and e.standard.until == "next_end" and request.draft.effects.processed > old.processed:
                    state = request.draft.effects
                    if old.last_start(e.source_id) != e.standard.value or (
                        state.last_start(e.source_id) != e.standard.value
                        and state.latest_actor() != e.source_id
                    ):
                        raise ApplicationStateValidationError("Attack modifier expired")
                if (term := e.activation or e.standard) and term.until in ("turn_end", "next_start"):
                    state = request.draft.effects
                    ticks = state.history.ticks if state.history else []
                    seen = {t.id for t in old.history.ticks} if old.history else set()
                    # Preparing a pending check writes turn.end while the actor
                    # is still on turn. Only actual progression closes movement.
                    if state.processed <= old.processed:
                        continue
                    if term.until == "turn_end" or any(
                        t.id not in seen and t.actor == e.source_id and t.kind == "turn.start"
                        for t in ticks
                    ) or any(a.actor == e.source_id and a not in old.anchors
                             and a.id not in seen for a in state.anchors):
                        raise ApplicationStateValidationError("Activation expired. Reload the turn.")
        if not manual:
            existing={r.id:r for r in before.draft.entities}
            for row in request.draft.entities:
                if row.temp_expires:
                    prior_row=existing.get(row.id)
                    if not prior_row or prior_row.temp_expires != row.temp_expires:
                        raise ApplicationStateValidationError("Only a funded grant sets temporary HP lifetime")
                    if not row.temp_hp or row.temp_hp>prior_row.temp_hp:
                        row.temp_expires=None
        def mechanical_bytes(draft):
            return json.dumps([e.model_dump(mode="json") for e in draft.mechanical_changes], sort_keys=True)
        if not manual and mechanical_bytes(request.draft) != mechanical_bytes(before.draft):
            raise ApplicationStateValidationError("Only the server can write mechanical receipts")
        if not manual and request.draft.funding_history != before.draft.funding_history:
            raise ApplicationStateValidationError("Funding receipts belong to the encounter server")
        if not manual and request.draft.expenditures != before.draft.expenditures:
            raise ApplicationStateValidationError("Action receipts belong to the encounter server")
        if not manual and request.draft.last_cast != before.draft.last_cast:
            raise ApplicationStateValidationError("Cast receipts belong to the encounter server")
        if not manual and before.draft.pools != request.draft.pools:
            if not verify_pool or scope is not None or conn.execute(
                "SELECT 1 FROM combat.scene_template WHERE encounter_id=%s", (canonical_encounter_id,)
            ).fetchone():
                raise ApplicationStateValidationError("Use the saved player sheet to change resources")
            verify_pool(conn, before.draft, request.draft)
        if not manual and verify_action:
            verify_action(conn, before, request.draft)
        saved = repo.cas_replace_draft(
            conn,
            encounter_id=canonical_encounter_id,
            world_id=canonical_world_id,
            expected_revision=request.expected_revision,
            draft=request.draft.model_dump(mode="json", by_alias=True),
            updated_at=_now(),
        )
        if saved is None:
            raise ApplicationStateConflictError(
                "Combat encounter changed since it was opened; reload before saving"
            )
        _require_integrity(saved)
        return saved


def _require_integrity(record: AnyCombatRecord) -> None:
    stored_digest = manual_profile_digest(record.ruleset) if isinstance(record, ManualEncounterRecord) else ruleset_digest(record.ruleset)
    if stored_digest != record.ruleset_digest:
        raise ApplicationStateValidationError("The encounter's stored ruleset digest is invalid")
    # Encounters own the complete immutable ruleset snapshot. Reads validate the
    # snapshot digest and never resolve a saved encounter through a mutable
    # "current" catalog entry.

def assign_placement(*, world_id, encounter_id, expected, placement, authorize, scope=None):
    from application_state.combat_encounters.access import guard
    dsn = load_runtime_dsn()
    assert_at_head(dsn=dsn)
    with unit_of_work(dsn) as conn:
        guard(conn, world_id=world_id, encounter_id=encounter_id, scope=scope, for_mutation=True)
        saved = repo.assign_placement(conn, world_id=world_id, encounter_id=encounter_id,
            expected=expected, placement=placement, now=_now())
        if saved is None:
            raise ApplicationStateConflictError("Reopen the played encounter before placing it")
        _require_integrity(saved)
        authorize()
        return saved
