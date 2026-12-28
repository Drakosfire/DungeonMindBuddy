"""Shared native Core context for current readers and reviewed preparation.

This module performs no directory discovery or source admission.
"""
from __future__ import annotations

from collections import OrderedDict
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from functools import wraps
from threading import Lock
from time import perf_counter
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from fastapi.encoders import jsonable_encoder
from pydantic_core import to_jsonable_python
from dungeonmind.application.vnext.errors import KnowledgeReadContextIntegrityError
from dungeonmind.application.vnext.provenance import validate_provenance_snapshot_integrity
from dungeonmind.contracts.vnext.domain import Assertion

from dungeonmind.application.vnext import (
    list_admitted_native_text_sources,
    open_native_graph_overview_context,
    open_native_text_source_access_context,
)
from dungeonmind.infrastructure.postgres import PostgresDatabase, PostgresNativeSourceEvidenceRepository
from dungeonmind.infrastructure.postgres.record_admission import (
    RecordAdmissionSelection,
    read_record_admission_if_active,
)
from dungeonmind.infrastructure.postgres.record_allocation import (
    RecordAllocationSelection,
    read_record_allocation_if_active,
)
from dungeonmind.infrastructure.postgres.record_lineage import read_retained_record_lineage_if_active
from dungeonmind.infrastructure.postgres.record_head import read_retained_record_metadata_if_active
from dungeonmind.infrastructure.postgres.vnext_knowledge import VerifiedKnowledgeRevisionCache
from apps.live_control_server import config
from apps.live_control_server.services.managed_world_graph_projection import (
    resolve_managed_world_binding,
    resolve_managed_world_binding_for_owner,
    resolve_managed_world_binding_with_support,
)
from graph_memory.vnext.domain_runtime import GM_LABEL, PLAYER_LABEL, resolve_dungeonbuddy_descriptors

from .native_document_support import project_current_document_sources


