"""Resolve a linked place, register label evidence, and settle one map change."""

from copy import deepcopy
from datetime import UTC, datetime

import pytest
from dungeonmind.application.vnext import publish_native_text_source_evidence

from application_state import media
from application_state.graph_depictions import GraphDepictionTarget, save_graph_depiction, visual_region_id
from application_state.map_publication import (
    MapRegionWork, map_evidence_links, map_origin_is_current, read_map_publication, retain_map_origin,
)
from application_state.unit_of_work import unit_of_work
from application_state.visual_evidence import claim_visual_reading, settle_visual_reading
from apps.live_control_server.services import automatic_map_publication as maps
from apps.live_control_server.services.automatic_map_grounding import MapPlaceMatch
from apps.live_control_server.services.graph_writer import commit_prepared_graph_write
from tests.integration.test_build_images_postgres import saved_image
from tests.test_demo_j1_native_world_source_admission import _admit, _committed_source, native
from tests.test_native_recap_preparation import META, PublishKnowledgeRevisionCommand
from tests.test_native_recap_source_admission import native_core_dsn as native_core_dsn
from tests.test_record_statement_write import convert_lane


def _seed_legacy_review(monkeypatch, repo, work, head, *, commit):
    def publish_snapshot(repository, request, domain, profile, _check, _fence):
        return publish_native_text_source_evidence(
            repository=repository, request=request, domain_contract=domain, semantic_profile=profile,
        )

    parent = repo.get_revision(work.target.native_world_id, head)
    assert parent is not None
    with monkeypatch.context() as patch:
        patch.setattr(maps.records, "publish", publish_snapshot)
        maps.save_map_publication(work, "ready", head)
        source, _ = maps._admit_label(repo, work, parent.revision)
    space = work.target.native_world_id
    context, access = maps.native.access_context(repo, space)
    domain, profile = maps.native.descriptors(repo, space, context["revision_id"])
    evidence = source.bindings[0].evidence_ref_id
    intent = maps._change(
        work, MapPlaceMatch(work.target.entity_id, work.label), evidence, access.parsed.graph_schema,
    )
    runtime = maps.transport.runtime(
        repo, domain, profile, now=datetime.now(UTC), operation_id=maps._map_operation(work, context),
    )
    prepared = runtime.prepare_change(intent)
    packet = {"parent": context, "prepared": maps.transport.encode_prepared(prepared),
              "evidence_ref_id": evidence}
    maps.save_map_publication(work, "prepared", context["revision_id"], packet)
    if commit:
        commit_prepared_graph_write(repo, prepared, confirmed_by=maps._PRODUCER)


