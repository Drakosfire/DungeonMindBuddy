"""Durable Combat encounter API, scoped to a verified managed World."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID
from application_state.combat_encounters import service as encounter_state
from application_state.combat_encounters.placement import Assign
from apps.live_control_server.services import combat_equipment, combat_inventory, combat_placement, combat_items, creature_actions, immediate
from apps.live_control_server.services.combat_illumination import LightQuery
from apps.live_control_server.services.action_economy import Decision, Inspect
from apps.live_control_server.services.combat_cast import Armor, Attempt, Offers, Settlement, Sight, Undo

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, Response

from application_state.combat_encounters.types import (
    AddGeneratedStatblockRequest,
    AddGeneratedStatblockResponse,
    CombatEncounterPickerRecord,
    CombatEncounterRecord,
    CombatMechanicsSelection, CombatMechanicsSnapshot,
    AcceptedCombatMechanicsSelection, AcceptedCombatMechanicsSnapshot,
    ConversationVariantCombatSelection, ConversationVariantCombatSnapshot,
    CreateCombatEncounterRequest,
    SaveCombatEncounterRequest,
)
from application_state.combat_encounters.manual_encounters import AnyCombatRecord, AnyCreateEncounterRequest, AnySaveEncounterRequest
from application_state.errors import ApplicationStateError
from apps.live_control_server.config import managed_world_data_root, repo_root
from apps.live_control_server.services import combat_encounters, combat_mechanics
from apps.live_control_server.services.combat_corpus_sheets import CombatCorpusSheet
from apps.live_control_server.integrations.dungeonmind_statblocks.errors import StatblockIntegrationError
from apps.live_control_server.services.managed_world_graph_projection import (
    WorldGraphProjectionServiceError,
    resolve_managed_world_binding,
)
from apps.live_control_server.services.statblock_draft_store import (
    StatblockDraftNotFoundError,
    UnsafeArtifactIdError,
)
from apps.live_control_server.services.statblock_view import StatblockViewError
from apps.live_control_server.services.threat_draft_store import ThreatDraftStoreError

from apps.live_control_server.services.agent_graph_auth import native_graph_gm_dependency

from apps.live_control_server.services.hosted_native_graph_access import require_combat_encounter_access

router = APIRouter(prefix="/api/live/combat/encounters", tags=["combat-encounters"])
_LOCAL_GM = [Depends(native_graph_gm_dependency)]


def _verified_world(world_id: str) -> str:
    try:
        return resolve_managed_world_binding(
            world_id, root=managed_world_data_root(repo_root())
        ).managed_world_id
    except WorldGraphProjectionServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


def _raise_state_error(exc: ApplicationStateError) -> None:
    raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.get("", response_model=list[AnyCombatRecord])
def list_encounters(world_id: Annotated[str, Query(min_length=1, max_length=63)], request: Request) -> list[dict]:
    require_combat_encounter_access(request, world_id)
    owner = _verified_world(world_id)
    try:
        return [record.model_dump(mode="json") for record in combat_encounters.list_world_combat_encounters(world_id=owner)]
    except ApplicationStateError as exc:
        _raise_state_error(exc)


@router.get("/picker", response_model=list[CombatEncounterPickerRecord])
def list_encounter_picker(
    world_id: Annotated[str, Query(min_length=1, max_length=63)], request: Request
) -> list[CombatEncounterPickerRecord]:
    require_combat_encounter_access(request, world_id)
    owner = _verified_world(world_id)
    try:
        return combat_encounters.list_world_combat_encounter_picker(world_id=owner)
    except ApplicationStateError as exc:
        _raise_state_error(exc)


@router.get("/placements")
def placement_options(request: Request, response: Response, world_id: str):
    from .players import authorized
    require_combat_encounter_access(request, world_id)
    response.headers["Cache-Control"] = "no-store"
    with authorized(request, _verified_world(world_id)) as (principal, scope, version):
        return combat_placement.options(scope, version, principal)


@router.post("/{encounter_id}/inventory")
def placed_inventory(encounter_id: UUID, body: combat_inventory.Request,
                     request: Request, response: Response, world_id: str):
    from .players import authorized
    require_combat_encounter_access(request, world_id)
    owner = _verified_world(world_id)
    response.headers["Cache-Control"] = "no-store"
    with authorized(request, owner) as (principal, scope, version):
        def current():
            return combat_encounters.get_world_combat_encounter(
                world_id=owner, encounter_id=str(encounter_id), scope=body.run)
        saved = _adoption_call(current)
        result = combat_inventory.read(scope, version, principal, saved, body)
        require_combat_encounter_access(request, owner)
        if _adoption_call(current).revision != saved.revision:
            raise HTTPException(409, "Encounter changed. Refresh inventory.")
        return result


@router.post("/{encounter_id}/equipment")
def observe_equipment(encounter_id: UUID, body: combat_equipment.Change,
                      request: Request, response: Response, world_id: str):
    from .players import authorized, check
    require_combat_encounter_access(request, world_id)
    owner = _verified_world(world_id)
    response.headers["Cache-Control"] = "no-store"
    with authorized(request, owner) as (principal, scope, version):
        def recheck():
            require_combat_encounter_access(request, owner)
            check(request, scope, version)
        return _adoption_call(lambda: combat_equipment.handle(
            scope, version, principal, encounter_id, body, recheck))


@router.post("/{encounter_id}/placement", response_model=AnyCombatRecord)
def assign_position(encounter_id: UUID, body: Assign, request: Request, world_id: str):
    from .players import authorized, check
    require_combat_encounter_access(request, world_id)
    owner = _verified_world(world_id)
    with authorized(request, owner) as (principal, scope, version):
        current = combat_placement.options(scope, version, principal)
        placement = combat_placement.resolve(body.position, current)
        def verify():
            require_combat_encounter_access(request, owner)
            check(request, scope, version)
        return _adoption_call(lambda: encounter_state.assign_placement(
            world_id=owner, encounter_id=encounter_id, expected=body.expected_revision,
            placement=placement, authorize=verify, scope=body.run))


@router.post("", response_model=AnyCombatRecord)
def create_encounter_route(
    world_id: Annotated[str, Query(min_length=1, max_length=63)],
    body: AnyCreateEncounterRequest,
    request: Request,
) -> dict:
    require_combat_encounter_access(request, world_id)
    owner = _verified_world(world_id)
    try:
        if body.position:
            from .players import authorized, check
            with authorized(request, owner) as (principal, scope, version):
                placement = combat_placement.resolve(body.position, combat_placement.options(scope, version, principal))
                def verify():
                    require_combat_encounter_access(request, owner)
                    check(request, scope, version)
                return encounter_state.create_encounter(
                    world_id=owner, request=body, placement=placement, authorize=verify,
                ).model_dump(mode="json")
        return combat_encounters.create_world_combat_encounter(
            world_id=owner, request=body
        ).model_dump(mode="json")
    except ApplicationStateError as exc:
        _raise_state_error(exc)


@router.get("/{encounter_id}", response_model=AnyCombatRecord)
def get_encounter_route(
    encounter_id: str,
    world_id: Annotated[str, Query(min_length=1, max_length=63)],
    request: Request,
) -> dict:
    require_combat_encounter_access(request, world_id)
    owner = _verified_world(world_id)
    try:
        return combat_encounters.get_world_combat_encounter(
            world_id=owner, encounter_id=encounter_id
        ).model_dump(mode="json")
    except ApplicationStateError as exc:
        _raise_state_error(exc)


@router.get("/{encounter_id}/participants/{participant_id}/corpus-sheet", response_model=CombatCorpusSheet)
def get_encounter_corpus_sheet_route(
    encounter_id: str,
    participant_id: Annotated[str, Path(min_length=1, max_length=128)],
    world_id: Annotated[str, Query(min_length=1, max_length=63)],
    request: Request,
    response: Response,
) -> CombatCorpusSheet:
    require_combat_encounter_access(request, world_id)
    owner = _verified_world(world_id)
    response.headers["Cache-Control"] = "private, no-store"
    try:
        return combat_encounters.get_world_combat_corpus_sheet(
            world_id=owner, encounter_id=encounter_id, participant_id=participant_id,
        )
    except ApplicationStateError as exc:
        _raise_state_error(exc)


@router.put("/{encounter_id}", response_model=AnyCombatRecord)
def save_encounter_route(
    encounter_id: str,
    world_id: Annotated[str, Query(min_length=1, max_length=63)],
    body: AnySaveEncounterRequest,
    request: Request,
) -> dict:
    require_combat_encounter_access(request, world_id)
    owner = _verified_world(world_id)
    try:
        from apps.live_control_server.services.live_pool import verify
        return combat_encounters.save_world_combat_encounter(
            world_id=owner, encounter_id=encounter_id, request=body,
            **({"verify_pool": lambda conn, old, new: verify(request, owner, conn, old, new)}
               if getattr(body.draft, "pools", None) else {})
        ).model_dump(mode="json")
    except ThreatDraftStoreError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    except StatblockIntegrationError as exc:
        raise HTTPException(status_code=503, detail="Exact accepted mechanics are unavailable") from exc
    except WorldGraphProjectionServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    except ApplicationStateError as exc:
        _raise_state_error(exc)


@router.post(
    "/{encounter_id}/statblocks/{artifact_id}",
    response_model=AddGeneratedStatblockResponse, dependencies=_LOCAL_GM)
def add_generated_statblock_route(
    encounter_id: str,
    artifact_id: str,
    world_id: Annotated[str, Query(min_length=1, max_length=63)],
    body: AddGeneratedStatblockRequest,
) -> dict:
    owner = _verified_world(world_id)
    try:
        return combat_encounters.add_generated_statblock_to_world_combat_encounter(
            world_id=owner,
            encounter_id=encounter_id,
            artifact_id=artifact_id,
            request=body,
        ).model_dump(mode="json")
    except ApplicationStateError as exc:
        _raise_state_error(exc)
    except UnsafeArtifactIdError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except StatblockDraftNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except StatblockViewError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=getattr(exc, "status_code", 422), detail=str(exc)) from exc


@router.post("/world-mechanics/preview", response_model=CombatMechanicsSnapshot)
def preview_mechanics(
    world_id: Annotated[str, Query(min_length=1, max_length=63)],
    body: CombatMechanicsSelection,
    request: Request,
):
    require_combat_encounter_access(request, world_id)
    owner = _verified_world(world_id)
    try:
        return combat_mechanics.preview(world_id=owner, selection=body)
    except ApplicationStateError as exc:
        _raise_state_error(exc)
    except WorldGraphProjectionServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    except ThreatDraftStoreError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    except StatblockIntegrationError as exc:
        raise HTTPException(status_code=503, detail="Exact accepted mechanics are unavailable") from exc


@router.post("/conversation-variant/preview", response_model=ConversationVariantCombatSnapshot)
def preview_conversation_variant(
    world_id: Annotated[str, Query(min_length=1, max_length=63)],
    body: ConversationVariantCombatSelection,
    request: Request,
):
    require_combat_encounter_access(request, world_id)
    try:
        return combat_mechanics.preview_conversation_variant(
            world_id=_verified_world(world_id), selection=body,
        )
    except ApplicationStateError as exc:
        _raise_state_error(exc)


@router.post("/accepted-mechanics/preview", response_model=AcceptedCombatMechanicsSnapshot)
def preview_accepted_mechanics(
    world_id: Annotated[str, Query(min_length=1, max_length=63)],
    body: AcceptedCombatMechanicsSelection,
    request: Request,
):
    require_combat_encounter_access(request, world_id)
    owner = _verified_world(world_id)
    try:
        return combat_mechanics.preview_accepted(world_id=owner, selection=body)
    except ApplicationStateError as exc:
        _raise_state_error(exc)
    except ThreatDraftStoreError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    except StatblockIntegrationError as exc:
        raise HTTPException(status_code=503, detail="Exact accepted mechanics are unavailable") from exc


from application_state.combat_encounters import adoption
from application_state.combat_encounters.adoption_types import (
    AdoptConversationPortraitRequest, AdoptMechanicsRequest, AdoptionOutcome, AdoptionPreview,
    ConversationPortraitPreview, ConversationPortraitSelection, SavedMechanicsPreviewRequest, AdoptionHistoryPage,
)
from apps.live_control_server.services import combat_variant_portrait


def _adoption_call(action):
    try:return action()
    except ApplicationStateError as exc:_raise_state_error(exc)
    except ThreatDraftStoreError as exc:raise HTTPException(status_code=exc.status_code,detail=str(exc)) from exc
    except StatblockIntegrationError as exc:raise HTTPException(status_code=503,detail='Exact saved mechanics are unavailable') from exc


@router.post('/saved-mechanics/preview', response_model=AdoptionPreview | ConversationPortraitPreview)
def preview_saved_mechanics_route(
    world_id: Annotated[str, Query(min_length=1, max_length=63)],
    body: SavedMechanicsPreviewRequest | ConversationPortraitSelection,
    request: Request,
):
    require_combat_encounter_access(request, world_id)
    owner=_verified_world(world_id)
    if isinstance(body, ConversationPortraitSelection):
        return _adoption_call(lambda: combat_variant_portrait.preview(world_id=owner, selection=body))
    return _adoption_call(lambda:combat_mechanics.preview_saved_override(world_id=owner,draft_id=body.draft_id,locator=body.locator))


@router.post('/{encounter_id}/mechanics-adoptions',response_model=AdoptionOutcome)
def adopt_mechanics_route(encounter_id:UUID,world_id:Annotated[str,Query(min_length=1,max_length=63)],body:AdoptMechanicsRequest | AdoptConversationPortraitRequest,request:Request):
    require_combat_encounter_access(request, world_id)
    owner=_verified_world(world_id)
    if isinstance(body, AdoptConversationPortraitRequest):
        return _adoption_call(lambda: combat_variant_portrait.adopt(world_id=owner, encounter_id=encounter_id, request=body))
    return _adoption_call(lambda:combat_mechanics.adopt_saved_override(world_id=owner,encounter_id=encounter_id,request=body))


@router.post('/{encounter_id}/mechanics-adoptions:cancel',response_model=AdoptionOutcome)
def cancel_mechanics_adoption_route(encounter_id:UUID,world_id:Annotated[str,Query(min_length=1,max_length=63)],body:AdoptMechanicsRequest | AdoptConversationPortraitRequest,request:Request):
    require_combat_encounter_access(request, world_id)
    owner=_verified_world(world_id)
    return _adoption_call(lambda:adoption.cancel(world_id=owner,encounter_id=encounter_id,request=body))


@router.get('/{encounter_id}/mechanics-adoptions/{operation_id}',response_model=AdoptionOutcome|None)
def inspect_mechanics_adoption_route(encounter_id:UUID,operation_id:UUID,world_id:Annotated[str,Query(min_length=1,max_length=63)],request:Request):
    require_combat_encounter_access(request, world_id)
    owner=_verified_world(world_id)
    return _adoption_call(lambda:adoption.inspect(world_id=owner,encounter_id=encounter_id,operation_id=operation_id))


@router.get('/{encounter_id}/mechanics-adoptions',response_model=AdoptionHistoryPage)
def mechanics_adoption_history_route(
    encounter_id: UUID,
    world_id: Annotated[str, Query(min_length=1, max_length=63)],
    request: Request,
    before_operation_id: UUID | None = None,
    limit: int = Query(default=20, ge=1, le=100),
):
    require_combat_encounter_access(request, world_id)
    owner=_verified_world(world_id)
    return _adoption_call(lambda:adoption.history(world_id=owner,encounter_id=encounter_id,before_operation_id=before_operation_id,limit=limit))


@router.get("/{encounter_id}/effect-history")
def saved_effect_history(encounter_id: UUID, world_id: Annotated[str, Query(min_length=1, max_length=63)],
                         request: Request, response: Response):
    from apps.live_control_server.services.combat_time_projection import project
    require_combat_encounter_access(request, world_id)
    record = _adoption_call(lambda: combat_encounters.get_world_combat_encounter(
        world_id=_verified_world(world_id), encounter_id=str(encounter_id)))
    result = _adoption_call(lambda: project(record))
    require_combat_encounter_access(request, world_id)
    response.headers["Cache-Control"] = "no-store"
    return result


@router.post("/{encounter_id}/cast")
def cast_spell(encounter_id: UUID, body: Inspect | Decision | immediate.standard_actions.Use | immediate.standard_actions.Inspect | immediate.Inspect | immediate.funding.Use | immediate.activations.Use | immediate.Decline | combat_items.Use | creature_actions.Roster | creature_actions.Strike | LightQuery | Armor | Attempt | Offers | Settlement | Sight | Undo, request: Request,
               world_id: Annotated[str, Query(min_length=1, max_length=63)]) -> dict:
    from .players import authorized, check
    from apps.live_control_server.services.combat_cast import handle
    require_combat_encounter_access(request, world_id)
    with authorized(request, _verified_world(world_id)) as (principal, scope, version):
        def recheck():
            require_combat_encounter_access(request, world_id)
            check(request, scope, version)
        if isinstance(body,(immediate.Inspect,immediate.standard_actions.Use,immediate.standard_actions.Inspect,immediate.funding.Use,immediate.activations.Use,immediate.Decline)):
            return immediate.handle(scope,version,encounter_id,body,recheck,principal)
        if isinstance(body, (creature_actions.Roster, creature_actions.Strike)):
            return creature_actions.handle(scope, version, principal, encounter_id, body, recheck)
        if isinstance(body, combat_items.Use):
            return combat_items.handle(scope,version,principal,encounter_id,body,recheck)
        if isinstance(body, LightQuery):
            from apps.live_control_server.services.combat_cast import saved_light
            return saved_light(scope, version, principal, encounter_id, body, recheck)
        return handle(scope, principal.subject, encounter_id, body, recheck, binding_version=version, principal=principal)
