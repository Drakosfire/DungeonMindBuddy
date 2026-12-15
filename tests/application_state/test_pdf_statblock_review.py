from uuid import uuid4

import pytest
from application_state.pdf_statblock_review import LockedPdfInventory

from application_state.errors import ApplicationStateConflictError
from application_state.pdf_statblock_review import read_review, save_review


def test_review_keeps_regions_through_edits_and_rejects_stale_writes(application_state_dsn):
    key = {"world_id": "elderwyld", "review_id": uuid4()}
    regions = [{"source_revision_id": "srev:fixture", "page": 1}]
    initial = {"identity": {"name": "Meat Mind"}}
    edited = {"identity": {"name": "Meat Mind revised"}}

    first = save_review(**key, expected_revision=0, definition=initial, regions=regions)
    assert read_review(**key) == first
    assert read_review(**(key | {"world_id": "other-world"})) is None

    with pytest.raises(ApplicationStateConflictError):
        save_review(**key, expected_revision=1, definition=edited, regions=[regions[0] | {"page": 2}])

    second = save_review(**key, expected_revision=1, definition=edited, regions=regions)
    assert second == {"revision": 2, "definition": edited, "regions": regions}
    with pytest.raises(ApplicationStateConflictError):
        save_review(**key, expected_revision=1, definition=initial, regions=regions)
    assert read_review(**key) == second


def test_inventory_is_exact_and_excludes_overlapping_review_saves(application_state_dsn):
    import psycopg
    from application_state.pdf_statblock_review import locked_review_inventory

    def create(world, *ids):
        review_id = uuid4()
        save_review(world_id=world, review_id=review_id, expected_revision=0, definition={},
                    regions=[dict(source_revision_id=key, content_sha256="a"*64) for key in ids])
        return str(review_id)

    selected = create("world", "one", "one", "two")
    sibling = create("world", "two")
    with psycopg.connect(application_state_dsn) as conn:
        assert locked_review_inventory(LockedPdfInventory(conn, "world", "one")) == [(selected, 1)]
        assert locked_review_inventory(LockedPdfInventory(conn, "world")) == sorted([(selected, 1), (sibling, 1)])
        with pytest.raises(ApplicationStateConflictError, match="busy"):
            create("world", "one")
        create("other", "one")
    create("world", "one")


def test_save_prevents_inventory_until_commit(application_state_dsn):
    import psycopg
    from application_state.pdf_statblock_review import require_writable_reviews, locked_review_inventory

    with psycopg.connect(application_state_dsn) as writer, psycopg.connect(application_state_dsn) as reader:
        require_writable_reviews(writer, "world", [{"source_revision_id": "one"}])
        with pytest.raises(ApplicationStateConflictError, match="busy"):
            locked_review_inventory(LockedPdfInventory(reader, "world"))
        writer.commit()
        assert locked_review_inventory(LockedPdfInventory(reader, "world")) == []


@pytest.mark.parametrize("kind", ["world", "pdf_revision"])
def test_late_save_cannot_recreate_references_after_cleanup(application_state_dsn, kind):
    import psycopg
    from tests.application_state.test_purge_journal import _insert

    def create(key):
        save_review(world_id="w", review_id=uuid4(), expected_revision=0, definition={},
                    regions=[dict(source_revision_id=key, content_sha256="a"*64)])

    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        _insert(conn, target_kind=kind, target_id="one" if kind == "pdf_revision" else "s")
        with pytest.raises(ApplicationStateConflictError):
            create("two")
        conn.execute("UPDATE workspace.purge_operation SET acknowledgement_sha256=repeat('a',64)")
        conn.execute("""UPDATE workspace.purge_operation SET receipt=jsonb_build_object(
                     'request_sha256',request_sha256,'preview_sha256',preview_sha256,'purge_id',purge_id)""")
        conn.execute("UPDATE workspace.purge_operation SET cleaned_at=now()")
    with pytest.raises(ApplicationStateConflictError):
        create("one")
    if kind == "pdf_revision":
        create("two")
    else:
        with pytest.raises(ApplicationStateConflictError):
            create("two")


def test_review_inventory_refuses_unresolved_or_stale_snapshots(application_state_dsn):
    import psycopg
    from application_state.errors import ApplicationStateIntegrityError
    from application_state.pdf_statblock_review import locked_review_inventory

    save_review(world_id="w", review_id=uuid4(), expected_revision=0, definition={}, regions=[])
    with psycopg.connect(application_state_dsn) as conn:
        with pytest.raises(ApplicationStateIntegrityError, match="Unresolved"):
            locked_review_inventory(LockedPdfInventory(conn, "w"))
        conn.commit()
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        with pytest.raises(ApplicationStateIntegrityError, match="read committed"):
            locked_review_inventory(LockedPdfInventory(conn, "w"))


@pytest.mark.parametrize("invalid", ["one ", " one", "on\x1ce"])
def test_review_reference_requires_exact_ids(application_state_dsn, invalid):
    import psycopg
    from psycopg.types.json import Jsonb
    from application_state.errors import ApplicationStateIntegrityError
    from application_state.pdf_statblock_review import locked_review_inventory

    regions = [{"source_revision_id": invalid}]
    with pytest.raises(ApplicationStateIntegrityError):
        save_review(world_id="w", review_id=uuid4(), expected_revision=0, definition={}, regions=regions)
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("""INSERT INTO public.pdf_statblock_review (world_id,review_id,revision,payload)
                        VALUES ('w',%s,1,%s)""", (uuid4(), Jsonb({"regions": regions})))
        with pytest.raises(ApplicationStateIntegrityError):
            locked_review_inventory(LockedPdfInventory(conn, "w", "one"))


def test_picker_collapses_only_identical_revision_digest_pairs(application_state_dsn):
    from application_state.pdf_statblock_review import list_reviews

    key = {"world_id": "catalog", "review_id": uuid4()}
    first = dict(source_revision_id="one", content_sha256="a"*64, page=1)
    regions = [first, dict(first, page=2), dict(first, content_sha256="b"*64),
               dict(first, source_revision_id="two")]
    saved = save_review(**key, expected_revision=0, definition={"identity": {"name": "Draft"}},
                        regions=regions)
    assert list_reviews(world_id="other") == []
    [(review_id, name, refs)] = list_reviews(world_id="catalog")
    assert (review_id, name) == (key["review_id"], "Draft")
    assert sorted(refs) == [["one", "a"*64], ["one", "b"*64], ["two", "a"*64]]
    assert read_review(**key) == saved


@pytest.mark.parametrize("regions", [
    {"source_revision_id": "one"},
    [{"source_revision_id": "one"}, None],
    [{"source_revision_id": "one"}, {}],
    [{"source_revision_id": "one"}, {"source_revision_id": 123}],
    [{"source_revision_id": "one"}, {"source_revision_id": None}],
])
def test_inventory_rejects_malformed_regions_even_with_a_match(application_state_dsn, regions):
    import psycopg
    from psycopg.types.json import Jsonb
    from application_state.errors import ApplicationStateIntegrityError
    from application_state.pdf_statblock_review import locked_review_inventory

    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("""INSERT INTO public.pdf_statblock_review (world_id,review_id,revision,payload)
                        VALUES ('w',%s,1,%s)""", (uuid4(), Jsonb({"regions": regions})))
        for target in ("one", "other", None):
            with pytest.raises(ApplicationStateIntegrityError, match="Unresolved"):
                locked_review_inventory(LockedPdfInventory(conn, "w", target))
