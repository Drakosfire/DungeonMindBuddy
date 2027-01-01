"""HTTP-boundary orchestration for durable World-owned Combat encounters."""

from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime

from application_state.combat_encounters import service as encounter_state
from application_state.combat_encounters.types import (
    AddGeneratedStatblockRequest,
    AddGeneratedStatblockResponse,
    CombatEncounterDraft,
    CombatEncounterProvenance,
    CombatEncounterPickerRecord,
    CombatEncounterRecord,
    CombatEntity,
    CombatEntityProvenance,
    CombatGroup,
    CombatWorldIdentity,
    CreateCombatEncounterRequest,
    SaveCombatEncounterRequest,
)
from application_state.combat_encounters.manual_encounters import (AnyCombatRecord, AnyCreateEncounterRequest, AnySaveEncounterRequest, ManualEncounterRecord)
from application_state.errors import (
    ApplicationStateConflictError,
    ApplicationStateNotFoundError,
    ApplicationStateValidationError,
)
from apps.live_control_server.config import artifact_data_root, repo_root, session_dir
from apps.live_control_server.services.combat_corpus_sheets import (
    CombatCorpusSheet,
    claims_registered_sheet,
    read_attached_sheet,
)
from apps.live_control_server.services.statblock_view import (
    StatblockViewError,
    read_generated_statblock,
)


def list_world_combat_encounters(*, world_id: str) -> list[AnyCombatRecord]:
    return encounter_state.list_encounters(world_id=world_id)


def list_world_combat_encounter_picker(*, world_id: str) -> list[CombatEncounterPickerRecord]:
    return encounter_state.list_encounter_picker(world_id=world_id)


def create_world_combat_encounter(
    *, world_id: str, request: AnyCreateEncounterRequest
) -> AnyCombatRecord:
    return encounter_state.create_encounter(world_id=world_id, request=request)


def get_world_combat_encounter(
    *, world_id: str, encounter_id: str, scope=None
) -> AnyCombatRecord:
    return encounter_state.get_encounter(world_id=world_id, encounter_id=encounter_id, scope=scope)


def get_world_combat_corpus_sheet(*, world_id: str, encounter_id: str, participant_id: str) -> CombatCorpusSheet:
    record = get_world_combat_encounter(world_id=world_id, encounter_id=encounter_id)
    if isinstance(record, CombatEncounterRecord):
        participant = next((entity for entity in record.draft.entities if entity.id == participant_id), None)
        if participant is not None:
            return read_attached_sheet(world_id=world_id, entity=participant)
    raise ApplicationStateNotFoundError("Participant corpus sheet is unavailable")


