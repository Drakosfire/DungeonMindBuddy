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
