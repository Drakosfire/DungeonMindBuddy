"""Reopen one saved Graph lookup at its original scope and revision."""

from dungeonmind.application.vnext import EvidenceReadService
from dungeonmind.application.vnext.admission import AlwaysAdmitPolicy
from dungeonmind.domain.errors import PersistenceIntegrityError
from dungeonmind.infrastructure.postgres.record_assertion import (
    RecordAssertionProjection,
    read_record_assertion_if_active,
)
from graph_memory.vnext.domain_runtime import (
    DUNGEONBUDDY_POLICY_ID,
    DungeonBuddyVNextProjectionInput,
    build_dungeonbuddy_projection_request,
    resolve_dungeonbuddy_descriptors,
)

from apps.live_control_server.integrations.dungeonmind import (
    native_registry_source as native,
)
from apps.live_control_server.integrations.dungeonmind.native_document_support import (
    project_current_document_sources,
)

from .hosted_native_graph_access import require_explorer_access
from .native_graph_inspection import InspectionUnavailable


def _project(pin, principal, revision):
    domain, profile = resolve_dungeonbuddy_descriptors(
        domain_ref=revision.domain_contract_ref,
        profile_ref=revision.semantic_profile_ref,
    )
    request = build_dungeonbuddy_projection_request(
        DungeonBuddyVNextProjectionInput(
            world_id=pin.native_world_id,
            revision_id=pin.revision_id,
            scope_mode=pin.scope_mode,
            campaign_id=pin.campaign_id,
            role=principal.role,
        ),
        graph_schema=revision.graph_schema,
    )
    return RecordAssertionProjection(
        request, domain, profile, AlwaysAdmitPolicy(policy_id=DUNGEONBUDDY_POLICY_ID)
    )


def read_pinned_assertion(repo, bound, pin, principal, assertion_id):
    def authorize(connection, space, revision, selected):
        require_explorer_access(principal, pin.managed_world_id)
        if native.binding(pin.managed_world_id) != bound:
            raise InspectionUnavailable("native_inspection_binding_changed")
        return (space, revision, selected) == (
            pin.native_world_id,
            pin.revision_id,
            assertion_id,
        )

    # Preserve access checks on wrappers and in-memory repositories.
    if type(repo) is native.GraphReadRepository:
        try:
            result = read_record_assertion_if_active(
                repo.record_database,
                space_id=pin.native_world_id,
                revision_id=pin.revision_id,
                assertion_id=assertion_id,
                authorize=authorize,
                project=lambda revision: _project(pin, principal, revision),
                source_projection=project_current_document_sources,
            )
        except PersistenceIntegrityError as exc:
            raise InspectionUnavailable(
                "native_inspection_assertion_unavailable"
            ) from exc
        if result is not None:
            return result

    read, _, _, _ = native.read_context(
        repo,
        pin.native_world_id,
        pin.revision_id,
        pin.campaign_id,
        principal.role,
        scope_mode=pin.scope_mode,
    )
    return EvidenceReadService().get_assertion_evidence(read, assertion_id)
