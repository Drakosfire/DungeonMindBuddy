"""Compare-and-swap binding from a managed World to an existing MIND Graph."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from apps.live_control_server.models.extract_promote import FirstWorldNativeTarget
from apps.live_control_server.ports.world_graph_initialization import WorldGraphInitializationReceipt
from application_state.errors import ApplicationStateError
from application_state.world_catalog import service as catalog
from apps.live_control_server.services.world_container_registry import (
    NativeGraphBindingRecord,
    NativeGraphProvisioningRecord,
    RECORD_SCHEMA,
    WorldContainerRecord,
    WorldContainerRegistryError,
    _stored_world,
    _validate_world_id,
)


class WorldGraphBindingError(ValueError):
    """Fail-closed binding failure suitable for an HTTP response."""

    def __init__(self, message: str, *, status_code: int = 409) -> None:
        super().__init__(message)
        self.status_code = status_code


class BindNativeGraphRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    native_world_id: str = Field(min_length=1, max_length=255)
    expected_binding_version: int = Field(ge=0, strict=True)

    @field_validator("native_world_id")
    @classmethod
    def _trim_native_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned or any(ord(character) < 32 for character in cleaned):
            raise ValueError("native_world_id must be non-empty printable text")
        return cleaned


class DeactivateNativeGraphBindingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_binding_version: int = Field(ge=0, strict=True)


NativeGraphAuthorityValidator = Callable[[str], Any]


def _load_binding_snapshot(world_id: str) -> tuple[WorldContainerRecord, int]:
    try:
        stored = _stored_world(world_id)
    except WorldContainerRegistryError as exc:
        raise WorldGraphBindingError(str(exc), status_code=exc.status_code) from exc
    return stored.record, stored.revision


def _save_binding_record(record: WorldContainerRecord, revision: int) -> WorldContainerRecord:
    try:
        return catalog.save_world(record, expected_revision=revision).record
    except ApplicationStateError as exc:
        message = str(exc) if exc.status_code < 500 else "Managed World storage is unavailable."
        raise WorldGraphBindingError(message, status_code=exc.status_code) from exc


def _binding_version(record: WorldContainerRecord) -> int:
    binding = record.native_graph_binding
    return binding.binding_version if binding is not None else 0


def _require_expected_version(record: WorldContainerRecord, expected: int) -> None:
    if _binding_version(record) != expected:
        raise WorldGraphBindingError(
            "Native Graph binding version changed; reload the managed World.",
            status_code=409,
        )


def _validate_with_mind(native_world_id: str) -> Any:
    """Open read-only MIND services through the existing authority adapter."""
    try:
        from apps.live_control_server.integrations.dungeonmind.world_graph_reads import (
            direct_services_from_config,
        )

        return direct_services_from_config(native_world_id)
    except Exception as exc:
        status_code = getattr(exc, "status_code", 503)
        if not isinstance(status_code, int) or not 400 <= status_code <= 599:
            status_code = 503
        raise WorldGraphBindingError(
            "Native Graph authority could not be verified.",
            status_code=status_code,
        ) from exc


def _validated_head_and_revision(
    services: Any,
    requested_world_id: str,
) -> str:
    authority = getattr(services, "binding", None)
    actual_world_id = getattr(authority, "world_id", None)
    head_revision_id = getattr(authority, "dungeonmind_head_revision_id", None)
    if (
        not isinstance(actual_world_id, str)
        or actual_world_id != requested_world_id
        or not isinstance(head_revision_id, str)
        or not head_revision_id.strip()
    ):
        raise WorldGraphBindingError(
            "Native Graph authority returned a mismatched identity or no current head.",
            status_code=502,
        )

    graph_repository = getattr(getattr(services, "bundle", None), "world_graph", None)
    get_revision = getattr(graph_repository, "get_revision", None)
    if not callable(get_revision):
        raise WorldGraphBindingError(
            "Native Graph repository cannot verify the current head revision.",
            status_code=503,
        )
    try:
        stored = get_revision(requested_world_id, head_revision_id)
    except Exception as exc:
        raise WorldGraphBindingError(
            "Native Graph head revision could not be read.",
            status_code=503,
        ) from exc
    if stored is None:
        raise WorldGraphBindingError(
            "Native Graph head revision is unavailable.",
            status_code=502,
        )
    revision = getattr(stored, "revision", None)
    stored_world_id = getattr(revision, "world_id", None)
    stored_revision_id = getattr(revision, "revision_id", None)
    if stored_world_id != requested_world_id or stored_revision_id != head_revision_id:
        raise WorldGraphBindingError(
            "Native Graph head revision returned a mismatched identity.",
            status_code=502,
        )
    return head_revision_id


def _open_native_binding_repository(_native_world_id: str) -> Any:
    from apps.live_control_server.integrations.dungeonmind.native_registry_source import (
        read_repository,
    )

    return read_repository()


def _validate_native_binding_head(
    world_id: str, repository_factory: NativeGraphAuthorityValidator,
) -> str:
    from dungeonmind.application.vnext.errors import KnowledgeStaleParentRevisionError
    from dungeonmind.application.vnext.materialization import (
        NATIVE_AUDIENCE_GRAPH_SCHEMA,
        NATIVE_VNEXT_GRAPH_SCHEMA,
    )
    from dungeonmind.infrastructure.postgres.record_head import read_record_head_if_active

    try:
        repository = repository_factory(world_id)
        head = repository.get_head(world_id)
        if head is None:
            raise WorldGraphBindingError("Native Graph head is unavailable.", status_code=404)
        revision_id = head.head_revision_id
        if head.space_id != world_id or not isinstance(revision_id, str) or not revision_id.strip():
            raise WorldGraphBindingError("Native Graph head identity is invalid.", status_code=502)

        # The GM route authorizes binding. Limit Core's metadata read to this
        # exact World and head before making the managed World claim.
        database = getattr(repository, "record_database", None)
        revision = None
        if database is not None:
            revision = read_record_head_if_active(
                database,
                space_id=world_id,
                expected_revision_id=revision_id,
                authorize=lambda _conn, space, pin: space == world_id and pin == revision_id,
            )
        if revision is None:
            stored = repository.get_revision(world_id, revision_id)
            revision = stored.revision if stored is not None else None
    except KnowledgeStaleParentRevisionError as exc:
        raise WorldGraphBindingError("Native Graph head changed. Retry binding.") from exc
    except WorldGraphBindingError:
        raise
    except Exception as exc:
        raise WorldGraphBindingError(
            "Native Graph authority could not be verified.", status_code=503,
        ) from exc

    if revision is None or (
        revision.space_id != world_id
        or revision.revision_id != revision_id
        or revision.graph_schema not in {NATIVE_VNEXT_GRAPH_SCHEMA, NATIVE_AUDIENCE_GRAPH_SCHEMA}
    ):
        raise WorldGraphBindingError("Native Graph head revision is invalid.", status_code=502)
    return revision_id


def bind_native_graph(
    managed_world_id: str,
    *,
    native_world_id: str,
    expected_binding_version: int,
    authority_validator: NativeGraphAuthorityValidator | None = None,
) -> WorldContainerRecord:
    """Validate MIND outside SQL, then CAS the exact World metadata revision."""
    cleaned_managed_id = _validate_world_id(managed_world_id)
    cleaned_native_id = BindNativeGraphRequest(
        native_world_id=native_world_id,
        expected_binding_version=expected_binding_version,
    ).native_world_id
    if isinstance(expected_binding_version, bool) or expected_binding_version < 0:
        raise WorldGraphBindingError("Expected binding version must be non-negative.", status_code=422)

    initial, expected_revision = _load_binding_snapshot(cleaned_managed_id)
    _require_expected_version(initial, expected_binding_version)
    if isinstance(initial.native_graph_binding, NativeGraphProvisioningRecord):
        raise WorldGraphBindingError(
            "Reserved native identity requires reviewed first World publication.",
            status_code=409,
        )
    if initial.native_graph_binding is not None and initial.native_graph_binding.status == "active":
        if initial.native_graph_binding.native_world_id == cleaned_native_id:
            return initial
        raise WorldGraphBindingError(
            "Deactivate the current native Graph binding before rebinding.",
            status_code=409,
        )

    # Native calls must never run inside a Buddy metadata transaction.
    validated_head_revision_id = _validate_native_binding_head(
        cleaned_native_id, authority_validator or _open_native_binding_repository,
    )

    binding = NativeGraphBindingRecord(
        native_world_id=cleaned_native_id, status="active",
        binding_version=expected_binding_version + 1, validated_at=_utc_now_iso(),
        validated_head_revision_id=validated_head_revision_id,
    )
    updated = initial.model_copy(update={"native_graph_binding": binding, "schema_version": RECORD_SCHEMA})
    # The owner CAS preserves every concurrent change to this World; the DB
    # unique claim constraint also covers races involving other Worlds.
    return _save_binding_record(updated, expected_revision)


def activate_reviewed_native_graph(
    managed_world_id: str, *, target: FirstWorldNativeTarget,
    receipt: WorldGraphInitializationReceipt,
    plan_id: str, plan_digest: str,
    authority_validator: NativeGraphAuthorityValidator | None = None,
) -> WorldContainerRecord:
    """Verify real reviewed genesis unlocked, then promote only its exact reservation."""
    initial, revision = _load_binding_snapshot(_validate_world_id(managed_world_id))
    binding = initial.native_graph_binding
    if binding is None or (
        binding.native_world_id != target.native_world_id
        or binding.binding_version != target.binding_version
        or binding.provisioning_id != target.provisioning_id
        or binding.status not in {"provisioning", "active"}
    ):
        raise WorldGraphBindingError("World provisioning changed; reload the original reviewed request.")
    if (receipt.world_id != target.native_world_id
            or receipt.initialization_id != target.provisioning_id):
        raise WorldGraphBindingError("Reviewed initialization returned a different World operation.", status_code=502)

    services = (authority_validator or _validate_with_mind)(target.native_world_id)
    authority = services.binding
    if (authority.genesis != "reviewed_world_initialization"
            or authority.dungeonmind_first_revision_id != receipt.published_revision_id):
        raise WorldGraphBindingError("Reserved World requires its reviewed Graph genesis.", status_code=502)
    head_id = _validated_head_and_revision(services, target.native_world_id)
    try:
        verified = services.bundle.reviewed_world_initializations.get_for_world(target.native_world_id)
        if (verified is None or verified.world_id != target.native_world_id
                or verified.initialization_id != target.provisioning_id
                or verified.published_revision_id != receipt.published_revision_id
                or verified.command_sha256 != receipt.command_sha256
                or verified.source_plan_id != plan_id
                or verified.source_plan_sha256 != plan_digest.removeprefix("sha256:")
                or verified.campaign_id is not None):
            raise WorldGraphBindingError("Reviewed initialization proof does not match this plan.", status_code=502)
        # Receipt reads verify D0 bytes and its null parent in Core. Also verify
        # that the current head actually descends from that D0, including retries
        # after later ordinary child publication. No arbitrary history cap.
        current = head_id
        seen: set[str] = set()
        while True:
            if current in seen:
                raise WorldGraphBindingError("Native Graph ancestry contains a cycle.", status_code=502)
            seen.add(current)
            stored = services.bundle.world_graph.get_revision(target.native_world_id, current)
            if (stored is None or stored.revision.world_id != target.native_world_id
                    or stored.revision.revision_id != current):
                raise WorldGraphBindingError("Native Graph ancestry could not be verified.", status_code=502)
            parent = stored.revision.parent_revision_id
            if current == receipt.published_revision_id:
                if parent is not None:
                    raise WorldGraphBindingError("Reviewed Graph genesis has a parent.", status_code=502)
                break
            if parent is None:
                raise WorldGraphBindingError("Native head does not descend from reviewed genesis.", status_code=502)
            current = parent
    except WorldGraphBindingError:
        raise
    except Exception as exc:
        raise WorldGraphBindingError("Reviewed Graph proof is unavailable; retry the original request.", status_code=503) from exc

    if isinstance(binding, NativeGraphBindingRecord):
        if binding.initialization_revision_id != receipt.published_revision_id:
            raise WorldGraphBindingError("Active World has a different initialization proof.")
        # This binding is immutable for this operation; a concurrent deactivate
        # must not be acknowledged as successful original-confirm recovery.
        current, current_revision = _load_binding_snapshot(managed_world_id)
        if current_revision != revision or current != initial:
            raise WorldGraphBindingError("World binding changed during initialization recovery.")
        return current

    active = NativeGraphBindingRecord(
        native_world_id=target.native_world_id, status="active",
        binding_version=target.binding_version, provisioning_id=target.provisioning_id,
        initialization_revision_id=receipt.published_revision_id,
        validated_at=_utc_now_iso(), validated_head_revision_id=head_id,
    )
    updated = initial.model_copy(update={"native_graph_binding": active})
    try:
        return _save_binding_record(updated, revision)
    except WorldGraphBindingError as exc:
        raise WorldGraphBindingError(
            "Graph was published; activation must retry the original reviewed request.", status_code=503,
        ) from exc



class _NativeFirstWorldReadOnlyRepository:
    """Permit public recovery reads and fail closed on any attempted write."""

    def __init__(self, repository):
        self._repository = repository

    def __getattr__(self, name):
        if not (name.startswith("get_") or name.startswith("open_") or name == "head_events"):
            raise WorldGraphBindingError("Native activation attempted a non-read operation.", status_code=502)
        return getattr(self._repository, name)


def activate_native_first_world(managed_world_id, *, plan, repository,
                                principal_subject, authorize_world=None):
    """Reverify the signed native request, then CAS its exact APP reservation."""
    from dungeonmind.application.vnext.materialization import GovernedPublicationIdentity
    from dungeonmind.application.vnext.prospective_aliases import publish_prospective_alias_contribution
    from apps.live_control_server.services import native_first_world_publication as native
    from apps.live_control_server.services.native_first_world_compilation import bind_first_world_native_intent
    from graph_memory.vnext.domain_runtime import resolve_dungeonbuddy_descriptors

    if type(principal_subject) is not str or not principal_subject.strip():
        raise WorldGraphBindingError("A current confirming principal is required.", status_code=403)
    plan = native.decode_native_plan(plan, principal_subject=principal_subject)
    if managed_world_id != plan.world_id:
        raise WorldGraphBindingError("Native review belongs to a different World.")
    native._authorize(authorize_world, managed_world_id)
    initial, revision = _load_binding_snapshot(_validate_world_id(managed_world_id))
    target = plan.native_target
    binding = initial.native_graph_binding
    if (binding is None or binding.status not in {"provisioning", "active"}
            or binding.native_world_id != target.native_world_id
            or binding.binding_version != target.binding_version
            or binding.provisioning_id != target.provisioning_id):
        raise WorldGraphBindingError("World reservation changed after native review.")
    readonly = _NativeFirstWorldReadOnlyRepository(repository)
    parent, bindings = native.resolve_native_first_world_stages(readonly, plan, recovery_only=True)
    compilation = bind_first_world_native_intent(
        native._intent(plan), parent=parent, native_space_id=target.native_world_id,
        bindings=bindings, produced_at=native._time(plan.created_at),
    )
    domain, profile = resolve_dungeonbuddy_descriptors(
        domain_ref=plan.domain_contract_ref, profile_ref=plan.target_profile_ref,
    )
    # Core recomputes the complete command/result; the adapter forbids a hidden
    # publication if a receipt is missing or inconsistent during activation.
    publication = publish_prospective_alias_contribution(
        parent=parent, request=compilation.request, dispositions=compilation.dispositions,
        publication=GovernedPublicationIdentity(
            (plan.publication_id,), native._time(plan.created_at), parent.revision_id,
        ), publication_id=plan.publication_id, domain_contract=domain,
        semantic_profile=profile, repository=readonly,
    )
    receipt = publication.publication_receipt
    if receipt.space_id != target.native_world_id or receipt.publication_id != plan.publication_id:
        raise WorldGraphBindingError("Native publication identity changed.", status_code=502)
    head = readonly.get_head(target.native_world_id)
    if head is None:
        raise WorldGraphBindingError("Native publication has no current head.", status_code=502)
    # The original signed stages and receipt above must still match. Later
    # record edits have no snapshot payload and only need an ancestry proof.
    from apps.live_control_server.integrations.dungeonmind.record_document_source import _database
    from dungeonmind.infrastructure.postgres.record_lineage import read_retained_record_lineage_if_active

    def allowed(_, space, tip, ancestor):
        native._authorize(authorize_world, managed_world_id)
        return (space, tip, ancestor) == (
            target.native_world_id, head.head_revision_id, receipt.published_revision_id,
        )

    database = _database(repository)
    if database is None or read_retained_record_lineage_if_active(
        database, space_id=target.native_world_id, revision_id=head.head_revision_id,
        ancestor_revision_id=receipt.published_revision_id, authorize=allowed,
    ) is None:
        native._history(readonly, target.native_world_id, head.head_revision_id, receipt.published_revision_id)
    genesis = native._verify_genesis(readonly, plan.source_stage, target.native_world_id, parent.revision_id)
    native._authorize(authorize_world, managed_world_id)
    current, current_revision = _load_binding_snapshot(managed_world_id)
    if current_revision != revision or current != initial:
        raise WorldGraphBindingError("World changed while native publication was verified.")
    if isinstance(binding, NativeGraphBindingRecord):
        if binding.initialization_revision_id != genesis.published_revision_id:
            raise WorldGraphBindingError("Active World has a different native genesis.")
        return current
    active = NativeGraphBindingRecord(
        native_world_id=target.native_world_id, status="active",
        binding_version=target.binding_version, provisioning_id=target.provisioning_id,
        initialization_revision_id=genesis.published_revision_id,
        validated_at=_utc_now_iso(), validated_head_revision_id=head.head_revision_id,
    )
    return _save_binding_record(initial.model_copy(update={
        "native_graph_binding": active, "schema_version": RECORD_SCHEMA,
    }), revision)


def _record_initialization(repository, initial, head_id, check, *, child=None):
    from dungeonmind.application.vnext.errors import KnowledgeStaleParentRevisionError
    from dungeonmind.domain.errors import PersistenceIntegrityError
    from dungeonmind.infrastructure.postgres.record_genesis import GenesisSelection, read_record_genesis
    from dungeonmind.infrastructure.postgres.record_head import read_record_head_if_active
    from apps.live_control_server.integrations.dungeonmind import native_world_source_admission as source
    from apps.live_control_server.integrations.dungeonmind.record_document_source import _database

    database = _database(repository)
    if database is None:
        return None
    space = initial.native_graph_binding.native_world_id
    pin = GenesisSelection(space, source._stable_id("dmb-world-genesis", space), head_id, child)

    def allow_head(_, target, revision):
        check()
        return (target, revision) == (space, head_id)

    def allow_initialization(_, selected):
        check()
        return selected == pin

    try:
        if read_record_head_if_active(
            database, space_id=space, expected_revision_id=head_id, authorize=allow_head,
        ) is None:
            return None
        proof = read_record_genesis(database, selection=pin, authorize=allow_initialization)
    except KnowledgeStaleParentRevisionError as exc:
        raise WorldGraphBindingError("The Graph changed while opening. Please retry.") from exc
    except PersistenceIntegrityError as exc:
        raise WorldGraphBindingError("Publication does not descend from the reserved genesis.") from exc
    root = proof.revision
    domain, profile = source._genesis_descriptors()
    if (
        root.created_at != source._parse_timestamp(initial.created_at, field="managed World created_at")
        or root.domain_contract_ref.domain_id != domain.domain_id
        or root.domain_contract_ref.domain_revision != domain.domain_revision
        or root.domain_contract_ref.descriptor_sha256 != source.DUNGEONBUDDY_DOMAIN_DIGEST
        or root.semantic_profile_ref.profile_id != profile.profile_id
        or root.semantic_profile_ref.profile_revision != profile.profile_revision
        or root.semantic_profile_ref.descriptor_sha256 != source.DUNGEONBUDDY_PROFILE_DIGEST
    ):
        raise WorldGraphBindingError("Native source genesis differs from this reservation.")
    return proof.receipt


def _snapshot_initialization(repository, space, head, published_revision_id):
    from dungeonmind.application.vnext import get_publication_receipt
    from dungeonmind.application.vnext.materialization import (
        NATIVE_AUDIENCE_GRAPH_SCHEMA, NATIVE_VNEXT_GRAPH_SCHEMA, encode_native_graph_payload,
    )

    from apps.live_control_server.integrations.dungeonmind.native_world_source_admission import (
        _genesis_descriptors, _stable_id,
    )

    operation = _stable_id("dmb-world-genesis", space)
    receipt = get_publication_receipt(space, operation, repository=repository)
    if receipt is None or receipt.space_id != space or receipt.expected_parent_revision_id is not None:
        raise WorldGraphBindingError("Native source genesis proof is unavailable.")
    genesis = receipt.published_revision_id
    domain, profile = _genesis_descriptors()
    empty = encode_native_graph_payload(entities={}, assertions={}, aliases={}, evidence={})
    current = head.head_revision_id
    seen = set()
    verified_genesis = False
    while current not in seen:
        seen.add(current)
        stored = repository.get_revision(space, current)
        if stored is None or stored.revision.space_id != space or stored.revision.revision_id != current:
            current = None
            break
        parent = stored.revision.parent_revision_id
        if current == genesis and parent is None:
            if (
                stored.revision.graph_schema in {NATIVE_VNEXT_GRAPH_SCHEMA, NATIVE_AUDIENCE_GRAPH_SCHEMA}
                and stored.revision.operation_ids == [operation]
                and stored.revision.graph_payload_sha256 == receipt.graph_payload_sha256
                and stored.revision.domain_contract_ref.domain_id == domain.domain_id
                and stored.revision.domain_contract_ref.domain_revision == domain.domain_revision
                and stored.revision.semantic_profile_ref.profile_id == profile.profile_id
                and stored.revision.semantic_profile_ref.profile_revision == profile.profile_revision
                and stored.graph_payload == empty
            ):
                verified_genesis = True
                break
        if parent is None:
            current = None
            break
        current = parent
    if not verified_genesis or published_revision_id == genesis or published_revision_id not in seen:
        raise WorldGraphBindingError("Reviewed publication does not descend from the reserved genesis.")
    return receipt


def activate_native_source_graph(managed_world_id, *, identity, repository, published_revision_id):
    """Activate the exact reservation after a reviewed native publication."""
    initial, revision = _load_binding_snapshot(managed_world_id)
    binding = initial.native_graph_binding
    if (
        binding is None or binding.status not in {"provisioning", "active"}
        or identity.managed_world_id != initial.world_id
        or binding.native_world_id != identity.native_world_id
        or binding.binding_version != identity.binding_version
        or binding.provisioning_id != identity.provisioning_id
        or identity.provisioning_id is None
    ):
        raise WorldGraphBindingError("World reservation changed during publication.")

    space = binding.native_world_id
    head = repository.get_head(space)
    if head is None:
        raise WorldGraphBindingError("Native Graph head is unavailable.")

    def check():
        current, version = _load_binding_snapshot(managed_world_id)
        if version != revision or current != initial:
            raise WorldGraphBindingError("World reservation changed during publication.")

    if not published_revision_id:
        raise WorldGraphBindingError("A reviewed publication is required.")
    receipt = _record_initialization(repository, initial, head.head_revision_id, check, child=published_revision_id)
    if receipt is None:
        receipt = _snapshot_initialization(repository, space, head, published_revision_id)
    genesis = receipt.published_revision_id
    check()
    if repository.get_head(space) != head:
        raise WorldGraphBindingError("The Graph changed while opening. Please retry.")
    if isinstance(binding, NativeGraphBindingRecord):
        if binding.initialization_revision_id != genesis:
            raise WorldGraphBindingError("Active World has a different initialization proof.")
        return initial

    active = NativeGraphBindingRecord(
        native_world_id=space,
        status="active",
        binding_version=binding.binding_version,
        provisioning_id=binding.provisioning_id,
        initialization_revision_id=genesis,
        validated_at=_utc_now_iso(),
        validated_head_revision_id=head.head_revision_id,
    )
    updated = initial.model_copy(update={"native_graph_binding": active, "schema_version": RECORD_SCHEMA})
    return _save_binding_record(updated, revision)


def initialize_empty_world_graph(managed_world_id, *, authorize_world):
    """Initialize a reserved Graph, retaining any already-admitted sources."""
    from application_state.world_catalog.purge import WorldRemovalPending, world_publication_guard

    authorize_world(managed_world_id)
    initial, revision = _load_binding_snapshot(_validate_world_id(managed_world_id))
    binding = initial.native_graph_binding
    if isinstance(binding, NativeGraphBindingRecord) and binding.status == "active":
        return initial
    if not isinstance(binding, NativeGraphProvisioningRecord):
        raise WorldGraphBindingError("This World has no reserved Graph to initialize.")
    try:
        with world_publication_guard(initial.world_id, binding.native_world_id):
            return _open_reserved_graph(initial, revision, binding, authorize_world)
    except WorldRemovalPending as exc:
        raise WorldGraphBindingError("World removal prevents Graph initialization.") from exc


def _open_reserved_graph(initial, revision, binding, authorize_world):
    from types import SimpleNamespace
    from apps.live_control_server.integrations.dungeonmind import native_world_source_admission as source
    from apps.live_control_server.services import native_first_world_publication as native

    managed_world_id = initial.world_id

    def authorize_reservation(world_id):
        authorize_world(world_id)
        current, _ = _load_binding_snapshot(world_id)
        if current.native_graph_binding != binding:
            raise WorldGraphBindingError("The World Graph reservation changed. Please retry.")
    repository = source._repository()
    source._ensure_native_source_space(
        repository, managed_world_id, binding.native_world_id, authorize_world=authorize_reservation,
        opening_empty_world=True,
    )
    head = repository.get_head(binding.native_world_id)
    if head is None:
        raise WorldGraphBindingError("The new Graph could not be initialized.", status_code=503)
    stage = SimpleNamespace(
        genesis_initialization_id=source._stable_id("dmb-world-genesis", binding.native_world_id),
        genesis_created_at=initial.created_at,
    )
    # This verifies every revision is source-only and the exact, empty genesis
    # belongs to this reservation; it never publishes semantic Graph content.
    receipt = _record_initialization(
        repository, initial, head.head_revision_id, lambda: authorize_reservation(managed_world_id),
    )
    if receipt is None:
        receipt = native._verify_genesis(repository, stage, binding.native_world_id, head.head_revision_id)
    if receipt.space_id != binding.native_world_id or receipt.expected_parent_revision_id is not None:
        raise WorldGraphBindingError("The new Graph initialization proof is invalid.")
    authorize_world(managed_world_id)
    current, current_revision = _load_binding_snapshot(managed_world_id)
    if current_revision != revision or current != initial:
        raise WorldGraphBindingError("The World changed while its Graph was opening. Please retry.")
    latest = repository.get_head(binding.native_world_id)
    if latest is None or latest.head_revision_id != head.head_revision_id:
        raise WorldGraphBindingError("The Graph changed while opening. Please retry.")
    active = NativeGraphBindingRecord(
        native_world_id=binding.native_world_id, status="active",
        binding_version=binding.binding_version, provisioning_id=binding.provisioning_id,
        initialization_revision_id=receipt.published_revision_id,
        validated_at=_utc_now_iso(), validated_head_revision_id=head.head_revision_id,
    )
    return _save_binding_record(initial.model_copy(update={
        "native_graph_binding": active, "schema_version": RECORD_SCHEMA,
    }), revision)


def deactivate_native_graph_binding(
    managed_world_id: str,
    *,
    expected_binding_version: int,
) -> WorldContainerRecord:
    """Deactivate by exact metadata CAS; MIND availability is irrelevant."""
    cleaned_managed_id = _validate_world_id(managed_world_id)
    if isinstance(expected_binding_version, bool) or expected_binding_version < 0:
        raise WorldGraphBindingError("Expected binding version must be non-negative.", status_code=422)

    current, revision = _load_binding_snapshot(cleaned_managed_id)
    _require_expected_version(current, expected_binding_version)
    binding = current.native_graph_binding
    if binding is None:
        raise WorldGraphBindingError("Managed World has no native Graph binding to deactivate.")
    if isinstance(binding, NativeGraphProvisioningRecord):
        raise WorldGraphBindingError("A source identity reservation is not an active Graph binding.")
    if binding.status == "inactive":
        return current
    inactive = binding.model_copy(update={"status": "inactive", "binding_version": binding.binding_version + 1})
    return _save_binding_record(current.model_copy(update={"native_graph_binding": inactive}), revision)


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


__all__ = [
    "BindNativeGraphRequest",
    "DeactivateNativeGraphBindingRequest",
    "WorldGraphBindingError",
    "bind_native_graph",
    "activate_reviewed_native_graph",
    "deactivate_native_graph_binding",
]
