import json
from hashlib import sha256
from uuid import UUID

import pytest

from application_state.build_proposal.image_placement import BuildGeneratedImagePlacement
from application_state.build_proposal.prose_catalog import freeze_build_prose_catalog
from application_state.build_proposal.types import BuildProposalBasis
from application_state.errors import ApplicationStateConflictError


@pytest.fixture
def postimage():
    paragraphs = [
        {"type": "paragraph", "content": [{"type": "text", "text": "The roof is copper."}]},
        {"type": "paragraph", "content": [{"type": "text", "text": "Keep this paragraph."}]},
    ]
    editor = json.dumps({"type": "doc", "content": paragraphs})
    draft = "The roof is copper.\n\nKeep this paragraph.\n"
    digest = sha256(draft.encode()).hexdigest()
    basis = BuildProposalBasis(
        world_id="test", document_id="test-page", registry_revision=1,
        content_sha256=digest, visibility="internal", caret=1, draft_sha256=digest,
        editor_sha256=sha256(editor.encode()).hexdigest(), draft_generation=0,
        selection_generation=0,
    )
    boundary = freeze_build_prose_catalog(basis, editor, draft).target("passage1", "insert_after")
    asset = UUID("34ddb176-487b-4efc-b01b-a8950a49446b")
    placement = BuildGeneratedImagePlacement(basis=basis, boundary=boundary, asset_id=asset, alt="Roof [at] dusk")
    inserted = {"type": "paragraph", "content": [{"type": "mediaImage", "attrs": {
        "assetId": str(asset), "alt": placement.alt, "width": None, "collapsed": None,
    }}]}
    after = {"type": "doc", "content": [paragraphs[0], inserted, paragraphs[1]]}
    markdown = f"The roof is copper.\n\n![Roof \\[at\\] dusk](dmb-media:{asset})\n\nKeep this paragraph.\n"
    return placement, editor, draft, after, markdown


def test_exact_managed_image_between_unchanged_paragraphs(postimage):
    placement, editor, draft, after, markdown = postimage
    placement.require_postimage(editor, draft, json.dumps(after), markdown)


@pytest.mark.parametrize("mutation", ["asset", "location", "neighbor_editor", "neighbor_markdown", "stale_capture"])
def test_postimage_refuses_substitution_or_other_edits(postimage, mutation):
    placement, editor, draft, after, markdown = postimage
    match mutation:
        case "asset":
            markdown = markdown.replace(str(placement.asset_id), "fed98776-188f-40a2-a495-55a781404b1a")
        case "location":
            after["content"].append(after["content"].pop(1))
        case "neighbor_editor":
            after["content"][2]["content"][0]["text"] = "Changed."
        case "neighbor_markdown":
            markdown = markdown.replace("Keep this paragraph.", "Changed.")
        case "stale_capture":
            editor += " "
    with pytest.raises(ApplicationStateConflictError):
        placement.require_postimage(editor, draft, json.dumps(after), markdown)
