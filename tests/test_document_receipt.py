"""Document identity, exact saved bytes and causal Undo across a correction."""
from types import SimpleNamespace
from uuid import uuid4

import pytest

from application_state.agent_conversation import document_receipt as receipts
from application_state.content import pages
from application_state.content.types import sha256_utf8
from application_state.errors import ApplicationStateConflictError as Conflict


def changed(value, **updates):
    return value.model_copy(update=updates)


@pytest.fixture
def chain():
    first = receipts.Version(
        world_id="elderwyld", document_id=uuid4(), object_revision=2,
        work_revision_id=uuid4(), revision_n=1, content_sha256=sha256_utf8("Thrin"),
        title="Session 32", campaign_id=None,
        metadata=pages.PageMetadata(document_class="recap", recap_campaign_id="C2", recap_session=32),
        layout_writer_profile=None, require_processing_intent=True, presentation_sha256=None,
    )
    creation = receipts.Change(turn_id=uuid4(), conversation_id=uuid4(), actor_key="owner",
                               before=None, after=first, inverse=False)
    correction = changed(creation, turn_id=uuid4(), before=first, after=changed(
        first, object_revision=3, revision_n=2, work_revision_id=uuid4(),
        content_sha256=sha256_utf8("Thrin and the Dustwalker"),
    ))
    undo = changed(correction, inverse=True, before=correction.after, after=changed(
        first, object_revision=4, revision_n=3, work_revision_id=uuid4(),
    ))
    return creation, correction, undo


def test_creation_after_reloaded_correction_and_inverse(chain):
    creation, correction, undo = [receipts.Change.model_validate_json(x.model_dump_json()) for x in chain]
    receipts.prove_restored(creation, creation.after, [])
    receipts.prove_restored(correction, correction.after, [])
    receipts.prove_restored(creation, undo.after, [correction, undo])
    for later in ([], [correction], [undo], [undo, correction], [correction, undo, undo]):
        with pytest.raises(Conflict):
            receipts.prove_restored(creation, undo.after, later)


def test_nested_reversals_require_reverse_order(chain):
    creation, correction, undo = chain
    nested = changed(correction, turn_id=uuid4(), before=correction.after,
                     after=changed(undo.after, content_sha256=sha256_utf8("Dustwalker")))
    inverse = changed(nested, inverse=True, before=nested.after,
                      after=changed(correction.after, revision_n=4, object_revision=5, work_revision_id=uuid4()))
    last = changed(undo, before=inverse.after, after=changed(undo.after, revision_n=5, object_revision=6))
    receipts.prove_restored(creation, last.after, [correction, nested, inverse, last])
    with pytest.raises(Conflict):
        receipts.prove_restored(creation, last.after, [
            correction, nested, changed(inverse, turn_id=correction.turn_id), changed(last, turn_id=nested.turn_id),
        ])


@pytest.mark.parametrize("delta", [
    dict(actor_key="other"), dict(conversation_id=uuid4()), dict(turn_id=uuid4()), dict(inverse=False),
])
def test_same_text_without_original_inverse_is_unsafe(chain, delta):
    creation, correction, undo = chain
    with pytest.raises(Conflict):
        receipts.prove_restored(creation, undo.after, [correction, changed(undo, **delta)])


@pytest.mark.parametrize("delta", [
    dict(title="Session 31"), dict(metadata=pages.PageMetadata()), dict(campaign_id="C1"),
    dict(world_id="other"), dict(document_id=uuid4()), dict(content_sha256="0"*64),
    dict(object_revision=5), dict(revision_n=4), dict(presentation_sha256="a"*64),
])
def test_changed_page_cannot_be_archived(chain, delta):
    creation, correction, undo = chain
    current = changed(undo.after, **delta)
    with pytest.raises(Conflict):
        receipts.prove_restored(creation, current, [correction, changed(undo, after=current)])


def test_locked_page_and_independent_history(chain, monkeypatch):
    creation, correction, undo = chain
    revisions = {}
    for item, text in zip(chain, ["Thrin", "Thrin and the Dustwalker", "Thrin"], strict=True):
        v = item.after
        revisions[v.work_revision_id] = SimpleNamespace(
            work_revision_id=v.work_revision_id, world_id=v.world_id, work_object_id=v.document_id,
            markdown=text, revision_n=v.revision_n, content_sha256=v.content_sha256,
        )
    def locked(conn, document_id, *, world_id):
        assert document_id == v.document_id and world_id == v.world_id
        page = SimpleNamespace(**v.model_dump(), work_object_id=document_id, current_revision_id=v.work_revision_id)
        return SimpleNamespace(page=page, revision=revisions[page.current_revision_id], metadata=v.metadata,
                               presentation=None, layout_writer_profile=None, require_processing_intent=True)

    monkeypatch.setattr(pages, "lock_saved_page", locked)
    monkeypatch.setattr(receipts.repository, "get_work_revision", lambda conn, key: revisions.get(key))
    monkeypatch.setattr(pages.presentation, "read", lambda *_: None)
    monkeypatch.setattr(receipts.repository, "working_copy_differs", lambda *_: False)
    assert receipts.verify_undo(None, creation, [correction, undo]) is None
    missing = revisions.pop(correction.after.work_revision_id)
    with pytest.raises(Conflict, match="saved history"):
        receipts.verify_undo(None, creation, [correction, undo])
    revisions[correction.after.work_revision_id] = missing
    v = correction.after
    prior, layout = receipts.verify_undo(None, correction, [])
    assert prior.markdown == "Thrin" and layout is None
    prior.markdown += "!"
    with pytest.raises(Conflict, match="saved history"):
        receipts.verify_undo(None, correction, [])
    monkeypatch.setattr(receipts.repository, "working_copy_differs", lambda *_: True)
    with pytest.raises(Conflict, match="unsaved"):
        receipts.verify_undo(None, correction, [])


def test_same_markdown_requires_original_layout(chain, monkeypatch):
    from application_state.content.page_presentation import BlockBinding, PagePresentation

    version = chain[0].after
    revision = SimpleNamespace(**version.model_dump(), work_object_id=version.document_id, markdown="Thrin")
    block = BlockBinding(id="first", byte_start=0, byte_end=5, sha256=version.content_sha256)
    layout = PagePresentation(markdown_sha256=version.content_sha256, items=[block]).checked("Thrin")
    version = changed(version, presentation_sha256=layout.fingerprint())
    monkeypatch.setattr(receipts.repository, "get_work_revision", lambda *_: revision)
    monkeypatch.setattr(pages.presentation, "read", lambda *_: layout)
    assert version.history(None) == (revision, layout)
    layout = changed(layout, items=[changed(block, id="other")])
    with pytest.raises(Conflict, match="saved history"):
        version.history(None)
