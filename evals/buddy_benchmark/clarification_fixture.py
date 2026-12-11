"""Bind mounted clarification evidence to the disposable Build starter page."""

from hashlib import sha256
import json
import re

from .build_page_edit import FIXTURE as PAGE_FIXTURE


WORLD = "test-right-action-page-edit"
TITLE = "Opening page"


def starting_markdown():
    return json.loads(PAGE_FIXTURE.read_bytes())["starting_markdown"]


def require_starting_manifest(world, work):
    if (world != WORLD or work.get("expected_revision") != 2
            or work.get("expected_content_sha256") != sha256(starting_markdown().encode()).hexdigest()):
        raise ValueError("Clarification requires the registered disposable Build starter page")


def starting_binding(start, conversation_id):
    """Normalize fixture identities that intentionally vary across disposable seeds."""
    page = start["page"]
    record = page["record"]
    markdown = page["committed_markdown"]
    require_starting_manifest(record["world_id"], {
        "expected_revision": record["revision"],
        "expected_content_sha256": page["committed_content_sha256"],
    })
    if (markdown != starting_markdown() or record.get("title") != TITLE
            or record.get("kind") != "worldbuilding_source" or record.get("visibility_state") != "internal"
            or not record.get("document_id") or start["active_pages"] != [record["document_id"]]
            or not conversation_id or start["conversation_id"] != conversation_id
            or start["prior_turns"] != []
            or not re.fullmatch(r"[a-f0-9]{64}", start["core_inventory_sha256"])):
        raise ValueError("Clarification starting state differs from the registered fixture")
    return {
        "starting_page": {key: value for key, value in record.items()
                          if key not in {"document_id", "created_at", "updated_at"}},
        "starting_content_sha256": page["committed_content_sha256"],
        "core_inventory_sha256": start["core_inventory_sha256"],
        "provider_roles": start["provider_roles"],
    }
