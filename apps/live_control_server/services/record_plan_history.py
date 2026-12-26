"""Reopen only the original grants of a saved citation or trace."""

from contextlib import contextmanager

from dungeonmind.application.vnext import list_admitted_native_text_sources
from dungeonmind.domain.errors import DungeonMindError
from dungeonmind.infrastructure.postgres.record_assertion import open_record_assertions_if_active
from dungeonmind.infrastructure.postgres.record_head import RecordHead, read_retained_record_metadata_if_active
from dungeonmind.infrastructure.postgres.record_passage import open_record_passage_if_active

from application_state.errors import ApplicationStateError

from ..integrations.dungeonmind import native_registry_source as native
from .native_graph_record_assertion import _options
from .native_statement_answer_context import authority as descriptor
from .record_statement_read import plan_records


def _matches(identity, authority):
    return (descriptor(identity.domain_contract_ref, "domain") == authority.domain_ref.model_dump()
            and descriptor(identity.semantic_profile_ref, "profile") == authority.profile_ref.model_dump())


def retained_support_head(repo, authority, principal):
    """None delegates a snapshot or a repository with its own access policy."""
    if type(repo) not in (native._GraphRepository, native.GraphReadRepository):
        return None
    try:
        records = plan_records(repo, authority, principal)
        pin = records.pin
        expected = pin.native_world_id, pin.revision_id
        head = read_retained_record_metadata_if_active(
            repo.record_database, space_id=pin.native_world_id, revision_id=pin.revision_id,
            authorize=lambda _, space, revision: (space, revision) == expected and records.allowed(),
        )
        if head is None:
            return None
        if ((head.space_id, head.revision_id) != expected
                or not _matches(head, authority)
                or head.source_epoch < authority.acquisition_epoch):
            raise ValueError("Historical native query authority changed")
        records.epoch = head.source_epoch
        records.check_release()
        return head
    except (ApplicationStateError, PermissionError, DungeonMindError) as exc:
        raise ValueError("Historical native query unavailable") from exc


def require_recovery_source(context, source):
    """Checkpoint recovery needs the full recap extent of the same source view."""
    from ..integrations.dungeonmind.native_corpus_source import NativeCorpusContext

    head = context.pinned
    authority = context.query.authority
    if not isinstance(source, NativeCorpusContext) or source.principal != context.principal:
        raise ValueError("Missing current source context for Graph recovery")
    current = source.authority
    access = source.access
    fields = ("managed_world_id", "native_world_id", "binding_version", "revision_id", "domain_ref", "profile_ref")
    if (any(getattr(current, key) != getattr(authority, key) for key in fields)
            or current.acquisition_epoch != head.source_epoch
            or (access.space_id, access.revision_id, access.source_view.epoch)
            != (head.space_id, head.revision_id, head.source_epoch)
            or (access.parsed.identity.space_id, access.parsed.identity.revision_id)
            != (head.space_id, head.revision_id)
            or not _matches(access.parsed.identity, authority)
            or any(getattr(source.binding, key) != getattr(current, key)
                   for key in ("managed_world_id", "native_world_id", "binding_version", "provisioning_id"))
            or source.resolve_identity(authority.managed_world_id) != source.binding):
        raise ValueError("Reopened sources differ from the retained Graph query")


@contextmanager
def assertion_grant(context, identities, principal):
    """Read all authorized assertions within one grant-wide passage budget."""
    head = context.pinned
    keys = tuple(identities)
    try:
        records = plan_records(context.repository, context.query.authority, principal)
        records.epoch = head.source_epoch
        options = _options(records.bound, records.pin, principal, keys, require_access=records.require_access)
        options["source_projection"] = records._sources
        with open_record_assertions_if_active(
            records.repo.record_database, assertion_ids=keys, **options
        ) as selected:
            if selected is None:
                raise ValueError("Assertion storage changed")
            access = selected.support
            if ((access.space_id, access.revision_id, access.source_view.epoch)
                    != (head.space_id, head.revision_id, head.source_epoch)
                    or not _matches(access.parsed.identity, context.query.authority)):
                raise ValueError("Historical assertion authority changed")
            for key, result in zip(keys, selected.results, strict=True):
                if (result.requested_assertion_id != key
                        or (result.assertion is not None and result.assertion.assertion_id != key)):
                    raise ValueError("Historical assertion selection changed")
            yield selected
        records.check_release()
    except (ApplicationStateError, PermissionError, DungeonMindError) as exc:
        raise ValueError("Selected assertion access unavailable") from exc


def _one_source(access, keys):
    catalog = list_admitted_native_text_sources(access, evidence_ref_ids=keys)
    if not catalog.complete or len(catalog.sources) != 1 or catalog.sources[0].evidence_ref_ids != keys:
        raise ValueError("Citations do not identify one available source")
    return catalog.sources[0]


@contextmanager
def cited_source(context, keys):
    """Resolve only the cited metadata. Verify editable grants before releasing the page."""
    from dataclasses import replace

    head = context.pinned
    if not isinstance(head, RecordHead):
        yield _one_source(head[1], keys)
        return
    try:
        records = plan_records(context.repository, context.query.authority, context.principal)
        records.epoch = head.source_epoch
        source = None
        for key in keys:
            options = _options(records.bound, records.pin, context.principal, key,
                               require_access=records.require_access)
            options["source_projection"] = records._sources
            with open_record_passage_if_active(
                records.repo.record_database, evidence_ref_id=key, **options
            ) as selected:
                if selected is None or selected.head != head:
                    raise ValueError("Citation authority changed")
                entry = _one_source(selected.access, (key,))
                if source is None:
                    source = entry
                elif (source.source_artifact, source.source_revision, source.origin) != (
                    entry.source_artifact, entry.source_revision, entry.origin,
                ):
                    raise ValueError("Citations identify different sources")
        if source is None:
            raise ValueError("Missing citation evidence")
        records.check_release()
        yield replace(source, evidence_ref_ids=keys)
        records.check_release()
    except (ApplicationStateError, PermissionError, DungeonMindError) as exc:
        raise ValueError("Citation source unavailable") from exc
