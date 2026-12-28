"""DungeonBuddy-owned construction of the generic DungeonMind vNext read runtime."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from dungeonmind.application.vnext.admission import AlwaysAdmitPolicy
from dungeonmind.application.vnext.builder import NATIVE_AUDIENCE_GRAPH_SCHEMA
from dungeonmind.application.vnext.materialization import NATIVE_VNEXT_GRAPH_SCHEMA
from dungeonmind.application.vnext import (
    KnowledgeProvenanceSnapshot,
    KnowledgeReadContext,
    ParsedAssertion,
    ParsedGraphOverview,
    ParsedKnowledgeRevision,
)
from dungeonmind.application.vnext.ports import KnowledgeSourceReader
from dungeonmind.contracts.semantic_profile import SemanticProfileRef
from dungeonmind.domain.canonical import canonical_sha256
from dungeonmind.contracts.vnext import (
    DomainContractRef,
    DomainContractDescriptor,
    FocusRef,
    KnowledgeStanding,
    ProjectionRequest,
    ProjectionRequestV2,
    ScopeBinding,
    ScopeSelector,
    SemanticProfileDescriptorV2,
    SemanticProfileDescriptorV3,
)

DUNGEONBUDDY_DOMAIN_ID = "dungeonbuddy.world"
DUNGEONBUDDY_DOMAIN_REVISION = "2"
DUNGEONBUDDY_POLICY_ID = "dungeonbuddy.admission:world_v1"
DUNGEONBUDDY_PROFILE_ID = "dungeonbuddy.dnd5e"
DUNGEONBUDDY_PROFILE_REVISION = "1"
DUNGEONBUDDY_CUSTOM_PROFILE_REVISION = "2"
DUNGEONBUDDY_DOMAIN_DIGEST = (
    "d12f3a517a37d29a2ba52455d9ae1691bc5e4ff3fd6853b701a9e28e46ec65cd"
)
DUNGEONBUDDY_PROFILE_DIGEST = (
    "51ea47ff45bc86ea158939c34a5769e7ee56de3911278d473570e3795edb7e14"
)

DUNGEONBUDDY_CUSTOM_PROFILE_DIGEST = (
    "d40a352d1c6cbd24df68be887be6dc65a470e4cea8fb64970ef9ad89b96a3339"
)

CAMPAIGN_SCOPE_AXIS = "dungeonbuddy.scope:campaign"
CAMPAIGN_FOCUS_KIND = "dungeonbuddy.focus:campaign"
SESSION_FOCUS_KIND = "dungeonbuddy.focus:session"
PLAYER_LABEL = "dungeonbuddy.visibility:player"
GM_LABEL = "dungeonbuddy.visibility:gm"

_PLAYER_STANDING = (KnowledgeStanding.ESTABLISHED.value,)
_GM_STANDING = (
    KnowledgeStanding.ESTABLISHED.value,
    KnowledgeStanding.PROVISIONAL.value,
)
_ALLOWED_GM_STANDING = frozenset(_GM_STANDING)


@dataclass(frozen=True, slots=True)
class DungeonBuddyVNextProjectionInput:
    """The complete Buddy-owned input surface for a generic vNext read request."""

    world_id: str
    scope_mode: Literal["campaign", "world"]
    role: Literal["gm", "player"]
    campaign_id: str | None = None
    session_id: str | None = None
    standing_selector: tuple[str, ...] | None = None
    revision_id: str | None = None


def _require_nonblank(value: str | None, field_name: str) -> str:
    if value is None or not value.strip():
        raise ValueError(f"{field_name} must be nonblank")
    return value


def _standing_for(projection_input: DungeonBuddyVNextProjectionInput) -> list[str]:
    requested = projection_input.standing_selector
    if requested is None:
        return list(
            _PLAYER_STANDING if projection_input.role == "player" else _GM_STANDING
        )
    if not requested or len(requested) != len(set(requested)):
        raise ValueError("standing_selector must be nonempty and unique")
    requested_set = set(requested)
    if projection_input.role == "player" and requested_set != set(_PLAYER_STANDING):
        raise ValueError("player standing_selector must be exactly established")
    if projection_input.role == "gm" and not requested_set <= _ALLOWED_GM_STANDING:
        raise ValueError(
            "gm standing_selector may contain established and provisional only"
        )
    return list(requested)


def build_dungeonbuddy_projection_request(
    projection_input: DungeonBuddyVNextProjectionInput,
    *,
    graph_schema: str = NATIVE_VNEXT_GRAPH_SCHEMA,
) -> ProjectionRequest | ProjectionRequestV2:
    """Map exact Buddy semantics into one generic DungeonMind request."""
    world_id = _require_nonblank(projection_input.world_id, "world_id")
    if projection_input.role not in {"gm", "player"}:
        raise ValueError(f"unknown DungeonBuddy role: {projection_input.role!r}")
    if projection_input.scope_mode not in {"campaign", "world"}:
        raise ValueError(
            f"unknown DungeonBuddy scope mode: {projection_input.scope_mode!r}"
        )
    if projection_input.revision_id is not None:
        _require_nonblank(projection_input.revision_id, "revision_id")

    campaign_id = projection_input.campaign_id
    if projection_input.scope_mode == "campaign":
        campaign_id = _require_nonblank(campaign_id, "campaign_id")
        scope = ScopeSelector(
            include_unscoped=True,
            bindings=[ScopeBinding(axis=CAMPAIGN_SCOPE_AXIS, value=campaign_id)],
        )
    else:
        if campaign_id is not None:
            campaign_id = _require_nonblank(campaign_id, "campaign_id")
        scope = ScopeSelector(
            include_unscoped=True,
            wildcard_axes=[CAMPAIGN_SCOPE_AXIS],
        )

    focus: list[FocusRef] = []
    if projection_input.session_id is not None:
        session_id = _require_nonblank(projection_input.session_id, "session_id")
        campaign_id = _require_nonblank(campaign_id, "campaign_id")
        focus = [
            FocusRef(kind=CAMPAIGN_FOCUS_KIND, id=campaign_id),
            FocusRef(kind=SESSION_FOCUS_KIND, id=session_id),
        ]

    audience_labels = (
        [PLAYER_LABEL]
        if projection_input.role == "player"
        else [GM_LABEL, PLAYER_LABEL]
    )
    fields = dict(
        space_id=world_id,
        revision_id=projection_input.revision_id,
        scope_selector=scope,
        audience_labels=audience_labels,
        focus=focus,
        domain_context=[],
    )
    if graph_schema == NATIVE_AUDIENCE_GRAPH_SCHEMA:
        if projection_input.standing_selector is not None:
            raise ValueError("legacy standing_selector cannot be applied to a v2 Graph")
        return ProjectionRequestV2(**fields)
    return ProjectionRequest(**fields, standing_selector=_standing_for(projection_input))


def dungeonbuddy_world_domain_contract() -> DomainContractDescriptor:
    """Construct the immutable Buddy revision-2 domain declaration from code."""
    return DomainContractDescriptor(
        domain_id=DUNGEONBUDDY_DOMAIN_ID,
        domain_revision=DUNGEONBUDDY_DOMAIN_REVISION,
        admission_policy_id=DUNGEONBUDDY_POLICY_ID,
        scope_axes=[CAMPAIGN_SCOPE_AXIS],
        visibility_labels=[GM_LABEL, PLAYER_LABEL],
        claim_modes=[
            "dungeonbuddy.claim:belief",
            "dungeonbuddy.claim:fact",
            "dungeonbuddy.claim:observed_event",
            "dungeonbuddy.claim:plan",
            "dungeonbuddy.claim:rumor",
        ],
        temporal_extension_schemas=["dungeonbuddy.time:fictional_anchor_v1"],
        domain_metadata_schemas=["dungeonbuddy.domain_metadata:world_context_v1"],
        source_annotation_schemas=[
            "dungeonbuddy.source:context_v1",
            "dungeonbuddy.domain_metadata:world_context_v1",
        ],
    )


def dungeonbuddy_dnd5e_semantic_profile() -> SemanticProfileDescriptorV2:
    """Construct the immutable accepted Buddy semantic profile from code."""
    return SemanticProfileDescriptorV2.model_validate(
        {
            "profile_id": DUNGEONBUDDY_PROFILE_ID,
            "profile_revision": DUNGEONBUDDY_PROFILE_REVISION,
            "term_namespaces": ["dnd5e", "dungeonbuddy"],
            "classification_terms": [
                "dnd5e:location",
                "dnd5e:npc",
                "dungeonbuddy:faction",
                "dungeonbuddy:organization",
            ],
            "predicates": [
                {
                    "term": "dnd5e:classification",
                    "allowed_value_kinds": ["term_ref"],
                    "literal_schema": None,
                },
                {
                    "term": "dnd5e:name",
                    "allowed_value_kinds": ["literal"],
                    "literal_schema": {"type": "string"},
                },
                {
                    "term": "dnd5e:summary",
                    "allowed_value_kinds": ["literal"],
                    "literal_schema": {"type": "string"},
                },
                {
                    "term": "dnd5e:located_in",
                    "allowed_value_kinds": ["entity_ref"],
                    "literal_schema": None,
                },
                {
                    "term": "dungeonbuddy:allied_with",
                    "allowed_value_kinds": ["entity_ref"],
                    "literal_schema": None,
                },
                {
                    "term": "dungeonbuddy:source_classification",
                    "allowed_value_kinds": ["term_ref"],
                    "literal_schema": None,
                },
            ],
        }
    )


def dungeonbuddy_dnd5e_custom_predicate_profile() -> SemanticProfileDescriptorV3:
    """Opt-in profile for new Worlds with GM-authored relationship predicates."""
    descriptor = dungeonbuddy_dnd5e_semantic_profile().model_dump(mode="json")
    descriptor.update(
        schema_version="dm_semantic_profile_v3",
        profile_revision=DUNGEONBUDDY_CUSTOM_PROFILE_REVISION,
        term_namespaces=[*descriptor["term_namespaces"], "dungeonbuddy.custom"],
        open_predicate_namespaces=[
            {"namespace": "dungeonbuddy.custom", "allowed_value_kinds": ["entity_ref"]}
        ],
    )
    return SemanticProfileDescriptorV3.model_validate(descriptor)


DUNGEONBUDDY_OBSERVATION_PROFILE_REVISION = "3"
DUNGEONBUDDY_OBSERVATION_PREDICATE = "dungeonbuddy:reviewed_source_observation"
DUNGEONBUDDY_OBSERVATION_PROFILE_DIGEST = "5f06b5a7ef94b3d612fd10207f25a38172e406f74f0840e07c72a3edba0c721e"


def dungeonbuddy_dnd5e_observation_profile() -> SemanticProfileDescriptorV3:
    """Add reviewed source observations to the existing custom predicate profile."""
    descriptor = dungeonbuddy_dnd5e_custom_predicate_profile().model_dump(mode="json")
    descriptor["profile_revision"] = DUNGEONBUDDY_OBSERVATION_PROFILE_REVISION
    descriptor["predicates"].append({
        "term": DUNGEONBUDDY_OBSERVATION_PREDICATE,
        "allowed_value_kinds": ["literal"],
        "literal_schema": {"type": "string", "minLength": 1},
    })
    return SemanticProfileDescriptorV3.model_validate(descriptor)


DUNGEONBUDDY_MANUAL_PROFILE_REVISION = "4"
DUNGEONBUDDY_MANUAL_PROFILE_DIGEST = '36a75fbf0cda6cf9b19c97bc6b25042d18b7fc344d062e649080f64884f7e5d4'


def dungeonbuddy_dnd5e_manual_profile() -> SemanticProfileDescriptorV3:
    """Declare the immutable opt-in manual catalog; never select it by default.

    These closed terms are frozen revision-4 data, not a live producer lookup.
    Endpoint qualification and spelling/direction aliases remain Buddy-owned.
    """
    descriptor = dungeonbuddy_dnd5e_observation_profile().model_dump(mode="json")
    descriptor["profile_revision"] = DUNGEONBUDDY_MANUAL_PROFILE_REVISION
    for term in (
        "dnd5e:creature",
        "dnd5e:encounter",
        "dnd5e:event",
        "dnd5e:faction",
        "dnd5e:group",
        "dnd5e:item",
        "dnd5e:location",
        "dnd5e:mystery",
        "dnd5e:npc",
        "dnd5e:party",
        "dnd5e:player_character",
        "dnd5e:thread",
        "dnd5e:threat",
    ):
        if term not in descriptor["classification_terms"]:
            descriptor["classification_terms"].append(term)
    existing = {item["term"] for item in descriptor["predicates"]}
    for term in (
        "dnd5e:allied_with",
        "dnd5e:associated_with",
        "dnd5e:attacks",
        "dnd5e:aware_of",
        "dnd5e:carries",
        "dnd5e:causes",
        "dnd5e:commands",
        "dnd5e:contains",
        "dnd5e:cooperates_with",
        "dnd5e:displaced_from",
        "dnd5e:holds",
        "dnd5e:knows_about",
        "dnd5e:leads",
        "dnd5e:leads_to",
        "dnd5e:located_in",
        "dnd5e:member_of",
        "dnd5e:near",
        "dnd5e:occurs_at",
        "dnd5e:operates",
        "dnd5e:owns",
        "dnd5e:parent_of",
        "dnd5e:part_of",
        "dnd5e:participates_in",
        "dnd5e:possesses",
        "dnd5e:present_at",
        "dnd5e:protects",
        "dnd5e:pursues",
        "dnd5e:recruits_for",
        "dnd5e:rivals",
        "dnd5e:serves",
        "dnd5e:south_of",
        "dnd5e:suspects",
        "dnd5e:threatens",
        "dnd5e:travels_to",
        "dnd5e:trusts",
        "dnd5e:works_with",
    ):
        if term not in existing:
            descriptor["predicates"].append({
                "term": term,
                "allowed_value_kinds": ["entity_ref"],
                "literal_schema": None,
            })
    return SemanticProfileDescriptorV3.model_validate(descriptor)


DUNGEONBUDDY_WORLD_PROFILE_REVISION = "5"
DUNGEONBUDDY_WORLD_PROFILE_DIGEST = "914ed16a0d7bb1e092c048019d93e138be97daa26852de945bac097ef13a0ca8"


def dungeonbuddy_dnd5e_world_profile() -> SemanticProfileDescriptorV3:
    """Pin the rest of world-object-v7. Old declarations are history permissions only."""
    descriptor = dungeonbuddy_dnd5e_manual_profile().model_dump(mode="json")
    descriptor["profile_revision"] = DUNGEONBUDDY_WORLD_PROFILE_REVISION
    for term in ("appears_to", "communicates_with", "governs", "located_at"):
        descriptor["predicates"].append({
            "term": "dnd5e:" + term,
            "allowed_value_kinds": ["entity_ref"],
            "literal_schema": None,
        })
    return SemanticProfileDescriptorV3.model_validate(descriptor)


class DungeonBuddyDescriptorError(ValueError):
    """A selected immutable descriptor is unsupported, mismatched, or has drifted."""

    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


def resolve_dungeonbuddy_descriptors(
    *,
    domain_ref: DomainContractRef,
    profile_ref: SemanticProfileRef,
) -> tuple[
    DomainContractDescriptor, SemanticProfileDescriptorV2 | SemanticProfileDescriptorV3
]:
    """Resolve the closed accepted catalog by complete immutable identity.

    The caller supplies the selected revision's refs, never a guessed latest
    profile. Descriptor constructors remain immutable declarations.
    """
    domain = dungeonbuddy_world_domain_contract()
    if (domain_ref.domain_id, domain_ref.domain_revision) != (
        DUNGEONBUDDY_DOMAIN_ID,
        DUNGEONBUDDY_DOMAIN_REVISION,
    ):
        raise DungeonBuddyDescriptorError(
            "descriptor_unsupported", "Unsupported DungeonBuddy domain reference"
        )
    profiles = {
        (DUNGEONBUDDY_PROFILE_ID, DUNGEONBUDDY_PROFILE_REVISION): (
            dungeonbuddy_dnd5e_semantic_profile,
            DUNGEONBUDDY_PROFILE_DIGEST,
        ),
        (DUNGEONBUDDY_PROFILE_ID, DUNGEONBUDDY_CUSTOM_PROFILE_REVISION): (
            dungeonbuddy_dnd5e_custom_predicate_profile,
            DUNGEONBUDDY_CUSTOM_PROFILE_DIGEST,
        ),
    }
    profiles[(DUNGEONBUDDY_PROFILE_ID, DUNGEONBUDDY_OBSERVATION_PROFILE_REVISION)] = (
        dungeonbuddy_dnd5e_observation_profile,
        DUNGEONBUDDY_OBSERVATION_PROFILE_DIGEST,
    )
    profiles[(DUNGEONBUDDY_PROFILE_ID, DUNGEONBUDDY_MANUAL_PROFILE_REVISION)] = (
        dungeonbuddy_dnd5e_manual_profile,
        DUNGEONBUDDY_MANUAL_PROFILE_DIGEST,
    )
    profiles[(DUNGEONBUDDY_PROFILE_ID, DUNGEONBUDDY_WORLD_PROFILE_REVISION)] = (
        dungeonbuddy_dnd5e_world_profile,
        DUNGEONBUDDY_WORLD_PROFILE_DIGEST,
    )
    selected = profiles.get((profile_ref.profile_id, profile_ref.profile_revision))
    if selected is None:
        raise DungeonBuddyDescriptorError(
            "descriptor_unsupported",
            "Unsupported DungeonBuddy semantic profile reference",
        )
    constructor, expected_digest = selected
    profile = constructor()
    if (
        canonical_sha256(domain.model_dump(mode="json")) != DUNGEONBUDDY_DOMAIN_DIGEST
        or canonical_sha256(profile.model_dump(mode="json")) != expected_digest
    ):
        raise DungeonBuddyDescriptorError(
            "descriptor_drift",
            "An accepted DungeonBuddy descriptor declaration changed",
        )
    if (
        domain_ref.descriptor_sha256 != DUNGEONBUDDY_DOMAIN_DIGEST
        or profile_ref.descriptor_sha256 != expected_digest
    ):
        raise DungeonBuddyDescriptorError(
            "descriptor_mismatch",
            "DungeonBuddy descriptor digest does not match its immutable reference",
        )
    return domain, profile


@dataclass(frozen=True, slots=True)
class DungeonBuddyPublicationCapabilities:
    """Feature discovery only; no source/value/endpoint authorization."""

    reviewed_source_observation: bool
    source_precedence: bool


def dungeonbuddy_publication_capabilities(
    *, domain_ref: DomainContractRef, profile_ref: SemanticProfileRef
) -> DungeonBuddyPublicationCapabilities:
    """Resolve the exact accepted descriptor once for a publication/context call."""
    _, profile = resolve_dungeonbuddy_descriptors(
        domain_ref=domain_ref, profile_ref=profile_ref
    )
    fixed = {declaration.term: declaration.allowed_value_kinds for declaration in profile.predicates}
    open_namespaces = {
        rule.namespace: rule.allowed_value_kinds
        for rule in getattr(profile, "open_predicate_namespaces", ())
    }

    def supports(predicate: str, kind: str) -> bool:
        # Fixed declarations take precedence over open namespace rules, as in Core.
        kinds = fixed.get(predicate)
        if kinds is None:
            kinds = open_namespaces.get(predicate.split(":", 1)[0], ())
        return kind in kinds

    return DungeonBuddyPublicationCapabilities(
        reviewed_source_observation=supports(DUNGEONBUDDY_OBSERVATION_PREDICATE, "literal"),
        source_precedence=supports("dungeonbuddy.custom:precedes", "entity_ref"),
    )


@dataclass(frozen=True, slots=True)
class DungeonBuddyWorldAdmissionPolicy:
    """The explicit non-widening Buddy hook after generic Kernel gates."""

    policy_id: str = DUNGEONBUDDY_POLICY_ID

    def narrow(
        self,
        *,
        assertion: ParsedAssertion,
        request: ProjectionRequest,
        domain_contract: DomainContractDescriptor,
        semantic_profile: SemanticProfileDescriptorV2,
        provenance: KnowledgeProvenanceSnapshot,
    ) -> bool:
        del assertion, request, domain_contract, semantic_profile, provenance
        return True


def build_dungeonbuddy_read_context(
    *,
    parsed_revision: ParsedKnowledgeRevision | ParsedGraphOverview,
    projection_input: DungeonBuddyVNextProjectionInput,
    source_reader: KnowledgeSourceReader,
) -> KnowledgeReadContext:
    """Assemble the pinned generic context without selecting production authority."""
    domain_contract, profile = resolve_dungeonbuddy_descriptors(
        domain_ref=parsed_revision.domain_contract_ref,
        profile_ref=parsed_revision.semantic_profile_ref,
    )
    policy = AlwaysAdmitPolicy(policy_id=DUNGEONBUDDY_POLICY_ID)
    if policy.policy_id != domain_contract.admission_policy_id:
        raise ValueError("DungeonBuddy policy identity does not match DomainContract")
    return KnowledgeReadContext(
        parsed=parsed_revision,
        request=build_dungeonbuddy_projection_request(
            projection_input, graph_schema=parsed_revision.graph_schema
        ),
        domain_contract=domain_contract,
        semantic_profile=profile,
        domain_policy=policy,
        source_reader=source_reader,
    )


MECHANICAL_SCHEMA = "dungeonbuddy.time:mechanical_anchor_v1"
MECHANICAL_DIGEST = "228dd83aa4e3f353a0b9fe359e6a58d86dd86319b17dc47b97b1972523308b11"


def mechanical_domain() -> DomainContractDescriptor:
    """Read projection descriptor only. Published Worlds retain their pinned domain."""
    base = dungeonbuddy_world_domain_contract()
    value = DomainContractDescriptor.model_validate({
        **base.model_dump(), "domain_revision": "3",
        "temporal_extension_schemas": [*base.temporal_extension_schemas, MECHANICAL_SCHEMA],
    })
    if canonical_sha256(value.model_dump(mode="json")) != MECHANICAL_DIGEST:
        raise DungeonBuddyDescriptorError("descriptor_drift", "Mechanical time descriptor drift")
    return value