@pytest.mark.parametrize("mode", ["record", "namesake", "converted_reply", "converted_pending"])
def test_map_after_conversion(tmp_path, application_state_dsn, native_core_dsn, monkeypatch, mode):
    namesake = mode == "namesake"
    monkeypatch.setattr(native.config, "world_graph_authority_database_url", lambda: native_core_dsn)
    record, page = _committed_source(tmp_path)
    world = record.world_id
    from tests.historical_saved_page import install_historical_page_writer

    with monkeypatch.context() as seed:
        install_historical_page_writer(seed)
        seed.setattr(native, "_genesis_repository", lambda repo: repo)
        admission = _admit(tmp_path, page.document_id)
    repo = maps.native.repository()
    snapshot = repo.get_revision(world, admission.published_revision_id)
    payload = snapshot.graph_payload
    meta = {k:v for k,v in META.items() if k != "standing"} | {"lifecycle": "active"}
    for entity in (["place", "other"] if namesake else ["place"]):
        payload["entities"].append({"entity_id":entity})
        scope = [] if entity == "place" else [{"axis":"dungeonbuddy.scope:campaign","value":"other-campaign"}]
        for pred, value in (
            ("name", {"kind":"literal", "value":"Harrow Gate"}),
            ("classification", {"kind":"term_ref", "term":"dnd5e:location"}),
        ):
            payload["assertions"].append({
                "assertion_id":entity+":"+pred, "subject_entity_id":entity,
                "predicate":"dnd5e:"+pred, "value":value, "metadata":meta | {"scope":scope},
            })
    repo.publish_revision(PublishKnowledgeRevisionCommand(
        space_id=world,parent_revision_id=admission.published_revision_id,
        expected_parent_revision_id=admission.published_revision_id, operation_ids=["fixture"],
        graph_schema=snapshot.revision.graph_schema,graph_payload=payload,created_at=datetime.now(UTC),
        domain_contract_ref=snapshot.revision.domain_contract_ref,semantic_profile_ref=snapshot.revision.semantic_profile_ref,
    ))
    head = repo.get_head(world).head_revision_id
    def forbidden(*args, **kwargs):
        pytest.fail("map label reopened an entire graph")
    legacy = mode.startswith("converted_")
    if not legacy:
        convert_lane(repo.record_database, world, head)

        def probe(*args, **kwargs):
            pytest.fail("map label repeated the source storage probe")

        monkeypatch.setattr(maps.records, "metadata", probe)
        monkeypatch.setattr(type(repo), "get_revision", forbidden)
        monkeypatch.setattr(maps.native, "access_context", forbidden)
    target = GraphDepictionTarget(world, world, maps.native.binding(world)["binding_version"], "place")
    label = "Harrow Gate"
    owner = f"hosted_world:{world}"
    asset = saved_image(owner)["asset_id"]
    digest = media.get_asset(asset, owner)["content_sha256"]
    with unit_of_work() as conn:
        retain_map_origin(conn, asset)
    save_graph_depiction(target, media_owner=owner, asset_id=asset, authorize=lambda _: None)
    job = claim_visual_reading()
    assert job.asset_id == asset
    region = {"kind": "visible_text", "text": label, "left": 0, "top": 0, "right": 2, "bottom": 2}
    assert settle_visual_reading(job, {"width": 4, "height": 4, "regions": [region]})
    work = MapRegionWork(target, asset, digest, visual_region_id(asset, digest, 4, 4, region), label)

    if namesake:
        maps.publish_map_label(work)
        assert read_map_publication(work)[0] == "held"
        assert repo.get_head(world).head_revision_id == head
        return
    save = maps.save_map_publication

    def lose_settlement(work, state, parent, packet=None):
        if state == "published":
            raise ConnectionError("fixture lost App settlement")
        save(work, state, parent, packet)

    if legacy:
        with pytest.raises(ValueError, match="requires record storage"):
            maps.publish_map_label(work)
        assert repo.get_head(world).head_revision_id == head
        assert read_map_publication(work) is None
        _seed_legacy_review(monkeypatch, repo, work, head, commit=mode == "converted_reply")
    else:
        with monkeypatch.context() as patch:
            patch.setattr(maps, "save_map_publication", lose_settlement)
            with pytest.raises(ConnectionError, match="lost App settlement"):
                maps.publish_map_label(work)
    assert read_map_publication(work)[0] == "prepared"
    published = repo.get_head(world).head_revision_id
    assert published != head
    if legacy:
        convert_lane(repo.record_database, world, published)
        from dungeonmind.infrastructure.postgres import vnext_knowledge
        monkeypatch.setattr(vnext_knowledge, "_insert_revision", forbidden)
        monkeypatch.setattr(type(repo), "publish_prospective_publication", forbidden)
        if mode == "converted_reply":
            _, parent, original = read_map_publication(work)
            damaged = deepcopy(original)
            damaged["prepared"]["value"]["fields"]["dungeonmind_publication_id"] = "unknown"
            save(work, "prepared", parent, damaged)
            with pytest.raises(ValueError, match="another region"):
                maps.publish_map_label(work)
            assert read_map_publication(work) == ("prepared", parent, damaged)
            assert repo.get_head(world).head_revision_id == published
            damaged = {**original, "evidence_ref_id": "unrelated"}
            save(work, "prepared", parent, damaged)
            with pytest.raises(ValueError, match="evidence differs"):
                maps.publish_map_label(work)
            assert read_map_publication(work) == ("prepared", parent, damaged)
            assert repo.get_head(world).head_revision_id == published
            save(work, "prepared", parent, original)
    maps.publish_map_label(work)
    state, _, packet = read_map_publication(work)
    assert state == "published"
    if mode == "converted_pending":
        assert "document_selection" in packet["parent"]
        assert repo.get_head(world).head_revision_id != published
    else:
        assert repo.get_head(world).head_revision_id == published
    assert map_origin_is_current(work)
    from application_state.map_publication import MAP_SOURCE_NAMESPACE
    from apps.live_control_server.integrations.dungeonmind.native_document_support import document_support_restrictions
    from graph_memory.vnext.domain_runtime import GM_LABEL
    origin = maps.NativeTextSourceOriginV1(
        namespace=MAP_SOURCE_NAMESPACE, object_id=work.origin_id, revision_id=work.content_sha256,
    )
    restrictions = document_support_restrictions(world, [(origin, "derived text digest")])
    assert restrictions[0].labels == [GM_LABEL]
    assert map_evidence_links(target) == {packet["evidence_ref_id"]: work.region_id}
    save_graph_depiction(target, media_owner=owner, previous_asset_id=asset, authorize=lambda _: None)
    assert not map_origin_is_current(work)
    assert map_evidence_links(target) == {}
    assert document_support_restrictions(world, [(origin, "derived text digest")]) == (False,)
    assert read_map_publication(work)[0] == "published"
