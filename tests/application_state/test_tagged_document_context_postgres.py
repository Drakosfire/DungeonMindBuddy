"""C2 reads from the real immutable revision pointer used by Build save."""

from application_state.content import pages
from application_state.ingest.document_work import complete_document_work, pending_document_work
from application_state.world_catalog.service import create_world
from apps.live_control_server.services.tagged_document_context import read_tagged_document_context


def test_graph_tags_follow_only_the_current_saved_page_in_the_selected_world(application_state_dsn):
    world = create_world(name="C2 corpus", owner_subject="subject:document-owner").record.world_id
    other = create_world(name="C2 other World", owner_subject="subject:other-owner").record.world_id
    page = pages.create_page(world_id=world, title="Lantern notes")
    other_page = pages.create_page(world_id=other, title="Other owner's lantern")
    document = str(page.page.work_object_id)
    target = "ent:lantern"
    tag = "Relevant: [Lantern](#dmb-ref:graph-node:ent:lantern)\n"
    text = 'A note.\n\n' + f'`{tag.strip()}`\n\n' + '```md\n' + tag + '```\n'
    text += '\n[Other](#dmb-ref:graph-node:ent:lantern-room)\n'
    text += '\n[**Formatted**](#dmb-ref:graph-node:ent:lantern)\n'
    text += '\n[Title](#dmb-ref:graph-node:ent:lantern "not a typed reference")\n'
    text += '\n[A shortcut]\n\n[A shortcut]: #dmb-ref:graph-node:ent:lantern\n'
    text = f"---\n{tag}---\n\n{text}"

    def save(state, body):
        obj = state.page
        snapshot = pages.snapshot_page(str(obj.work_object_id), world_id=obj.world_id)
        return pages.commit_page(
            str(obj.work_object_id), body, world_id=obj.world_id,
            expected_revision=obj.object_revision,
            expected_working_copy_revision=snapshot.working_copy_revision,
        )

    page, _ = save(page, text)
    save(other_page, tag)
    assert read_tagged_document_context(world, target) == []
    assert read_tagged_document_context(other, target)[0]["title"] == "Other owner's lantern"

    tagged = text + "\n" + tag + "\n[Also Lantern](dmb-node:ent:lantern)\n"
    page, revision = save(page, tagged)
    page, replay = save(page, tagged)
    assert replay == revision
    entry = {"document_id": document, "title": "Lantern notes"}
    assert read_tagged_document_context(world, target) == [entry]
    old = next(work for work in pending_document_work() if work.source_id == page.page.work_object_id)
    snapshot = pages.snapshot_page(document, world_id=world)
    pages.save_draft(
        document, text, world_id=world, expected_revision=page.page.object_revision,
        expected_working_copy_revision=snapshot.working_copy_revision,
    )
    assert read_tagged_document_context(world, target) == [entry]
    snapshot = pages.snapshot_page(document, world_id=world)
    page, _ = pages.commit_page(
        document, text, world_id=world, expected_revision=snapshot.page.object_revision,
        expected_working_copy_revision=snapshot.working_copy_revision,
    )
    assert not complete_document_work(old, lambda *_: None)
    assert read_tagged_document_context(world, target) == []

    page, _ = save(page, tag)
    pages.update_page(document, world_id=world, expected_revision=page.page.object_revision, status="discarded")
    assert read_tagged_document_context(world, target) == []
