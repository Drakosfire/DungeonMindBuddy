"""Bind saved document and recap requests to Core's native source writer."""

from dungeonmind.domain.errors import PersistenceIntegrityError
from dungeonmind.infrastructure.postgres import PostgresNativeSourceEvidenceRepository
from dungeonmind.infrastructure.postgres.record_head import read_retained_record_metadata_if_active
from dungeonmind.infrastructure.postgres.record_source import RecordSourceCommand
from dungeonmind.infrastructure.postgres.record_source_receipts import (
    SourceOriginPage, read_origin_receipts, read_source_receipt,
)


def _database(repo):
    from . import native_registry_source as native

    # Only direct Core repositories. A wrapper may impose its own access policy.
    if type(repo) in (native._GraphRepository, native.GraphReadRepository):
        return repo.record_database
    if type(repo) is PostgresNativeSourceEvidenceRepository:
        return repo._database
    return None


def receipt(repo, space, key, check):
    database = _database(repo)
    if database is None:
        return repo.get_native_source_admission_receipt(space, key)

    def authorize(_conn, selected, operation):
        check()
        return (selected, operation) == (space, key)

    return read_source_receipt(database, space_id=space, admission_id=key, authorize=authorize)


def origin_page(repo, **options):
    database = _database(repo)
    if database is None:
        return repo.list_native_origin_admissions(**options)
    page = SourceOriginPage(**options)
    return read_origin_receipts(database, page=page, authorize=lambda _conn, pin: pin == page)


def metadata(repo, space, revision):
    database = _database(repo)
    if database is None:
        return None
    head = read_retained_record_metadata_if_active(
        database, space_id=space, revision_id=revision,
        authorize=lambda _, selected, pin: (selected, pin) == (space, revision),
    )
    if head is not None and (head.space_id, head.revision_id) != (space, revision):
        raise ValueError("Source descriptors differ from selected revision")
    return head


def _command(request, domain, profile, check):
    def authorize(_conn, selected):
        check()
        return selected == request

    return RecordSourceCommand(request, domain, profile, authorize)


def publish_if_active(repo, request, domain, profile, check, fence):
    """Return None only for snapshot storage. Never retry an uncertain record write here."""
    if metadata(repo, request.space_id, request.expected_parent_revision_id) is None:
        return None
    return publish(repo, request, domain, profile, check, fence)


def publish(repo, request, domain, profile, check, fence):
    """Publish against the exact record parent verified by Core."""
    db = _database(repo)
    if db is None:
        raise PersistenceIntegrityError("Record source publication requires the native repository")
    command = _command(request, domain, profile, check)
    intent = command.prepare(db)
    with fence():
        command.dispatch(db, intent)
    saved = command.read(db, intent)
    if saved is None:
        raise ValueError("Source publication could not be verified")
    return saved


def verify(repo, request, domain, profile, check, expected):
    """Core compares original UTF-8 bytes, origin, ordered spans, visibility and withdrawal."""
    database = _database(repo)
    if database is None:
        raise ValueError("Record source verification requires the native repository")
    command = _command(request, domain, profile, check)
    return command.read(database, command.prepare(database)) == expected


def converted_access(repo, space, revision, domain, label, check):
    """Open a legacy admission on a converted World at its original revision."""
    from dungeonmind.infrastructure.postgres.record_source_catalog import open_record_source_catalog_if_active

    if _database(repo) is None:
        return None

    def authorize(_conn, selected, pin):
        check()
        return (selected, pin) == (space, revision)

    return open_record_source_catalog_if_active(
        repo, space_id=space, revision_id=revision, domain_contract=domain,
        audience_labels=(label,), authorize=authorize,
    )
