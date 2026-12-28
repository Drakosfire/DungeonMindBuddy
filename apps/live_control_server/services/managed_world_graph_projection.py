"""Resolve a managed World binding before serving its native Graph projection."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel
from dungeonmind.domain.errors import PersistenceIntegrityError, PersistenceUnavailableError
from dungeonmind.application.vnext.native_source_access import NativeParsedRevisionCache
from application_state.graph_support import GraphSupportGeneration
from application_state.world_catalog.service import StoredWorldBinding

from apps.live_control_server import config
from apps.live_control_server.services.world_container_registry import (
    NativeGraphProvisioningRecord,
    WorldContainerRegistryError,
    get_world_binding,
)
from apps.live_control_server.services.world_graph_projection import (
    WorldGraphProjectionServiceError,
)
from graph_memory.projection.world_projection import (
    WorldGraphProjection,
    WorldGraphProjectionRequest,
)


class ManagedWorldGraphProjectionRequest(BaseModel):
    """Request a current World-scope read by managed owner identity only."""

    model_config = ConfigDict(
        alias_generator=to_camel,
        extra="forbid",
        populate_by_name=True,
        strict=True,
    )

    schema_: Literal["dmb_managed_world_graph_projection_request_v1"] = Field(
        alias="schema"
    )
    managed_world_id: str = Field(min_length=1, max_length=63)
    revision_pin: str | None = None
    query_text: str | None = None


class ManagedWorldGraphProjectionResponse(BaseModel):
    """Buddy binding provenance around an unchanged native projection."""

    model_config = ConfigDict(
        alias_generator=to_camel,
        extra="forbid",
        populate_by_name=True,
    )

    schema_: Literal["dmb_managed_world_graph_projection_v1"] = Field(alias="schema")
    managed_world_id: str
    native_world_id: str
    binding_version: int = Field(gt=0)
    projection: WorldGraphProjection


@dataclass(frozen=True)
class VerifiedManagedWorldBinding:
    """Active native identity with a legacy source-storage hint, not a proof."""

    managed_world_id: str
    native_world_id: str
    binding_version: int
    source_root_relpath: str


@dataclass(frozen=True)
class ManagedWorldSourceIdentity:
    """Private source-space ownership; grants no Graph read or write authority."""

    managed_world_id: str
    native_world_id: str
    binding_version: int
    source_root_relpath: str
    provisioning_id: str | None = None


def _verified_binding_record(
    managed_world_id: str, *, include_graph_support: bool = False, required_owner_subject: str | None = None,
) -> StoredWorldBinding:
    try:
        if required_owner_subject is not None:
            record = get_world_binding(
                managed_world_id, include_graph_support=include_graph_support,
                required_owner_subject=required_owner_subject,
            )
        else:
            record = (
                get_world_binding(managed_world_id, include_graph_support=True)
                if include_graph_support else get_world_binding(managed_world_id)
            )
    except WorldContainerRegistryError as exc:
        code = (
            "managed_world_not_found"
            if exc.status_code == 404
            else "managed_world_unavailable"
        )
        raise WorldGraphProjectionServiceError(
            "Managed World could not be resolved.",
            code=code,
            status_code=exc.status_code,
        ) from None

    if record.world_id != managed_world_id:
        raise WorldGraphProjectionServiceError(
            "Managed World record does not match the requested identity.",
            code="managed_world_identity_mismatch",
            status_code=409,
        )
    return record


def _active_binding(record: StoredWorldBinding) -> tuple[str, int]:
    binding = record.native_graph_binding
    if binding is None:
        raise WorldGraphProjectionServiceError(
            "Managed World has no native Graph binding.",
            code="native_graph_binding_missing",
            status_code=409,
        )
    if binding.status == "provisioning":
        raise WorldGraphProjectionServiceError(
            "World sources can be ingested; reviewed Graph publication is pending.",
            code="native_graph_provisioning_pending", status_code=409,
        )
    if binding.status != "active":
        raise WorldGraphProjectionServiceError(
            "Managed World native Graph binding is inactive.",
            code="native_graph_binding_inactive",
            status_code=409,
        )

    native_world_id = binding.native_world_id.strip()
    if not native_world_id or binding.binding_version <= 0:
        raise WorldGraphProjectionServiceError(
            "Managed World native Graph binding is invalid.",
            code="native_graph_binding_invalid",
            status_code=409,
        )
    return native_world_id, binding.binding_version


def resolve_managed_world_binding(
    managed_world_id: str, *, root: Path | None = None
) -> VerifiedManagedWorldBinding:
    """Resolve the existing verified managed World and active native binding."""

    return _resolved_binding(_verified_binding_record(managed_world_id))


def resolve_managed_world_binding_with_support(
    managed_world_id: str,
) -> tuple[VerifiedManagedWorldBinding, GraphSupportGeneration | None]:
    record = _verified_binding_record(managed_world_id, include_graph_support=True)
    return _resolved_binding(record), record.graph_support


def resolve_managed_world_binding_for_owner(
    managed_world_id: str, owner_subject: str, *, include_graph_support: bool,
) -> tuple[VerifiedManagedWorldBinding, GraphSupportGeneration | None]:
    record = _verified_binding_record(
        managed_world_id, include_graph_support=include_graph_support, required_owner_subject=owner_subject,
    )
    return _resolved_binding(record), record.graph_support


def _resolved_binding(record: StoredWorldBinding) -> VerifiedManagedWorldBinding:
    native_world_id, binding_version = _active_binding(record)
    return VerifiedManagedWorldBinding(
        managed_world_id=record.world_id,
        native_world_id=native_world_id,
        binding_version=binding_version,
        source_root_relpath=record.source_root_relpath,
    )


def resolve_managed_source_identity(
    managed_world_id: str, *, root: Path | None = None,
) -> ManagedWorldSourceIdentity:
    """Resolve source ownership, permitting a reserved source KnowledgeSpace.

    This value grants no Graph read/publication authority. Promotion to an active
    binding requires a separately verified reviewed Graph initialization.
    """
    record = _verified_binding_record(managed_world_id)
    binding = record.native_graph_binding
    if isinstance(binding, NativeGraphProvisioningRecord):
        return ManagedWorldSourceIdentity(
            managed_world_id=record.world_id,
            native_world_id=binding.native_world_id,
            binding_version=binding.binding_version,
            source_root_relpath=record.source_root_relpath,
            provisioning_id=binding.provisioning_id,
        )
    native_world_id, binding_version = _active_binding(record)
    return ManagedWorldSourceIdentity(
        managed_world_id=record.world_id, native_world_id=native_world_id,
        binding_version=binding_version, source_root_relpath=record.source_root_relpath,
        provisioning_id=record.native_graph_binding.provisioning_id,
    )



managed_projection_parsed_cache = NativeParsedRevisionCache()


def _read_native_projection_support(
    binding: VerifiedManagedWorldBinding, revision_pin: str | None,
    *, scope_mode: Literal["world", "campaign"] = "world", campaign_id: str | None = None,
):
    """Read one native revision through the requested authorized scope."""
    from dungeonmind.application.vnext import EntityReadService
    from dungeonmind.application.vnext.errors import KnowledgeReadContextIntegrityError

    from apps.live_control_server.integrations.dungeonmind import native_registry_source

    if not config.world_graph_authority_database_url():
        raise WorldGraphProjectionServiceError(
            "Native Graph authority is not configured.",
            code="native_graph_authority_unavailable", status_code=503,
        )
    repository = native_registry_source.read_repository()
    head = repository.get_head(binding.native_world_id)
    if head is None:
        raise WorldGraphProjectionServiceError(
            "Managed World native Graph head is unavailable.",
            code="native_graph_head_unavailable",
            status_code=404,
        )
    revision_id = head.head_revision_id if revision_pin is None else revision_pin
    try:
        context, access, _, _ = native_registry_source.read_context(
            repository, binding.native_world_id, revision_id, campaign_id, scope_mode=scope_mode,
            parsed_cache=managed_projection_parsed_cache
        )
    except KnowledgeReadContextIntegrityError as exc:
        # Core currently reports a missing revision through this integrity error.
        if revision_pin is None or str(exc) != "native source context revision is missing":
            raise
        raise WorldGraphProjectionServiceError(
            "Requested native Graph revision is unavailable.",
            code="native_graph_revision_unavailable",
            status_code=404,
        ) from exc
    return head.head_revision_id, context, access, EntityReadService().list_entities_with_support(context)


def project_managed_world_graph(
    request: ManagedWorldGraphProjectionRequest,
    *,
    root: Path | None = None,
    expected_binding: VerifiedManagedWorldBinding | None = None,
) -> ManagedWorldGraphProjectionResponse:
    """Read through a stable active Buddy binding, failing closed on change."""
    return _project_managed_graph(
        request, root=root, expected_binding=expected_binding,
        scope_mode="world", campaign_id=None,
    )


def project_managed_scoped_graph(
    *,
    managed_world_id: str,
    revision_pin: str,
    scope_mode: Literal["world", "campaign"],
    campaign_id: str | None,
    query_text: str | None = None,
    root: Path | None = None,
    expected_binding: VerifiedManagedWorldBinding | None = None,
) -> ManagedWorldGraphProjectionResponse:
    """Internal exact scoped read; never infer managed identity or change scope."""
    if (
        not isinstance(managed_world_id, str) or not managed_world_id.strip()
        or managed_world_id != managed_world_id.strip()
        or not isinstance(revision_pin, str) or not revision_pin.strip()
        or revision_pin != revision_pin.strip()
        or scope_mode not in ("world", "campaign")
        or (scope_mode == "world" and campaign_id is not None)
        or (scope_mode == "campaign" and (
            not isinstance(campaign_id, str) or not campaign_id.strip()
            or campaign_id != campaign_id.strip()
        ))
    ):
        raise WorldGraphProjectionServiceError(
            "An exact managed World, native revision and coherent scope are required.",
            code="native_graph_scope_invalid", status_code=422,
        )
    request = ManagedWorldGraphProjectionRequest(
        schema_="dmb_managed_world_graph_projection_request_v1",
        managed_world_id=managed_world_id, revision_pin=revision_pin, query_text=query_text,
    )
    return _project_managed_graph(
        request, root=root, expected_binding=expected_binding,
        scope_mode=scope_mode, campaign_id=campaign_id,
    )


def _project_managed_graph(
    request: ManagedWorldGraphProjectionRequest,
    *, root: Path | None,
    expected_binding: VerifiedManagedWorldBinding | None,
    scope_mode: Literal["world", "campaign"], campaign_id: str | None,
) -> ManagedWorldGraphProjectionResponse:

    initial = resolve_managed_world_binding(request.managed_world_id, root=root)
    if expected_binding is not None and initial != expected_binding:
        raise WorldGraphProjectionServiceError(
            "Managed World native Graph binding changed before projection.",
            code="native_graph_binding_changed", status_code=409,
        )

    native_request = WorldGraphProjectionRequest.model_validate(
        {
            "schema": "dmb_world_graph_projection_request_v1",
            "worldId": initial.native_world_id,
            "campaignId": campaign_id or "",
            "focus": {"kind": "none", "sessionId": None},
            "admissibility": "gm",
            "revisionPin": request.revision_pin,
            "queryText": request.query_text,
            "scopeMode": scope_mode,
        }
    )
    try:
        from apps.live_control_server.integrations.dungeonmind.vnext_world_projection import (
            project_native_world,
            project_query_context,
        )
        from graph_memory.projection.world_projection import WorldGraphProjectionSnapshot

        if scope_mode == "world":
            head, context, access, support = _read_native_projection_support(initial, request.revision_pin)
        else:
            head, context, access, support = _read_native_projection_support(
                initial, request.revision_pin, scope_mode=scope_mode, campaign_id=campaign_id,
            )
        revision = support.listing.identity.revision_id
        if request.revision_pin is not None and revision != request.revision_pin:
            raise WorldGraphProjectionServiceError(
                "Native Graph read returned a different revision.",
                code="native_graph_revision_mismatch", status_code=500,
            )
        projection = project_native_world(
            context,
            support,
            WorldGraphProjectionSnapshot(
                world_id=initial.native_world_id,
                campaign_id=campaign_id or "",
                revision_id=revision,
                head_revision_id=head,
                is_head=revision == head,
                focus=native_request.focus,
                admissibility="gm",
                scope_mode=scope_mode,
            ),
            access=access,
            managed_world_id=initial.managed_world_id,
        )
        if request.query_text:
            projection.query_context = project_query_context(projection, request.query_text)
    except PersistenceUnavailableError as exc:
        raise WorldGraphProjectionServiceError(
            "Native Graph authority is unavailable.",
            code="native_graph_authority_unavailable", status_code=503,
        ) from exc
    except PersistenceIntegrityError as exc:
        raise WorldGraphProjectionServiceError(
            "Native Graph integrity could not be verified.",
            code="native_graph_integrity_failure", status_code=500,
        ) from exc

    current = resolve_managed_world_binding(request.managed_world_id, root=root)
    if current != initial:
        raise WorldGraphProjectionServiceError(
            "Managed World native Graph binding changed during projection; retry the read.",
            code="native_graph_binding_changed",
            status_code=409,
        )

    return ManagedWorldGraphProjectionResponse(
        schema_="dmb_managed_world_graph_projection_v1",
        managed_world_id=initial.managed_world_id,
        native_world_id=initial.native_world_id,
        binding_version=initial.binding_version,
        projection=projection,
    )


__all__ = [
    "ManagedWorldGraphProjectionRequest",
    "ManagedWorldGraphProjectionResponse",
    "VerifiedManagedWorldBinding",
    "project_managed_world_graph",
    "resolve_managed_world_binding",
]