def save_world_combat_encounter(
    *, world_id: str, encounter_id: str, request: AnySaveEncounterRequest, scope=None, authorize=None, verify_pool=None
) -> AnyCombatRecord:
    before = get_world_combat_encounter(world_id=world_id, encounter_id=encounter_id, scope=scope)
    if before.revision != request.expected_revision:
        raise ApplicationStateConflictError("Combat encounter changed since it was opened; reload before saving")
    prior_ids = {entity.id for entity in before.draft.entities}
    verified_rule_actors = {}
    if isinstance(request, SaveCombatEncounterRequest):
        from .creature_actions import verify_pin
        for row in request.draft.entities:
            if row.id not in prior_ids and row.rule_actor is not None:
                verified_rule_actors[row.id] = verify_pin(before, row, adding=True)
        for entity in request.draft.entities:
            if entity.id not in prior_ids and claims_registered_sheet(entity):
                read_attached_sheet(world_id=world_id, entity=entity)
    creature_views = {}
    verified = {}
    snapshots = {}
    verified_snapshots = {}
    association_records = None
    from application_state.combat_encounters.types import (
        AcceptedCombatMechanicsSelection, AcceptedCombatMechanicsSnapshot, CombatMechanicsSnapshot,
        ConversationVariantCombatSelection, ConversationVariantCombatSnapshot,
    )
    from apps.live_control_server.services import combat_mechanics, world_creature_selection as creatures
    # Read each distinct exact source once, before the final store lock. The
    # owning draft lock covers the store, so never nest it across selections.
    direct_selections = {(str(e.mechanics_snapshot.draft_id), e.mechanics_snapshot.draft_version)
        for e in request.draft.entities if e.id not in prior_ids
        and isinstance(e.mechanics_snapshot, AcceptedCombatMechanicsSnapshot)}
    prepared = {key: combat_mechanics.prepare_accepted_snapshot(
        world_id=world_id, selection=AcceptedCombatMechanicsSelection(draft_id=key[0], draft_version=key[1]))
        for key in sorted(direct_selections)}
    direct_snapshots = {key: result[1] for key, result in prepared.items()}
    variant_snapshots = {}
    for entity in request.draft.entities:
        identity = entity.world_identity
        if entity.id in prior_ids:
            continue
        if isinstance(entity.mechanics_snapshot, AcceptedCombatMechanicsSnapshot):
            snapshot = entity.mechanics_snapshot
            expected = direct_snapshots[(str(snapshot.draft_id), snapshot.draft_version)]
            if snapshot != expected:
                raise ApplicationStateValidationError("Combat mechanics snapshot differs from verified accepted resource")
            verified_snapshots[entity.id] = expected
        if isinstance(entity.mechanics_snapshot, ConversationVariantCombatSnapshot):
            snapshot = entity.mechanics_snapshot
            selection = ConversationVariantCombatSelection(
                conversation_id=snapshot.conversation_id, turn_id=snapshot.turn_id, review_id=snapshot.review_id,
            )
            if selection not in variant_snapshots:
                variant_snapshots[selection] = combat_mechanics.preview_conversation_variant(
                    world_id=world_id, selection=selection,
                )
            expected = variant_snapshots[selection]
            if snapshot != expected:
                raise ApplicationStateValidationError("Combat variant differs from its exact saved revision")
            verified_snapshots[entity.id] = expected
        if identity is None:
            continue
        if identity.managed_world_id != world_id:
            raise ApplicationStateValidationError("Combatant belongs to a different World")
        key = (identity.graph_revision_id, identity.native_world_id, identity.binding_version)
        if key not in creature_views:
            creature_views[key] = creatures.catalog(world_id, revision_id=identity.graph_revision_id)
        projected = creature_views[key]
        try:
            target = creatures.match_target(identity, projected)
        except ApplicationStateConflictError as exc:
            raise ApplicationStateValidationError(str(exc)) from exc
        expected = CombatWorldIdentity(**target.model_dump(mode='json'))
        verified[entity.id] = expected
        if isinstance(entity.mechanics_snapshot, CombatMechanicsSnapshot):
            from application_state.combat_encounters.types import CombatMechanicsSelection
            snapshot = entity.mechanics_snapshot
            if association_records is None:
                node_ids = {
                    actor.mechanics_snapshot.target.node_id for actor in request.draft.entities
                    if actor.id not in prior_ids and isinstance(actor.mechanics_snapshot, CombatMechanicsSnapshot)
                }
                association_records = combat_mechanics.associations.list_current(world_id=world_id, node_ids=node_ids)
            key = snapshot.association_id
            if key not in snapshots:
                snapshots[key] = combat_mechanics.preview(world_id=world_id,
                    selection=CombatMechanicsSelection(**snapshot.model_dump(include={"association_id","association_version","target"})),
                    records=association_records,creature_view=projected)
            if snapshot != snapshots[key]:
                raise ApplicationStateValidationError("Combat mechanics snapshot differs from verified exact resource")
            verified_snapshots[entity.id] = snapshots[key]
    # Recheck each catalog after the external reads, including the last actor.
    for view in creature_views.values():
        try:
            creatures.require_binding(view)
        except ApplicationStateConflictError as exc:
            raise ApplicationStateValidationError(str(exc)) from exc
    player_world = None
    if isinstance(request, SaveCombatEncounterRequest) and any(
        entity.player_sheet and entity.id not in prior_ids for entity in request.draft.entities
    ):
        from apps.live_control_server.services.native_graph_explorer import _resolve_binding, NativeGraphExplorerError
        try:
            player_world = _resolve_binding(world_id)["native_world_id"]
        except NativeGraphExplorerError as exc:
            raise ApplicationStateValidationError("Player World binding is unavailable") from exc
    # Persist only the independently built server snapshots.
    verified_draft = request.draft.model_copy(update={"entities": [
        entity.model_copy(update={"mechanics_snapshot": verified_snapshots[entity.id]})
        if entity.id in verified_snapshots else entity for entity in request.draft.entities]})
    from .action_economy import draft_activation
    with combat_mechanics.accepted_drafts_guard([result[0] for result in prepared.values()]):
        return encounter_state.save_encounter(
            world_id=world_id, encounter_id=encounter_id,
            request=type(request)(expected_revision=request.expected_revision, draft=verified_draft),
            verified_world_identities=verified, verified_mechanics_snapshots=verified_snapshots, scope=scope,
            verified_player_world=player_world,
            **({'verified_rule_actors': verified_rule_actors} if verified_rule_actors else {}),
            **({"verify_action": draft_activation} if not scope and isinstance(request, SaveCombatEncounterRequest) else {}),
            **({"verify_pool": verify_pool} if verify_pool else {}),
            **({"authorize": authorize} if authorize is not None else {}),
        )


