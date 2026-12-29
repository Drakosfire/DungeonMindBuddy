"""Exact Build recap producer links for access and coverage checks."""

from hashlib import sha256
import json

from application_state.ingest.document_coverage import active_build_recap_links


def binding_digest(payload):
    return sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def verified_links(world, native_world, links):
    # Recreate the immutable producer identity from the saved source revision.
    # A Build launch, completion, or subsequent semantic publication is unnecessary.
    for link in links:
        doc, rev = link["document_id"], link["page_revision"]
        if type(rev) is not int or rev < 1:
            continue
        binding = dict(schema="dmb_build_recap_source_v1", mode="recap",
                       document_id=doc, document_revision=rev, content_sha256=link["sha256"],
                       managed_world_id=world, native_world_id=native_world,
                       campaign_id=link["campaign"], session_id=link["session"])
        if link["artifact"] == f"artifact:recap:build:{doc}:r{rev}:{binding_digest(binding)}":
            yield link


def is_build_recap(origin):
    return (origin is not None and origin.namespace == "dungeonbuddy.app-recap-source.v1"
            and origin.object_id.startswith("artifact:recap:build:"))


def accessible_links(native_world, sources):
    artifacts = {origin.object_id for origin, _ in sources if is_build_recap(origin)}
    return {
        (link["artifact"], link["revision"], link["sha256"]): link
        for row in active_build_recap_links(native_world, artifacts)
        for link in verified_links(row["world_id"], native_world, [row])
    }


def unavailable_pairs(native_world, items, *, historical=False):
    """Check immutable ownership for citations, exact current save for fresh reads."""
    linked = [(item.origin, item.source_revision.content_sha256, item)
              for item in items if is_build_recap(getattr(item, "origin", None))]
    if not linked:
        return set()
    allowed = accessible_links(native_world, [(origin, digest) for origin, digest, _ in linked])
    rejected = set()
    for origin, digest, item in linked:
        link = allowed.get((origin.object_id, origin.revision_id, digest))
        if link is None or (not historical and (
            link["object_revision"] != link["page_revision"] or link["current_sha256"] != digest
            or (link["recap_session"] is not None and (
                link["campaign"] != link["recap_campaign_id"]
                or link["session"] != f'session-{link["recap_session"]}'
            ))
        )):
            rejected.add((item.source_artifact.source_artifact_id, item.source_revision.source_revision_id))
    return rejected
