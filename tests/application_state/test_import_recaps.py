from uuid import uuid4

import pytest

from application_state.content import pages
from application_state.content.import_recaps import RecapPage, import_recaps
from application_state.content.types import sha256_utf8
from application_state.world_catalog.service import create_world


def row(text):
    return RecapPage(
        document_id=uuid4(), title="Session", campaign="first", session=1,
        markdown=text, digest=sha256_utf8(text),
    )


@pytest.mark.usefixtures("application_state_dsn")
def test_import_recaps():
    world = create_world(name=f"Transfer {uuid4().hex[:8]}").record.world_id
    first = row("The café closed.\n")
    source = "srev:" + "a" * 64
    first = first.model_copy(update={"document_id": pages.imported_recap_id(world, source)})
    other = row("Day two.\n")

    def transfer(*rows):
        return import_recaps(world, list(rows), campaigns={"first", "second"})

    with pytest.raises(ValueError, match="campaign"):
        transfer(first.model_copy(update={"campaign": "unverified"}))
    with pytest.raises(ValueError, match="bytes"):
        transfer(first.model_copy(update={"markdown": "new"}))
    assert transfer(first) == 1
    with pytest.raises(ValueError, match="reconciliation"):
        transfer(other, row(first.markdown))
    assert len(pages.list_pages(world_id=world)) == 1
    doc = str(first.document_id)
    saved = pages.get_page(doc, world_id=world)
    assert saved.require_processing_intent and saved.page.campaign_id == world
    pages.update_page(
        doc, world_id=world, expected_revision=saved.page.object_revision,
        recap_campaign_id="second", recap_session=2,
    )
    assert transfer(first) == 0
    assert pages.get_page(doc, world_id=world).metadata.recap_campaign_id == "second"
    assert pages.read_revision(doc, world_id=world, revision_n=1,
                               expected_sha256=first.digest).markdown == first.markdown

    def commit(document_id, text):
        snapshot = pages.snapshot_page(document_id, world_id=world)
        pages.commit_page(
            document_id, text, world_id=world,
            expected_revision=snapshot.page.object_revision,
            expected_working_copy_revision=snapshot.working_copy_revision,
        )

    commit(doc, "Amended")
    commit(doc, first.markdown)
    assert transfer(first) == 0
    pages.create_page(
        document_id=str(other.document_id), world_id=world, title=other.title,
        campaign_id="first", require_processing_intent=True,
        metadata=pages.PageMetadata(
            document_class="recap", recap_campaign_id="first", recap_session=1,
        ),
    )
    commit(str(other.document_id), other.markdown)
    with pytest.raises(ValueError, match="reconciliation"):
        transfer(other)

    link = pages.cited_recap(world, source, first.digest)
    assert link["page"] == doc and link["body"] == first.markdown
    assert link["revision"] == 1 and link["current"] == 3
    assert pages.cited_recap(world, source, sha256_utf8("Amended")) is None
    assert pages.cited_recap("another-world", source, first.digest) is None
    duplicate = pages.create_page(
        world_id=world, title="Duplicate", campaign_id=world,
        metadata=saved.metadata, require_processing_intent=True,
    )
    commit(str(duplicate.page.work_object_id), first.markdown)
    assert pages.cited_recap(world, source, first.digest)["page"] == doc
    assert pages.cited_recap(world, "srev:" + "b" * 64, first.digest) is None
