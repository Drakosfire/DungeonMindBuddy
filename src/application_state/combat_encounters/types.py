"""Validated immutable-record and mutable-draft types for Combat encounters."""

from __future__ import annotations

from .placement import Placement, Position

import json
import hashlib
import re
from copy import deepcopy
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from application_state.combat_encounters.effects import EncounterEffects
from application_state.combat_encounters.rulesets import CombatRulesetConfig
from application_state.mechanics_revisions.types import PDF_REVIEW_PROVENANCE
from application_state.world_mechanics.types import MechanicsLocator

_WORLD_ID = re.compile(r"^[a-z][a-z0-9_-]{0,62}$")
_MAX_DRAFT_BYTES = 700 * 1024


def _campaign_id_not_blank(value: str | None) -> str | None:
    if value is not None and not value.strip():
        raise ValueError("campaign_id must not be blank")
    return value


class CombatEntityProvenance(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    source: Literal["generated_statblock_view"]
    artifact_id: str = Field(min_length=1, max_length=256)
    draft_id: str | None = Field(default=None, max_length=256)
    corpus_display_path: str | None = Field(default=None, max_length=1024)
    corpus_file_fingerprint: str | None = Field(default=None, max_length=128)
    retrieval_status: str | None = Field(default=None, max_length=96)
    retrieval_verified_at: str | None = Field(default=None, max_length=96)
    added_at: str = Field(min_length=1, max_length=96)
    hydration_contract: Literal["combat_defaults"] = "combat_defaults"


class CombatEncounterProvenance(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    source: Literal["statblock_combat_add"]
    artifact_id: str = Field(min_length=1, max_length=256)
    added_entity_ids: list[str] = Field(min_length=1, max_length=20)
    added_at: str = Field(min_length=1, max_length=96)


class CombatWorldIdentity(BaseModel):
    """Historical World identity only; supplies no combat mechanics."""
    model_config = ConfigDict(extra="forbid", frozen=True)

    managed_world_id: str
    native_world_id: str
    binding_version: int = Field(gt=0)
    graph_revision_id: str
    node_id: str
    label: str
    kind: str
    role: str
    campaign_scope: str | None


class CombatMechanicsSelection(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    association_id: UUID
    association_version: int = Field(gt=0)
    target: CombatWorldIdentity


class CombatMechanicsSnapshot(CombatMechanicsSelection):
    locator: MechanicsLocator
    resource: dict
    snapshot_digest: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")

    @staticmethod
    def digest_payload(payload: dict) -> str:
        body = json.dumps(payload, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        return "sha256:" + hashlib.sha256(body.encode()).hexdigest()

    @model_validator(mode="after")
    def integrity(self):
        return _snapshot_integrity(self)


class AcceptedCombatMechanicsSelection(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    draft_id: UUID
    draft_version: int = Field(gt=0)


class AcceptedCombatMechanicsSnapshot(AcceptedCombatMechanicsSelection):
    origin: Literal["world_accepted_mechanics_v1"]
    managed_world_id: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,62}$")
    acceptance_operation_id: str = Field(min_length=1)
    acceptance_request_digest: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")
    accepted_from_draft_version: int = Field(gt=0)
    accepted_from_candidate_id: str | None
    locator: MechanicsLocator
    resource: dict
    snapshot_digest: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")

    digest_payload = staticmethod(CombatMechanicsSnapshot.digest_payload)

    @model_validator(mode="after")
    def integrity(self):
        return _snapshot_integrity(self)


class ConversationVariantCombatSelection(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    conversation_id: UUID
    turn_id: UUID
    review_id: UUID


class ConversationVariantCombatSnapshot(ConversationVariantCombatSelection):
    origin: Literal["conversation_variant_mechanics_v1"]
    managed_world_id: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,62}$")
    locator: MechanicsLocator
    resource: dict
    snapshot_digest: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")
    digest_payload = staticmethod(CombatMechanicsSnapshot.digest_payload)

    @model_validator(mode="after")
    def integrity(self):
        return _snapshot_integrity(self)


class SavedCombatMechanicsSnapshot(BaseModel):
    """An explicit encounter override, not a replacement World association."""
    model_config = ConfigDict(extra="forbid", frozen=True)
    origin: Literal["buddy_saved_mechanics_override_v1"]
    managed_world_id: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,62}$")
    draft_id: UUID
    origin_acceptance_operation_id: str = Field(min_length=1)
    revision_operation_id: UUID | None
    locator: MechanicsLocator
    resource: dict
    snapshot_digest: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")
    digest_payload = staticmethod(CombatMechanicsSnapshot.digest_payload)

    @model_validator(mode="after")
    def integrity(self):
        return _snapshot_integrity(self)


def _restore_pdf_coordinate_types(payload: dict) -> None:
    provenance = payload["resource"].get("provenance")
    accepted = provenance.get("accepted_through") if isinstance(provenance, dict) else None
    review = accepted.get(PDF_REVIEW_PROVENANCE) if isinstance(accepted, dict) else None
    regions = review.get("regions") if isinstance(review, dict) else None
    if not isinstance(regions, list):
        return
    for region in regions:
        if not isinstance(region, dict):
            continue
        for edge in ("top", "left", "right", "bottom"):
            value = region.get(edge)
            # JSON round-trips through JavaScript erase the decimal in 0.0 and 1.0.
            if type(value) is int and value in (0, 1):
                region[edge] = float(value)


def _snapshot_integrity(self):
    payload = self.model_dump(mode="json", exclude={"snapshot_digest"})
    if self.snapshot_digest != self.digest_payload(payload):
        restored = deepcopy(payload)
        _restore_pdf_coordinate_types(restored)
        if self.snapshot_digest != self.digest_payload(restored):
            raise ValueError("Combat mechanics snapshot digest is invalid")
    canonical = self.resource.get("canonical_definition")
    if not isinstance(canonical, str) or "sha256:" + hashlib.sha256(canonical.encode()).hexdigest() != self.locator.definition_digest:
        raise ValueError("Combat mechanics canonical digest is invalid")
    if json.loads(canonical) != self.resource.get("definition"):
        raise ValueError("Combat mechanics definition differs from canonical text")
    fields = ("statblock_id", "revision_id", "contract", "contract_version", "definition_digest")
    if any(self.resource.get(field) != getattr(self.locator, field) for field in fields):
        raise ValueError("Combat mechanics resource identity is invalid")
    receipt = self.resource.get("validation_receipt")
    if not isinstance(receipt, dict) or receipt.get("definition_digest") != self.locator.definition_digest:
        raise ValueError("Combat mechanics receipt identity is invalid")
    return self


class DeletedCombatMechanics(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    statblock_id: str = Field(pattern=r"^sb_[a-z0-9]+$")
    revision_id: str = Field(pattern=r"^rev_[a-z0-9]+$")


class PlayerSheetPin(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    native_world_id: str = Field(min_length=1, max_length=256)
    pc_id: str = Field(min_length=1, max_length=256)
    revision: int = Field(strict=True, ge=1, le=2147483647)
    operation_id: UUID
    initiative_bonus: int | None = Field(strict=True, ge=-99999, le=99999)


class CompanionLink(BaseModel):
    model_config = ConfigDict(extra="forbid")

    controller_id: str = Field(min_length=1, max_length=128)
    initiative: Literal["after", "independent"]


class CompanionLine(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    label: str = Field(min_length=1, max_length=100)
    text: str = Field(min_length=1, max_length=512)


class CompanionCard(BaseModel):
    """Encounter-local reference only. Never authorizes mechanics or sheet reads."""
    model_config = ConfigDict(extra="forbid", strict=True)
    kind: str = Field(min_length=1, max_length=100)
    source: str = Field(min_length=1, max_length=160)
    definition: str = Field(pattern=r"^[a-f0-9]{64}$")
    version: str = Field(pattern=r"^[a-f0-9]{64}$")
    effect_id: str = Field(min_length=1, max_length=128)
    lines: list[CompanionLine] = Field(min_length=1, max_length=24)


class RuleActorPin(BaseModel):
    """An explicitly selected definition in an immutable rules release."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    release: str = Field(pattern=r"^[0-9a-f]{64}$")
    definition: str = Field(pattern=r"^[a-z0-9_]+$", max_length=128)


class CombatEntity(BaseModel):
    rule_actor: RuleActorPin | None = Field(default=None, exclude_if=lambda value: value is None)
    companion_card: CompanionCard | None = Field(default=None, exclude_if=lambda value: value is None)
    companion: CompanionLink | None = Field(default=None, exclude_if=lambda value: value is None)

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=128)
    name: str = Field(min_length=1, max_length=160)
    team: Literal["pc", "ally", "enemy", "neutral"] = "enemy"
    order: int = Field(ge=1, le=1000)
    init: int | None = Field(default=None, ge=-999, le=999)
    ac: int | str | None = None
    hp: int | str | None = None
    max_hp: int | str | None = None
    temp_expires: Literal["finish_long_rest"] | None = Field(None,exclude_if=lambda v:v is None)
    temp_hp: int = Field(default=0, ge=0, le=999999)
    defeated: bool = False
    waiting_to_enter: bool = Field(default=False, strict=True, exclude_if=lambda value: not value)
    notes: str = Field(default="", max_length=4096)
    conditions: list[str] = Field(default_factory=list, max_length=32)
    tags: list[str] = Field(default_factory=list, max_length=32)
    statblock_path: str | None = Field(default=None, max_length=1024)
    statblock_artifact_id: str | None = Field(default=None, max_length=256)
    statblock_title: str | None = Field(default=None, max_length=256)
    corpus_fingerprint: str | None = Field(default=None, max_length=128)
    source: Literal["corpus", "generated_pending", "manual", "imported"] = "manual"
    player_sheet: PlayerSheetPin | None = Field(default=None, exclude_if=lambda value: value is None)
    world_identity: CombatWorldIdentity | None = None
    mechanics_snapshot: CombatMechanicsSnapshot | AcceptedCombatMechanicsSnapshot | SavedCombatMechanicsSnapshot | ConversationVariantCombatSnapshot | None = None

    deleted_mechanics: DeletedCombatMechanics | None = Field(default=None, exclude_if=lambda value: value is None)

    @model_validator(mode="after")
    def _mechanics_target(self):
        if self.rule_actor is not None and (
            self.source != "manual" or self.player_sheet or self.mechanics_snapshot
            or self.world_identity or self.deleted_mechanics or self.companion_card
            or self.provenance or self.statblock_artifact_id or self.statblock_title
            or self.statblock_path or self.corpus_fingerprint
        ):
            raise ValueError("Rules creatures require a separate source")
        if self.companion_card and (self.player_sheet or self.mechanics_snapshot or self.source != "manual" or self.world_identity):
            raise ValueError("Companion references require a separate manual row")
        if self.deleted_mechanics is not None and self.mechanics_snapshot is not None:
            raise ValueError("Deleted combat mechanics cannot retain a statblock snapshot")
        if isinstance(self.mechanics_snapshot, ConversationVariantCombatSnapshot) and self.world_identity is not None:
            raise ValueError("Conversation variant cannot claim a different World creature identity")
        if isinstance(self.mechanics_snapshot, CombatMechanicsSnapshot) and self.world_identity != self.mechanics_snapshot.target:
            raise ValueError("Combat mechanics require the same exact World identity")
        if isinstance(self.mechanics_snapshot, SavedCombatMechanicsSnapshot) and self.world_identity is not None and self.world_identity.managed_world_id != self.mechanics_snapshot.managed_world_id:
            raise ValueError("Saved mechanics override belongs to another World")
        return self
    provenance: list[CombatEntityProvenance] = Field(default_factory=list, max_length=16)

    @field_validator("id", "name", mode="before")
    @classmethod
    def _trim_identity(cls, value: object) -> object:
        if isinstance(value, str) and value != value.strip():
            raise ValueError("combatant identity fields must not have surrounding whitespace")
        return value

    @field_validator("conditions", "tags")
    @classmethod
    def _validate_labels(cls, values: list[str]) -> list[str]:
        if any(not item.strip() or len(item) > 80 for item in values):
            raise ValueError("combatant labels must be non-empty and at most 80 characters")
        if len(values) != len(set(values)):
            raise ValueError("combatant labels must be unique")
        return values

    @field_validator("ac", "hp", "max_hp", mode="before")
    @classmethod
    def _bound_manual_stat(cls, value: object) -> int | str | None:
        if isinstance(value, bool):
            raise ValueError("combat stats cannot be booleans")  # noqa: TRY004 - Pydantic field validation expects ValueError.
        if isinstance(value, str) and len(value) > 64:
            raise ValueError("manual combat stats must be at most 64 characters")
        if isinstance(value, int) and (value < -999999 or value > 999999):
            raise ValueError("combat stats must be within supported bounds")
        return value


class CombatGroup(BaseModel):
    model_config = ConfigDict(extra="forbid")

    group_key: str = Field(min_length=1, max_length=128)
    label: str = Field(min_length=1, max_length=160)
    statblock_path: str | None = Field(default=None, max_length=1024)
    member_ids: list[str] = Field(min_length=1, max_length=100)
    collapsed: bool = False


class PoolReceipt(BaseModel):
    unrecorded: bool = Field(default=False, exclude_if=lambda v: not v)
    spent_turn: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$", exclude_if=lambda v: v is None)
    model_config = ConfigDict(extra="forbid", strict=True)
    native: str = Field(min_length=1, max_length=256)
    pc: str = Field(min_length=1, max_length=256)
    pool: str = Field(min_length=1, max_length=80)
    actor: str = Field(min_length=1, max_length=128)
    reading: str = Field(pattern="^[0-9a-f]{64}$")
    sequence: int = Field(ge=1, le=2147483647)
    remaining: int = Field(ge=0, le=999)
    operation: Literal["cast", "rest", "set"]
    starting: int = Field(ge=0, le=999)

    def key(self):
        return self.native, self.pc, self.pool


class BeforeHit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    hp: int
    temp_expires: Literal["finish_long_rest"] | None = Field(None,exclude_if=lambda v:v is None)
    temp_hp: int
    conditions: list[str]
    defeated: bool


class AreaNotice(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    kind: Literal["audible", "push_unsecured_inside_away"]
    feet: int = Field(ge=1, le=99999)


class ForcedMove(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    kind: Literal["push_away"]
    target: str = Field(min_length=1, max_length=128)
    feet: int = Field(ge=1, le=99999)


class DamageOccurrence(BaseModel):
    """Ordinal in the original proposal, including any intervening misses."""
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    index: int = Field(ge=0, le=6)
    source: str = Field(min_length=1, max_length=128)
    target: str = Field(min_length=1, max_length=128)
    taken: int = Field(gt=0, le=2147483647)


class CastReceipt(BaseModel):
    ability: str | None = Field(default=None, min_length=1, max_length=160, exclude_if=lambda v: v is None)
    item_pc: str | None = Field(default=None, min_length=1,max_length=256,exclude_if=lambda v:v is None)
    impacts: list[DamageOccurrence] = Field(default_factory=list, max_length=7, exclude_if=lambda v: not v)
    consequences: list[AreaNotice | ForcedMove] = Field(default_factory=list, max_length=8, exclude_if=lambda v: not v)
    payment: PoolReceipt | None = Field(default=None, exclude_if=lambda v: v is None)
    model_config = ConfigDict(extra="forbid")
    cast: UUID
    revision: int = Field(gt=0)
    request: str = Field(pattern=r"^[a-f0-9]{64}$")
    receipt: str = Field(pattern=r"^[a-f0-9]{64}$")
    artifact: str = Field(pattern=r"^[a-f0-9]{64}$")
    before: dict[str, BeforeHit] = Field(max_length=7)
    effects: EncounterEffects | None
    undone: bool
    hits: int
    damage: int

    @model_validator(mode="after")
    def verify_impacts(self):
        if self.impacts:
            # Receipts survive later roster edits. Check the original before-images.
            indexes = [event.index for event in self.impacts]
            if (
                self.undone or indexes != sorted(set(indexes))
                or len({event.source for event in self.impacts}) != 1
                or any(event.target not in self.before for event in self.impacts)
                or sum(event.taken for event in self.impacts) != self.damage
            ):
                raise ValueError("Invalid cast damage occurrences")
        return self


class Expenditure(BaseModel):
    """Window and source are server-owned. Corrections preserve prior receipts."""
    own: str
    turn: str
    model_config = ConfigDict(extra="forbid",strict=True)
    actor: str = Field(min_length=1,max_length=128)
    event: str = Field(min_length=1)
    pool: str = Field(min_length=1)
    window: str = Field(min_length=1)
    units: int = Field(ge=0)
    operation: str = ""
    parent: str | None = None
    resource: str | None = None
    capacity: int = Field(default=0,ge=0)
    sequence: int = Field(default=0,ge=0)
    ruling: str | None = None
    voided: bool = False


class FundingEvent(BaseModel):
    revision: int
    model_config = ConfigDict(extra="forbid")
    cast: UUID
    actor: str
    label: str
    choice: str | None
    occurrence: str | None
    sources: list[str]
    round: int
    cursor: int
    placement: Placement
    receipts: list[PoolReceipt]
    unknown: list[str]
    elapsed: int | None
    face: int | None
    undone: bool = False


class MechanicalChange(BaseModel):
    """Server-only outcome, scoped to one saved encounter occurrence."""
    model_config = ConfigDict(extra="forbid", strict=True)
    occurrence: str = Field(min_length=1,max_length=128)
    request: str = Field(pattern="^[0-9a-f]{64}$")
    proof: str = Field(pattern="^[0-9a-f]{64}$")
    revision: int = Field(ge=1)
    actor: str = Field(min_length=1,max_length=128)
    subject: str = Field(min_length=1,max_length=128)
    source: str = Field(min_length=1,max_length=128)
    before: dict[str,int | bool | str | list[str] | None]
    after: dict[str,int | bool | str | list[str] | None]
    result: dict[str,int | bool | str]
    undone: bool = False


class CombatEncounterDraft(BaseModel):
    mechanical_changes: list[MechanicalChange] = Field(default_factory=list, exclude_if=lambda v: not v)
    funding_history: list[FundingEvent] = Field(default_factory=list, exclude_if=lambda v: not v)
    expenditures: list[Expenditure] = Field(default_factory=list, exclude_if=lambda v: not v)
    last_cast: CastReceipt | None = Field(default=None, exclude_if=lambda v: v is None)
    pools: list[PoolReceipt] = Field(default_factory=list, max_length=256, exclude_if=lambda v: not v)
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    schema_: Literal["dmb_combat_encounter_draft_v1"] = Field(
        default="dmb_combat_encounter_draft_v1", alias="schema"
    )
    title: str = Field(min_length=1, max_length=160)
    round: int = Field(default=1, ge=1, le=9999)
    active_turn_entity_id: str | None = Field(default=None, max_length=128)
    round_start_entity_id: str | None = Field(default=None, max_length=128)
    queue_model: Literal["circular_barrel_v1"] = "circular_barrel_v1"
    effects: EncounterEffects | None = Field(default=None, exclude_if=lambda value: value is None)
    entities: list[CombatEntity] = Field(default_factory=list, max_length=100)
    groups: list[CombatGroup] = Field(default_factory=list, max_length=100)
    provenance: list[CombatEncounterProvenance] = Field(default_factory=list, max_length=100)

    @field_validator("title")
    @classmethod
    def _trim_title(cls, value: str) -> str:
        if value != value.strip():
            raise ValueError("encounter title must not have surrounding whitespace")
        return value

    @model_validator(mode="after")
    def _references_resolve(self) -> CombatEncounterDraft:
        if len({r.key() for r in self.pools}) != len(self.pools):
            raise ValueError("Duplicate pool receipt")
        ids = [entity.id for entity in self.entities]
        if len(ids) != len(set(ids)):
            raise ValueError("combatant IDs must be unique")
        orders = [entity.order for entity in self.entities]
        if len(orders) != len(set(orders)):
            raise ValueError("combatant order values must be unique")
        id_set = set(ids)
        controllers = {actor.id for actor in self.entities if actor.companion is None}
        if any(actor.companion and actor.companion.controller_id not in controllers for actor in self.entities):
            raise ValueError("companions require a top-level controller in this encounter")
        if self.effects is not None:
            self.effects.check_roster(id_set)
            self.effects.check_retcon(self.active_turn_entity_id, self.round)
        if self.active_turn_entity_id is not None and self.active_turn_entity_id not in id_set:
            raise ValueError("active turn must reference a combatant in this encounter")
        if any(entity.waiting_to_enter and entity.id == self.active_turn_entity_id for entity in self.entities):
            raise ValueError("a waiting combatant cannot have the active turn")
        if self.round_start_entity_id is not None and self.round_start_entity_id not in id_set:
            raise ValueError("round start must reference a combatant in this encounter")
        seen_group_members: set[str] = set()
        group_keys = [group.group_key for group in self.groups]
        if len(group_keys) != len(set(group_keys)):
            raise ValueError("group keys must be unique")
        for group in self.groups:
            if len(group.member_ids) != len(set(group.member_ids)):
                raise ValueError("group members must be unique")
            if not set(group.member_ids).issubset(id_set):
                raise ValueError("group members must reference combatants in this encounter")
            if seen_group_members.intersection(group.member_ids):
                raise ValueError("a combatant cannot belong to more than one group")
            seen_group_members.update(group.member_ids)
        serialized = json.dumps(
            self.model_dump(mode="json", by_alias=True),
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
        if len(serialized) > _MAX_DRAFT_BYTES:
            raise ValueError("combat encounter draft exceeds the 700 KiB storage limit")
        return self


class CombatEncounterPickerTitle(BaseModel):
    title: str = Field(min_length=1, max_length=160)


class CombatEncounterPickerRecord(BaseModel):
    encounter_id: UUID
    world_id: str = Field(min_length=1, max_length=63)
    revision: int = Field(ge=1)
    draft: CombatEncounterPickerTitle


class CombatEncounterRecord(BaseModel):
    placement: Placement | None = Field(default=None, exclude_if=lambda x: x is None)
    model_config = ConfigDict(extra="forbid", frozen=True)

    encounter_id: UUID
    world_id: str = Field(min_length=1, max_length=63)
    campaign_id: str | None = Field(default=None, max_length=128)
    session: int | None = Field(default=None, ge=1, le=9999)
    revision: int = Field(ge=1)
    ruleset: CombatRulesetConfig
    ruleset_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    draft: CombatEncounterDraft
    created_at: datetime
    updated_at: datetime

    @field_validator("world_id")
    @classmethod
    def _canonical_world_id(cls, value: str) -> str:
        if not _WORLD_ID.fullmatch(value):
            raise ValueError("world_id must be a canonical managed World id")
        return value

    @field_validator("campaign_id")
    @classmethod
    def _nonblank_campaign_id(cls, value: str | None) -> str | None:
        return _campaign_id_not_blank(value)

    @model_validator(mode="after")
    def _scope_is_coherent(self) -> CombatEncounterRecord:
        if any(isinstance(entity.mechanics_snapshot,(SavedCombatMechanicsSnapshot, ConversationVariantCombatSnapshot)) and entity.mechanics_snapshot.managed_world_id!=self.world_id for entity in self.draft.entities):
            raise ValueError("Saved mechanics override belongs to another World")
        if self.session is not None and self.campaign_id is None:
            raise ValueError("session metadata requires a campaign")
        return self


class CreateCombatEncounterRequest(BaseModel):
    position: Position | None = Field(default=None, exclude_if=lambda x: x is None)
    model_config = ConfigDict(extra="forbid")

    title: str = Field(default="New encounter", min_length=1, max_length=160)
    campaign_id: str | None = Field(default=None, max_length=128)
    session: int | None = Field(default=None, ge=1, le=9999)
    ruleset_id: str = Field(default="generic.manual-tracking", min_length=1, max_length=96)

    @field_validator("campaign_id")
    @classmethod
    def _nonblank_campaign_id(cls, value: str | None) -> str | None:
        return _campaign_id_not_blank(value)

    @model_validator(mode="after")
    def _scope_is_coherent(self) -> CreateCombatEncounterRequest:
        if self.session is not None and self.campaign_id is None:
            raise ValueError("session metadata requires a campaign")
        return self


class SaveCombatEncounterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    draft: CombatEncounterDraft


class AddGeneratedStatblockRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    team: Literal["pc", "ally", "enemy", "neutral"] = "enemy"
    count: int = Field(default=1, ge=1, le=20)
    name_override: str | None = Field(default=None, max_length=160)
    initiative: int | None = Field(default=None, ge=-999, le=999)
    insert_after_entity_id: str | None = Field(default=None, max_length=128)
    group_key: str | None = Field(default=None, max_length=128)
    notes: str | None = Field(default=None, max_length=4096)
    hp_override: int | None = Field(default=None, ge=0, le=999999)
    max_hp_override: int | None = Field(default=None, ge=0, le=999999)


class AddGeneratedStatblockResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    added_entities: list[CombatEntity]
    encounter: CombatEncounterRecord
