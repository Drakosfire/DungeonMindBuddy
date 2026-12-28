"""Compare one owner's current Page coordinates to an authorized Core catalog."""
from collections import defaultdict

from application_state.ingest.document_coverage import saved_coordinates
from ..integrations.dungeonmind.native_source_coverage import inventory
from ..integrations.dungeonmind.native_world_source_admission import ORIGIN_NAMESPACE, SOURCE_CLASSIFICATION
from ..integrations.dungeonmind.native_recap_source_admission import CLASSIFICATION
from .build_recap_source import _sha
from .native_source_inspection import _pinned, _response


def _verified_links(world, native_world, links):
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
        if link["artifact"] == f"artifact:recap:build:{doc}:r{rev}:{_sha(binding)}":
            yield link


def reconcile(pages, links, catalog):
    by_origin = defaultdict(list)
    for link in links:
        by_origin[link["artifact"], link["revision"]].append(link)
    documents = {page["document_id"]: page for page in pages}
    current, older = defaultdict(list), defaultdict(list)
    unlinked = []
    for index, item in enumerate(catalog["sources"]):
        origin = item["origin"] or {}
        key = origin.get("object_id"), origin.get("revision_id")
        matched = False
        if origin.get("namespace") == ORIGIN_NAMESPACE and key[0] in documents:
            page = documents[key[0]]
            target = current if key[1] == f'registry-revision:{page["revision"]}' else older
            target[key[0]].append(index)
            matched = True
        elif origin.get("namespace") == "dungeonbuddy.app-recap-source.v1":
            for link in by_origin[key]:
                doc = link["document_id"]
                if doc not in documents or link["sha256"] != item["sha256"]:
                    continue
                page = documents[doc]
                exact = (link["page_revision"] == page["revision"]
                         and link["campaign"] == page["campaign"]
                         and link["session"] == f'session-{page["session"]}')
                (current if exact else older)[doc].append(index)
                matched = True
        if not matched:
            unlinked.append(index)

    def row(doc, page):
        refs = sorted(set(current[doc]))
        prior = sorted(set(older[doc]) - set(refs))
        issues = []
        if not catalog["catalog_complete"]:
            issues.append("partial_catalog")
        if not page["sha256"]:
            issues.append("no_saved_digest")
        if not refs:
            issues.append("older_only" if prior else "no_verified_link")
        elif len(refs) > 1:
            issues.append("duplicate_current")
        expected = CLASSIFICATION if page["document_class"] == "recap" else SOURCE_CLASSIFICATION
        for index in refs:
            item = catalog["sources"][index]
            if item["sha256"] != page["sha256"]:
                issues.append("digest_mismatch")
            if item["classification"] != expected or item["authority"] != "primary":
                issues.append("classification_mismatch")
            if item["unresolved_refs"]:
                issues.append("unresolved_refs")
            if not item["passage_refs"]:
                issues.append("whole_only" if item["whole_refs"] and not item["oversized_refs"]
                              and not item["unresolved_refs"] else "no_passages")
            if item["uncovered_bytes"] or item["declared_complete"] is False:
                issues.append("partial_coverage")
        return dict(page, current=refs, historical=prior, issues=sorted(set(issues)))

    return dict(documents=[row(key, page) for key, page in documents.items()], unlinked=unlinked)


def coverage(scope, principal):
    context, pin = _pinned(scope, principal)
    pages, links = saved_coordinates(pin.managed_world_id, pin.native_world_id)
    verified = _verified_links(pin.managed_world_id, pin.native_world_id, links)
    catalog = inventory(context.access)
    return _response(context, pin, schema="dmb_document_coverage_v1",
                     catalog=catalog, **reconcile(pages, verified, catalog))
