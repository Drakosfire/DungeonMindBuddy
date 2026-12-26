"""Reopen only the original grants of a saved citation or trace."""

from dungeonmind.domain.errors import DungeonMindError
from dungeonmind.infrastructure.postgres.record_assertion import open_record_assertion_if_active
from dungeonmind.infrastructure.postgres.record_head import read_retained_record_metadata_if_active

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


def read_assertions(context, identities, principal, materialize):
    """Each scoped evidence view expires when its assertion transaction closes."""
    head = context.pinned
    reads, unavailable = [], []
    try:
        records = plan_records(context.repository, context.query.authority, principal)
        records.epoch = head.source_epoch
        for key in identities:
            options = _options(records.bound, records.pin, principal, key, require_access=records.require_access)
            options["source_projection"] = records._sources
            with open_record_assertion_if_active(
                records.repo.record_database, assertion_id=key, **options
            ) as selected:
                if selected is None:
                    raise ValueError("Assertion storage changed")
                result, access = selected.result, selected.support
                if (result.requested_assertion_id != key
                        or (result.assertion is not None and result.assertion.assertion_id != key)
                        or (access.space_id, access.revision_id, access.source_view.epoch)
                        != (head.space_id, head.revision_id, head.source_epoch)
                        or not _matches(access.parsed.identity, context.query.authority)):
                    raise ValueError("Historical assertion authority changed")
                found, missing = materialize((key,), (result,), access)
                reads.extend(found)
                unavailable.extend(missing)
        records.check_release()
    except (ApplicationStateError, PermissionError, DungeonMindError) as exc:
        raise ValueError("Selected assertion access unavailable") from exc
    return tuple(reads), tuple(unavailable)