def add_generated_statblock_to_world_combat_encounter(
    *,
    world_id: str,
    encounter_id: str,
    artifact_id: str,
    request: AddGeneratedStatblockRequest,
) -> AddGeneratedStatblockResponse:
    encounter = get_world_combat_encounter(world_id=world_id, encounter_id=encounter_id)
    if isinstance(encounter, ManualEncounterRecord):
        raise ApplicationStateValidationError("Generated AC/HP import is unavailable for manual profiles; attach exact source instead")
    if encounter.revision != request.expected_revision:
        raise ApplicationStateConflictError(
            "Combat encounter changed since it was selected; reload before adding a statblock"
        )
    detail = read_generated_statblock(
        base=session_dir(), root=artifact_data_root(repo_root()), artifact_id=artifact_id
    )
    combat = detail.combat_defaults
    if combat is None:
        raise StatblockViewError("generated statblock combat_defaults are missing")
    base_name = next(
        (
            value.strip()
            for value in (request.name_override, combat.name, detail.title)
            if isinstance(value, str) and value.strip()
        ),
        "Generated Statblock",
    )
    hp = request.hp_override if request.hp_override is not None else combat.hit_points
    max_hp = request.max_hp_override if request.max_hp_override is not None else combat.hit_points
    retrieval = detail.retrieval
    now = datetime.now(UTC).isoformat().replace("+00:00", "Z")
    provenance = CombatEntityProvenance(
        source="generated_statblock_view",
        artifact_id=detail.artifact_id,
        draft_id=detail.draft_id,
        corpus_display_path=detail.corpus_display_path,
        corpus_file_fingerprint=detail.corpus_file_fingerprint,
        retrieval_status=str(retrieval.get("status") or "unknown"),
        retrieval_verified_at=(
            None if retrieval.get("verified_at") is None else str(retrieval.get("verified_at"))
        ),
        added_at=now,
    )
    added: list[CombatEntity] = []
    next_order = max((entity.order for entity in encounter.draft.entities), default=0) + 1
    for index in range(request.count):
        suffix = _copy_suffix(index)
        name = base_name if request.count == 1 else f"{base_name} {suffix}"
        added.append(
            CombatEntity(
                id=f"{_slug(name)}-{uuid.uuid4().hex[:8]}",
                name=name,
                team=request.team,
                order=next_order + index,
                init=request.initiative,
                ac=combat.armor_class,
                hp=hp,
                max_hp=max_hp,
                notes=request.notes
                if request.notes is not None
                else f"Added from generated Statblock View; review warnings: {len(detail.warnings)}.",
                tags=["generated_statblock", "corpus_backed", "statblock_view"],
                statblock_path=detail.corpus_display_path,
                statblock_artifact_id=detail.artifact_id,
                statblock_title=detail.title,
                corpus_fingerprint=detail.corpus_file_fingerprint,
                source="corpus",
                provenance=[provenance],
            )
        )
    entities = list(encounter.draft.entities)
    if request.insert_after_entity_id:
        after = next(
            (index for index, item in enumerate(entities) if item.id == request.insert_after_entity_id),
            None,
        )
        if after is None:
            raise ApplicationStateValidationError(
                "insert_after_entity_id must reference a combatant in this encounter"
            )
        entities[after + 1 : after + 1] = added
    else:
        entities.extend(added)
    entities = [item.model_copy(update={"order": index}) for index, item in enumerate(entities, 1)]
    groups = list(encounter.draft.groups)
    group_key = request.group_key
    if group_key:
        groups.append(
            CombatGroup(
                group_key=group_key,
                label=base_name,
                statblock_path=detail.corpus_display_path,
                member_ids=[entity.id for entity in added],
                collapsed=False,
            )
        )
    draft = CombatEncounterDraft(
        **encounter.draft.model_dump(exclude={"entities", "groups", "provenance"}),
        entities=entities,
        groups=groups,
        provenance=[
            *encounter.draft.provenance,
            CombatEncounterProvenance(
                source="statblock_combat_add",
                artifact_id=detail.artifact_id,
                added_entity_ids=[entity.id for entity in added],
                added_at=now,
            ),
        ],
    )
    updated = save_world_combat_encounter(
        world_id=world_id,
        encounter_id=encounter_id,
        request=SaveCombatEncounterRequest(
            expected_revision=request.expected_revision,
            draft=draft,
        ),
    )
    updated_by_id = {entity.id: entity for entity in updated.draft.entities}
    return AddGeneratedStatblockResponse(
        added_entities=[updated_by_id[entity.id] for entity in added],
        encounter=updated,
    )


def _slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "combatant"


def _copy_suffix(index: int) -> str:
    chars: list[str] = []
    while True:
        chars.append(chr(ord("A") + index % 26))
        index = index // 26 - 1
        if index < 0:
            return "".join(reversed(chars))