class SourceVerificationProofPool:
    """Explicit per-worker retention; pin identity selects a slot, never authority.

    Two Core proof objects each enforce a 32 MiB content cap. Core still fetches and
    compares the complete current source on every use. Detached in-flight slots
    are request-owned until completion and are not counted as retained pool RSS.
    """
    max_bytes = 64 * 1024 * 1024

    def __init__(self):
        self._lock = Lock()
        self._entries = OrderedDict()

    def for_pin(self, pin):
        return self.for_scope(pin.native_world_id, pin.revision_id)

    def for_scope(self, native_world_id: str, revision_id: str | None):
        # A moving head uses one bounded slot. Core still keys each proof by
        # the exact revision and the complete current source row.
        key = (native_world_id, revision_id)
        with self._lock:
            if key in self._entries:
                self._entries.move_to_end(key)
                return self._entries[key]
            cache = VerifiedKnowledgeRevisionCache(max_bytes=self.max_bytes // 2)
            self._entries[key] = cache
            if len(self._entries) > 2:
                self._entries.popitem(last=False)
            return cache

    @property
    def retained_bytes(self):
        with self._lock:
            return sum(cache.retained_bytes for cache in self._entries.values())


source_verification_caches = SourceVerificationProofPool()


def record_database() -> PostgresDatabase:
    """Database for authorized record commands. Inspections use read_repository."""
    return PostgresDatabase(config.world_graph_authority_database_url())


class _GraphRepository(PostgresNativeSourceEvidenceRepository):
    """Use this repository's own connection settings for descriptor checks."""

    def __init__(self, database, **kwargs):
        super().__init__(database, **kwargs)
        self.record_database = database


def repository(*, verification_cache=None):
    return _GraphRepository(
        PostgresDatabase(config.world_graph_authority_database_url()),
        verification_cache=verification_cache,
        source_read_projection=project_current_document_sources,
    )


class ConnectionHeadChanged(Exception):
    """The inspected connection was on a different Graph head."""


def withdraw_support(source, *, expected_head, authorize):
    """Fence the native withdrawal inside its own transaction.

    Check the inspected head after Core takes the authority epoch lock.
    A concurrent publication either finishes first or waits for this commit.
    Raising here rolls back both the epoch and the withdrawal.
    """
    class WithdrawalDatabase(PostgresDatabase):
        @contextmanager
        def transaction(self):
            with super().transaction() as connection:
                yield connection
                if expected_head is not None:
                    row = connection.execute(
                        "SELECT head_revision_id FROM dungeonmind.knowledge_heads "
                        "WHERE space_id = %s FOR SHARE", (source.space_id,),
                    ).fetchone()
                    if not row or row["head_revision_id"] != expected_head:
                        raise ConnectionHeadChanged
                authorize()

    database = WithdrawalDatabase(config.world_graph_authority_database_url())
    return PostgresNativeSourceEvidenceRepository(database).withdraw_native_source(
        space_id=source.space_id, source_artifact_id=source.source_artifact_id,
        source_revision_id=source.source_revision_id)


def allows_direct_record_metadata(repo) -> bool:
    """Only built-in repository types may bypass a full revision read."""
    return type(repo) in (_GraphRepository, GraphReadRepository)


def descriptors(repo, space_id, revision_id):
    # Hosts authorize the selection. Never bypass a wrapper's get_revision
    # policy or substitute the current head for an older prepared change.
    revision = None
    if allows_direct_record_metadata(repo):
        try:
            revision = read_retained_record_metadata_if_active(
                repo.record_database,
                space_id=space_id,
                revision_id=revision_id,
                authorize=lambda _conn, space, pin: space == space_id and pin == revision_id,
            )
        except KnowledgeReadContextIntegrityError as exc:
            raise ValueError("Selected native World revision is missing") from exc
        if revision is not None and (
            revision.space_id != space_id or revision.revision_id != revision_id
        ):
            raise ValueError("Selected native World revision does not match")
    if revision is None:
        snapshot = repo.get_revision(space_id, revision_id)
        if snapshot is None:
            raise ValueError("Selected native World revision is missing")
        revision = snapshot.revision
    return resolve_dungeonbuddy_descriptors(
        domain_ref=revision.domain_contract_ref,
        profile_ref=revision.semantic_profile_ref,
    )


def proposal_admission(repo, access, admission_id, opened):
    """Verify provenance of admitted text without granting access to sibling spans."""
    if opened.status != "available":
        raise ValueError("Proposal source unavailable")
    space = access.space_id
    receipt = None
    if type(repo) in (_GraphRepository, GraphReadRepository):
        pin = RecordAdmissionSelection(
            space_id=space,
            revision_id=access.revision_id,
            source_epoch=access.source_view.epoch,
            admission_id=admission_id,
            evidence_ref_id=opened.evidence_ref_id,
            source_artifact_id=opened.source_artifact_id,
            source_revision_id=opened.source_revision_id,
            body_sha256=opened.body_sha256,
        )
        receipt = read_record_admission_if_active(
            repo.record_database,
            selection=pin,
            authorize=lambda _conn, selected: type(selected.source_epoch) is int and selected == pin,
        )
    if receipt is None:
        receipt = repo.get_native_source_admission_receipt(space, admission_id)
        if receipt is None or (
            receipt.space_id != space or receipt.admission_id != admission_id
            or repo.get_publication_receipt(space, admission_id) != receipt.publication_receipt
        ):
            raise ValueError("Proposal source admission unavailable")
    if (
        receipt.publication_receipt.space_id != space
        or receipt.publication_receipt.publication_id != admission_id
        or receipt.source_authority_epoch > access.source_view.epoch
        or receipt.source_artifact_id != opened.source_artifact_id
        or receipt.source_revision_id != opened.source_revision_id
        or receipt.origin is None
        or not any(b.evidence_ref_id == opened.evidence_ref_id for b in receipt.bindings)
    ):
        raise ValueError("Proposal admission differs from admitted text")
    return receipt


def statement_admission(repo, space, access, proof, digest, *, converted_access=None):
    """Verify a stored statement's source before opening its exact clause."""
    if type(repo) not in (_GraphRepository, GraphReadRepository):
        return None
    extended = set(proof) == {"source_evidence_extension_id", "evidence_ref_id"}
    if extended:
        if converted_access is None and read_retained_record_metadata_if_active(
            repo.record_database, space_id=space, revision_id=access.revision_id,
            authorize=lambda _, world, revision: world == access.space_id and revision == access.revision_id,
        ) is None:
            return None
    elif set(proof) != {"source_admission_id", "evidence_ref_id"}:
        return None
    key = proof["evidence_ref_id"]
    catalog = list_admitted_native_text_sources(access, evidence_ref_ids=(key,))
    if (
        not catalog.complete or len(catalog.sources) != 1
        or catalog.space_id != space or access.space_id != space
        or catalog.revision_id != access.revision_id
        or catalog.source_authority_epoch != access.source_view.epoch
    ):
        raise ValueError("Statement evidence unavailable")
    source, = catalog.sources
    if source.evidence_ref_ids != (key,) or source.source_revision.content_sha256 != digest:
        raise ValueError("Statement source identity changed")
    identity = dict(
        space_id=space, revision_id=access.revision_id, source_epoch=access.source_view.epoch,
        evidence_ref_id=key, source_artifact_id=source.source_artifact.source_artifact_id,
        source_revision_id=source.source_revision.source_revision_id, body_sha256=digest,
    )
    if extended:
        from dungeonmind.infrastructure.postgres.record_extension_passage import (
            RecordExtensionLookup, read_record_extension_passage,
        )

        pin = RecordExtensionLookup(**identity, extension_id=proof["source_evidence_extension_id"])
        passage = read_record_extension_passage(
            repo.record_database, selection=pin,
            authorize=lambda _, selected: selected == pin and (converted_access is None or converted_access()),
        )
        if (
            passage.extension is None or passage.extension.extension_id != pin.extension_id
            or passage.receipt.origin is None or passage.receipt.origin != source.origin
            or passage.receipt.publication_receipt.space_id != space
            or passage.receipt.publication_receipt.publication_id != passage.extension.original_admission_id
            or passage.receipt.source_artifact_id != pin.source_artifact_id
            or passage.receipt.source_revision_id != pin.source_revision_id
        ):
            raise ValueError("Statement extension differs from admitted source")
        return passage
    pin = RecordAdmissionSelection(**identity, admission_id=proof["source_admission_id"])
    receipt = read_record_admission_if_active(
        repo.record_database, selection=pin,
        authorize=lambda _conn, selected: type(selected.source_epoch) is int and selected == pin,
    )
    converted = None
    if receipt is None:
        if converted_access is None:
            return None
        from dungeonmind.infrastructure.postgres.record_converted_passage import read_converted_passage

        converted = read_converted_passage(
            repo.record_database, selection=pin,
            authorize=lambda _, selected: converted_access() and selected == pin,
        )
        receipt = converted.receipt
    if (
        receipt.publication_receipt.space_id != space
        or receipt.publication_receipt.publication_id != pin.admission_id
        or receipt.source_authority_epoch > pin.source_epoch
        or receipt.source_artifact_id != pin.source_artifact_id
        or receipt.source_revision_id != pin.source_revision_id
        or receipt.origin is None or receipt.origin != source.origin
    ):
        raise ValueError("Statement record source differs from selected evidence")
    return converted or receipt


def statement_publication(repo, space_id, revision_id, publication_id, entity_id):
    """Restrict the original allocation to the admitted statement and selected revision."""
    if type(repo) not in (_GraphRepository, GraphReadRepository):
        return None
    pin = RecordAllocationSelection(space_id, revision_id, publication_id, "statement", entity_id)
    found = read_record_allocation_if_active(
        repo.record_database, selection=pin, authorize=lambda _conn, selected: selected == pin,
    )
    if found is None:
        return None
    if found.publication is None:
        raise ValueError("Missing original statement publication")
    return found.publication


def retained_lineage(repo, space_id, revision_id, ancestor_id):
    """Read only links between the host's authorized selection and original publication."""
    if type(repo) not in (_GraphRepository, GraphReadRepository):
        return None
    return read_retained_record_lineage_if_active(
        repo.record_database,
        space_id=space_id,
        revision_id=revision_id,
        ancestor_revision_id=ancestor_id,
        authorize=lambda _conn, space, tip, root: (
            (space, tip, root) == (space_id, revision_id, ancestor_id)
        ),
    )


def binding(managed_world_id):
    return asdict(resolve_managed_world_binding(managed_world_id))


def binding_with_support(managed_world_id):
    bound, support = resolve_managed_world_binding_with_support(managed_world_id)
    return asdict(bound), support


def binding_for_owner(managed_world_id, owner_subject, *, include_graph_support):
    bound, support = resolve_managed_world_binding_for_owner(
        managed_world_id, owner_subject, include_graph_support=include_graph_support,
    )
    return asdict(bound), support


def access_context(repo, space_id):
    head = repo.get_head(space_id)
    if head is None:
        raise ValueError("native World has no head")
    domain, _ = descriptors(repo, space_id, head.head_revision_id)
    access = open_native_text_source_access_context(
        repository=repo,
        space_id=space_id,
        revision_id=head.head_revision_id,
        domain_contract=domain,
        audience_labels=(GM_LABEL, PLAYER_LABEL),
    )
    p = access.parsed
    context = {
        "space_id": space_id,
        "revision_id": p.revision_id,
        "graph_sha256": p.graph_payload_sha256,
        "source_epoch": access.source_view.epoch,
        "domain_ref": {
            "authority_id": p.domain_contract_ref.domain_id,
            "revision": p.domain_contract_ref.domain_revision,
            "descriptor_sha256": p.domain_contract_ref.descriptor_sha256,
        },
        "profile_ref": {
            "authority_id": p.semantic_profile_ref.profile_id,
            "revision": p.semantic_profile_ref.profile_revision,
            "descriptor_sha256": p.semantic_profile_ref.descriptor_sha256,
        },
    }
    return context, access


def verify_current_source_basis(repo, space_id, basis):
    head = repo.get_head(space_id)
    if (head is None or head.head_revision_id != basis["revision_id"]
            or repo.open_native_source_view(space_id).epoch != basis["source_epoch"]):
        raise ValueError("WorldGraph head or source authority changed during preparation")


class _TimedReadDatabase(PostgresDatabase):
    def __init__(self, database_url, measure):
        super().__init__(database_url)
        self._measure = measure

    def connect(self):
        start = perf_counter()
        try:
            return super().connect()
        finally:
            self._measure("core_db_connect", perf_counter() - start)


class GraphReadRepository(_GraphRepository):
    """Keep bounded Graph lookups on the same read-only connection configuration."""


def read_repository(*, verification_cache=None, measure=None):
    """Every inspection connection is read-only, including Core source reads."""
    dsn = config.world_graph_authority_database_url()
    options = conninfo_to_dict(dsn).get("options", "")
    read_dsn = make_conninfo(dsn, options=(options + " -c default_transaction_read_only=on").strip())
    database = PostgresDatabase(read_dsn) if measure is None else _TimedReadDatabase(read_dsn, measure)
    return GraphReadRepository(
        database,
        verification_cache=verification_cache,
        source_read_projection=project_current_document_sources,
    )


def _timed(method, name, measure):
    @wraps(method)
    def call(*args, **kwargs):
        start = perf_counter()
        try:
            return method(*args, **kwargs)
        finally:
            measure(name, perf_counter() - start)
    return call


class _TimedRead:
    """Time selected calls while preserving the repository's optional capabilities."""

    def __init__(self, target, phases, measure):
        self._target = target
        self._phases = phases
        self._measure = measure

    def __getattr__(self, name):
        method = getattr(self._target, name)
        phase = self._phases.get(name)
        return method if phase is None else _timed(method, phase, self._measure)


class _TimedParseCache:
    def __init__(self, cache, measure):
        self._cache = cache
        self._measure = measure

    def _parse_using(self, stored, load):
        return self._cache._parse_using(
            stored, _timed(load, "core_materialize", self._measure),
        )


@dataclass(frozen=True)
class GraphProvenanceProof:
    artifact_ids: tuple[str, ...]
    revision_ids: tuple[str, ...]
    fingerprint: str

    def matches(self, reader):
        snapshot = reader.get_provenance_snapshot(
            artifact_ids=self.artifact_ids, revision_ids=self.revision_ids,
        )
        validate_provenance_snapshot_integrity(
            snapshot, expected_artifact_ids=self.artifact_ids, expected_revision_ids=self.revision_ids,
        )
        return snapshot.fingerprint == self.fingerprint


class _GraphSourceView:
    """Retain only the identities and fingerprint from Core's actual listing read."""

    def __init__(self, view):
        self._view = view
        self.proof = None
        self._reads = 0

    def __getattr__(self, name):
        return getattr(self._view, name)

    def matches_graph_proof(self, proof):
        return proof.matches(self._view)

    def get_provenance_snapshot(self, *, artifact_ids, revision_ids):
        snapshot = self._view.get_provenance_snapshot(
            artifact_ids=artifact_ids, revision_ids=revision_ids,
        )
        self._reads += 1
        self.proof = GraphProvenanceProof(
            snapshot.requested_artifact_ids, snapshot.requested_revision_ids, snapshot.fingerprint,
        ) if self._reads == 1 else None
        return snapshot


class _GraphSourceReader:
    def __init__(self, reader):
        self._reader = reader

    def open_coherent_view(self):
        return _GraphSourceView(self._reader.open_coherent_view())


class _TimedSourceReader:
    def __init__(self, reader, measure):
        self._reader = reader
        self._measure = measure

    def open_coherent_view(self):
        return _TimedRead(
            self._reader.open_coherent_view(),
            {"get_provenance_snapshot": "core_provenance"},
            self._measure,
        )


def read_context(
    repo, space, revision, campaign, role="gm", *, scope_mode="campaign",
    parsed_cache=None, prefer_verified_source_rows=False, overview_facts=False, measure=None,
):
    from graph_memory.vnext.domain_runtime import (
        DungeonBuddyVNextProjectionInput, build_dungeonbuddy_read_context,
    )
    def resolve_domain(domain_ref, profile_ref):
        domain, _ = resolve_dungeonbuddy_descriptors(
            domain_ref=domain_ref, profile_ref=profile_ref,
        )
        return domain

    if measure is not None:
        repo = _TimedRead(repo, {
            "get_revision": "core_revision",
            "get_revision_for_native_read": "core_revision",
            "get_head_revision_for_native_read": "core_revision",
            "open_native_source_view": "core_source_epoch",
        }, measure)
        if parsed_cache is not None:
            parsed_cache = _TimedParseCache(parsed_cache, measure)
    context_inputs = dict(
        repository=repo, space_id=space, revision_id=revision, domain_contract=resolve_domain,
        parsed_cache=parsed_cache,
        audience_labels=(GM_LABEL, PLAYER_LABEL) if role == "gm" else (PLAYER_LABEL,),
    )
    access = (
        open_native_graph_overview_context(**context_inputs)
        if overview_facts else open_native_text_source_access_context(
            **context_inputs, prefer_verified_source_rows=prefer_verified_source_rows,
        )
    )
    domain, profile = resolve_dungeonbuddy_descriptors(
        domain_ref=access.parsed.domain_contract_ref,
        profile_ref=access.parsed.semantic_profile_ref,
    )
    source_reader = access.source_view
    if measure is not None:
        source_reader = _TimedSourceReader(source_reader, measure)
    if overview_facts:
        source_reader = _GraphSourceReader(source_reader)
    read = build_dungeonbuddy_read_context(
        parsed_revision=access.parsed,
        projection_input=DungeonBuddyVNextProjectionInput(
            world_id=space, revision_id=access.revision_id, scope_mode=scope_mode,
            campaign_id=campaign, role=role,
        ),
        source_reader=source_reader,
    )
    return read, access, domain, profile


def encode_native_record(record):
    """Encode immutable Core dataclasses without asdict's recursive deep copy."""
    return to_jsonable_python(
        record, fallback=lambda value: jsonable_encoder(value, sqlalchemy_safe=False)
    )


def assertion_contract(parsed):
    """Project an admitted immutable record into Core's public wire contract."""
    payload = encode_native_record(parsed)
    # Parsed literal records cache their canonical text; it is not a wire field.
    payload["value"].pop("canonical_json_text", None)
    metadata = payload["metadata"]
    metadata.pop("evidence_groups", None)
    if metadata.get("lifecycle") is not None:
        from dungeonmind.contracts.vnext import AssertionV2

        metadata.pop("standing")
        if metadata.get("explicit_release_allowed") is None:
            metadata.pop("explicit_release_allowed", None)
        return AssertionV2.model_validate(payload)
    metadata.pop("lifecycle", None)
    metadata.pop("explicit_release_allowed", None)
    return Assertion.model_validate(payload)
