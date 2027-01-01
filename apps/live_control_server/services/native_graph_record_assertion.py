"""Reopen one saved Graph lookup at its original scope and revision."""

from contextlib import contextmanager

from dungeonmind.application.vnext import EntityReadService, EvidenceReadService
from dungeonmind.application.vnext.admission import AlwaysAdmitPolicy
from dungeonmind.domain.errors import PersistenceIntegrityError
from dungeonmind.infrastructure.postgres.record_assertion import (
    RecordAssertionProjection,
    open_record_assertion_if_active,
    read_record_assertion_if_active,
)
from dungeonmind.infrastructure.postgres.record_entity import (
    open_record_object_if_active,
    read_record_entity_if_active,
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


def _project(pin, principal, revision, projection_input=None):
    domain, profile = resolve_dungeonbuddy_descriptors(
        domain_ref=revision.domain_contract_ref,
        profile_ref=revision.semantic_profile_ref,
    )
    request = build_dungeonbuddy_projection_request(
        projection_input
        or DungeonBuddyVNextProjectionInput(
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


def _options(bound, pin, principal, record_id, projection_input=None, *, require_access=None):
    def authorize(connection, space, revision, selected):
        (require_access or require_explorer_access)(principal, pin.managed_world_id)
        if native.binding(pin.managed_world_id) != bound:
            raise InspectionUnavailable("native_inspection_binding_changed")
        return (space, revision, selected) == (
            pin.native_world_id,
            pin.revision_id,
            record_id,
        )

    return dict(
        space_id=pin.native_world_id,
        revision_id=pin.revision_id,
        authorize=authorize,
        project=lambda revision: _project(pin, principal, revision, projection_input),
        source_projection=project_current_document_sources,
    )


def read_pinned_assertion(repo, bound, pin, principal, assertion_id):
    # Preserve access checks on wrappers and in-memory repositories.
    if type(repo) is native.GraphReadRepository:
        try:
            result = read_record_assertion_if_active(
                repo.record_database,
                assertion_id=assertion_id,
                **_options(bound, pin, principal, assertion_id),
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


@contextmanager
def open_pinned_support(
    bound, pin, principal, assertion_id, *, parsed_cache=None, allow_empty=False
):
    """Use the host's normal snapshot cache only on the full read path."""
    reuse = parsed_cache is not None
    repo = (
        native.read_repository(
            verification_cache=native.source_verification_caches.for_pin(pin)
        )
        if reuse
        else native.read_repository()
    )
    if type(repo) is native.GraphReadRepository:
        with open_record_assertion_if_active(
            repo.record_database,
            assertion_id=assertion_id,
            **_options(bound, pin, principal, assertion_id),
        ) as selected:
            if selected is not None:
                result, access = selected.result, selected.support
                _check_support(pin, assertion_id, result, access, allow_empty)
                yield result, access
                return

    read, access, _, _ = native.read_context(
        repo,
        pin.native_world_id,
        pin.revision_id,
        pin.campaign_id,
        principal.role,
        scope_mode=pin.scope_mode,
        parsed_cache=parsed_cache,
        prefer_verified_source_rows=reuse,
    )
    result = EvidenceReadService().get_assertion_evidence(read, assertion_id)
    _check_support(pin, assertion_id, result, access, allow_empty)
    yield result, access


def _check_support(pin, assertion_id, result, access, allow_empty):
    expected = (pin.native_world_id, pin.revision_id)
    if (
        result.requested_assertion_id != assertion_id
        or result.completeness.status != "complete"
        or (result.identity.space_id, result.identity.revision_id) != expected
        or (access.space_id, access.revision_id) != expected
    ):
        raise InspectionUnavailable("native_inspection_assertion_unavailable")

    if not result.available:
        if (
            allow_empty
            and result.assertion is None
            and not (
                result.evidence
                or result.source_artifacts
                or result.source_revisions
                or result.anchors
            )
        ):
            return
        raise InspectionUnavailable("native_inspection_assertion_unavailable")
    if result.assertion is None or result.assertion.assertion_id != assertion_id:
        raise InspectionUnavailable("native_inspection_assertion_unavailable")


def read_pinned_entity(
    bound, pin, principal, entity_id, *, complete, parsed_cache, record_only=False,
):
    """Use the pinned source policy and exact subject for both entity read shapes."""
    repo = (
        native.read_repository(
            verification_cache=native.source_verification_caches.for_pin(pin)
        )
        if complete
        else native.read_repository()
    )
    result = None
    if type(repo) is native.GraphReadRepository:
        result = read_record_entity_if_active(
            repo.record_database,
            entity_id=entity_id,
            complete=complete,
            **_options(bound, pin, principal, entity_id),
        )
    if result is None:
        if record_only:
            raise InspectionUnavailable("native_inspection_record_unavailable")
        read, _, _, _ = native.read_context(
            repo,
            pin.native_world_id,
            pin.revision_id,
            pin.campaign_id,
            principal.role,
            scope_mode=pin.scope_mode,
            parsed_cache=parsed_cache,
            prefer_verified_source_rows=complete,
        )
        service = EntityReadService()
        result = (service.get_complete_entity if complete else service.get_entity)(
            read, entity_id
        )
    _check_entity(pin, entity_id, result)
    return result


def _check_entity(pin, entity_id, result):
    identity = result.identity
    if (
        (identity.space_id, identity.revision_id, identity.entity_id)
        != (pin.native_world_id, pin.revision_id, entity_id)
        or result.completeness.status != "complete"
        or (result.entity is not None and result.entity.entity_id != entity_id)
        or result.found != (result.entity is not None)
    ):
        raise InspectionUnavailable("native_inspection_entity_unavailable")


@contextmanager
def open_pinned_object(repo, bound, pin, principal, entity_id, projection_input):
    """Keep source presentation and excerpts inside the authorized Core read."""
    if type(repo) is not native.GraphReadRepository:
        yield None
        return
    with open_record_object_if_active(
        repo.record_database,
        entity_id=entity_id,
        **_options(bound, pin, principal, entity_id, projection_input),
    ) as selected:
        if selected is not None:
            _check_entity(pin, entity_id, selected.complete)
            endpoints = selected.complete.related_entities
            if (
                (selected.support.space_id, selected.support.revision_id)
                != (pin.native_world_id, pin.revision_id)
                or len(selected.related) != len(endpoints)
                or (not selected.complete.found and endpoints)
            ):
                raise InspectionUnavailable("native_inspection_entity_unavailable")
            for endpoint, result in zip(endpoints, selected.related, strict=True):
                _check_entity(pin, endpoint.entity_id, result)
                if not result.found:
                    raise InspectionUnavailable("native_inspection_entity_unavailable")
        yield selected


@contextmanager
def open_compact_object(bound, pin, principal, entity_id):
    """Use one source authority for the subject and its admitted incident links."""
    repo = native.read_repository()
    if type(repo) is not native.GraphReadRepository:
        yield None
        return
    with open_record_object_if_active(
        repo.record_database,
        entity_id=entity_id,
        expand_related=False,
        **_options(bound, pin, principal, entity_id),
    ) as selected:
        if selected is not None:
            _check_entity(pin, entity_id, selected.complete)
            if (
                selected.subject is None
                or selected.subject.found != selected.complete.found
                or selected.related
                or (selected.support.space_id, selected.support.revision_id)
                != (pin.native_world_id, pin.revision_id)
            ):
                raise InspectionUnavailable("native_inspection_entity_unavailable")
            _check_entity(pin, entity_id, selected.subject)
        yield selected
