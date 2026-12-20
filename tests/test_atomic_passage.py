"""A passage write shares the page lock, retained presentation and ingestion transaction."""
from hashlib import sha256
from uuid import UUID

import pytest

from application_state.agent_conversation.revision_destination import paragraph_identity
from application_state.content import pages
from application_state.errors import ApplicationStateConflictError, ApplicationStateValidationError
from application_state.unit_of_work import checked_unit_of_work
from apps.live_control_server.services.tiptap_markdown_write import commit_verified_paragraph
from tests.test_authored_page_database_cutover import page, presentation_for, save, save_composed

pytestmark = pytest.mark.usefixtures("application_state_dsn")
ORIGINAL = "The crew arrived at dawn."
REPLACEMENT = "Three exiled weavers arrived in Éphanna at dusk."
TEXT = "# Éphanna 🌿\n\n" + ORIGINAL + "\n\nAfterward.\n\n[Keep this](https://example.org)\n"


def target_for(page, phrase=ORIGINAL):
    key = UUID(page.document_id)
    with pages.page_read_snapshot() as conn:
        before = pages.saved_prose_snapshot(conn, key, world_id=page.world_id)
        start = before.markdown.encode().index(phrase.encode())
        return paragraph_identity(key, before, start, start+len(phrase.encode()), sha256(phrase.encode()).hexdigest())


def replace(page, ref, text=REPLACEMENT, allow=True):
    with checked_unit_of_work() as conn:
        return commit_verified_paragraph(conn, world_id=page.world_id, target=ref, replacement=text,
            authorize_write=lambda tx, saved, size: allow and tx is conn and saved.page.work_object_id == ref.document_id)


@pytest.mark.parametrize("layout", [False, True])
def test_paragraph_save_retains_adjacent_blocks_and_schedules_once(tmp_path, page, layout):
    if layout:
        save_composed(tmp_path, page, TEXT, presentation_for(TEXT))
    else:
        save(tmp_path, page, TEXT)
    ref = target_for(page)
    before = pages.committed_page(page.document_id, world_id=page.world_id)
    state, revision = replace(page, ref)
    after = pages.committed_page(page.document_id, world_id=page.world_id)
    assert revision.markdown == TEXT.replace(ORIGINAL, REPLACEMENT)
    assert state.page.object_revision == ref.object_revision + 1
    assert after.page.title == before.page.title and after.metadata == before.metadata
    if layout:
        assert after.presentation.model_dump() == presentation_for(revision.markdown)
    with pytest.raises(ApplicationStateConflictError):
        replace(page, ref)
    with pages.page_read_snapshot() as conn:
        assert conn.execute("SELECT count(*) FROM ingest.document_revision_work WHERE source_id=%s AND revision_id=%s",
                            (ref.document_id, revision.work_revision_id)).fetchone() == (1,)


def test_paragraph_rejects_unverified_or_structural_edits_and_drafts(tmp_path, page):
    save(tmp_path, page, TEXT)
    ref = target_for(page)
    for text in ("", ORIGINAL, "A.\n\nB.", "# heading", "> quote", "<script>bad</script>", "[link](page)", "::: note", "| crew | dusk |"):
        with pytest.raises(ApplicationStateValidationError):
            replace(page, ref, text)
    for bad in (target_for(page, "crew"), target_for(page, "# Éphanna 🌿"),
                ref.model_copy(update={"paragraph_sha256":"a"*64})):
        with pytest.raises(ApplicationStateConflictError):
            replace(page, bad)
    with pytest.raises(ApplicationStateConflictError):
        replace(page, ref, allow=False)
    pages.save_draft(page.document_id, TEXT + "Unsaved", world_id=page.world_id, expected_revision=ref.object_revision,
                     expected_working_copy_revision=ref.working_copy_revision)
    with pytest.raises(ApplicationStateConflictError):
        replace(page, ref)
    assert pages.snapshot_page(page.document_id, world_id=page.world_id).markdown == TEXT + "Unsaved"


def test_passage_retains_nested_media(tmp_path, page):
    from tests.test_authored_page_database_cutover import staged_image_text, image_text_presentation
    text = staged_image_text(ORIGINAL)
    plain, _ = save(tmp_path, page, text)
    save_composed(tmp_path, plain.committed_record, text, image_text_presentation(text, nested=True))
    _, revision = replace(page, target_for(page))
    assert revision.markdown == text.replace(ORIGINAL, REPLACEMENT)
    after = pages.committed_page(page.document_id, world_id=page.world_id)
    assert after.presentation.model_dump() == image_text_presentation(revision.markdown, nested=True)


def test_racing_writers_only_one_revision(tmp_path, page):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    save(tmp_path, page, TEXT)
    ref = target_for(page)
    barrier = Barrier(2)
    def race(text):
        barrier.wait(timeout=10)
        try:
            return replace(page, ref, text)[1].markdown
        except ApplicationStateConflictError:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(race, [REPLACEMENT, "The crew arrived next week."]))
    assert results.count(None) == 1
    saved = pages.committed_page(page.document_id, world_id=page.world_id)
    assert saved.revision.markdown in results
    assert saved.page.object_revision == ref.object_revision + 1


def test_split_sentence_is_verified_again_under_page_lock(tmp_path, page):
    phrase = "She repaired a bronze bell\n\nand woke the valley."
    body = TEXT.replace(ORIGINAL, phrase)
    save(tmp_path, page, body)
    target = target_for(page, phrase)
    boundary = body.encode().index(b"and woke")
    with pytest.raises(ApplicationStateConflictError):
        replace(page, target)
    with pytest.raises(ApplicationStateConflictError):
        replace(page, target.model_copy(update={"continuation_byte": boundary - 1}))
    target = target.model_copy(update={"continuation_byte": boundary})
    with pytest.raises(ApplicationStateConflictError):
        replace(page, target, allow=False)
    _, revision = replace(page, target)
    assert revision.markdown == body.replace(phrase, REPLACEMENT)
    with pytest.raises(ApplicationStateConflictError):
        replace(page, target)
