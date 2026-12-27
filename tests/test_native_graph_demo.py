from __future__ import annotations

import sqlite3
import copy
import tempfile
import unittest
import uuid
from datetime import UTC, datetime
from unittest import mock
from dungeonmind.domain.errors import (
    PersistenceUnavailableError,
    PersistenceIntegrityError,
)
from pathlib import Path
from typing import Any

from apps.live_control_server.native_graph_demo import DemoError, NativeGraphDemoService
from apps.live_control_server.native_graph_demo.storage import NativeGraphDemoStore
from tests.test_native_recap_source_admission import (
    native_core_dsn as native_core_dsn,
    record_core_dsn as record_core_dsn,
    upgrade_core_fixture,
)
from dungeonmind.infrastructure.memory.vnext_sources import (
    InMemoryNativeSourceEvidenceRepository,
)


class NativeGraphDemoServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.state_dir = Path(self.temp.name)
        self.repository = InMemoryNativeSourceEvidenceRepository()
        self.service = NativeGraphDemoService(
            self.repository, self.state_dir, storage_label="test-memory"
        )

    def tearDown(self) -> None:
        self.service.close()
        self.temp.cleanup()

    def _operation_id(self) -> str:
        return str(uuid.uuid4())

    def test_snapshot_session_copies_seed_and_retains_its_binding(self) -> None:
        source = self.service.graph()
        snapshot = (source["world_id"], source["revision_id"], datetime.now(UTC))
        state = self.state_dir / "visitor"
        visitor = NativeGraphDemoService(
            self.repository, state, storage_label="test-memory",
            allocation_id="visitor:one", source_snapshot=snapshot,
        )
        graph = visitor.graph()
        self.assertNotEqual(graph["world_id"], source["world_id"])
        self.assertEqual({n["name"] for n in graph["nodes"]},
                         {n["name"] for n in source["nodes"]})
        mara = next(n["id"] for n in graph["nodes"] if n["name"] == "Mara")
        sources = visitor.node_sources(mara)["sources"]
        self.assertTrue(any("Mara" in item["text"] for item in sources))
        self.assertTrue(all("claim" in item and len(item["qualification"].split(" · ")) >= 4 for item in sources))
        prepared = visitor.prepare(self._create_request(graph, name="Guest creation"))
        created = visitor.confirm(prepared["operation_id"])
        changed = created["graph"]
        connection_id = self._operation_id()
        link = visitor.prepare({
            "operation_id": connection_id, "expected_revision_id": changed["revision_id"],
            "kind": "connect", "source_id": created["created_node_id"],
            "target_id": mara, "predicate": "knows",
        })
        self.assertEqual(link["status"], "prepared")
        linked = visitor.confirm(connection_id)["graph"]
        self.assertTrue(any(edge["source_id"] == created["created_node_id"] and edge["target_id"] == mara
                            for edge in linked["edges"]))
        visitor.close()
        reopened = NativeGraphDemoService(
            self.repository, state, storage_label="test-memory", allocation_id="visitor:one",
            source_snapshot=(source["world_id"], source["revision_id"], datetime.now(UTC)),
        )
        try:
            self.assertIn("Guest creation", {n["name"] for n in reopened.graph()["nodes"]})
            self.assertNotIn("Guest creation", {n["name"] for n in self.service.graph()["nodes"]})
        finally:
            reopened.close()

    def test_migrated_guest_can_edit_and_replay_legacy_and_audience_operations(self) -> None:
        source = self.service.graph()
        snapshot = (source["world_id"], source["revision_id"], datetime.now(UTC))
        visitor = NativeGraphDemoService(
            self.repository, self.state_dir / "visitor-audience", storage_label="test-memory",
            allocation_id="visitor:audience", source_snapshot=snapshot,
        )
        try:
            graph = visitor.graph()
            legacy_request = self._create_request(graph, name="Legacy visitor")
            visitor.prepare(legacy_request)
            legacy = visitor.confirm(legacy_request["operation_id"])
            from dungeonmind.application.vnext.audience_migration import publish_audience_graph_migration
            from graph_memory.vnext.domain_runtime import GM_LABEL, PLAYER_LABEL

            migrated = publish_audience_graph_migration(
                self.repository, space_id=graph["world_id"],
                expected_parent_revision_id=legacy["graph"]["revision_id"],
                domain_contract=visitor._domain, publication_id="guest-audience-migration",
                created_at=datetime.now(UTC), gm_label=GM_LABEL, player_label=PLAYER_LABEL,
            )
            self.assertEqual(visitor.graph()["revision_id"], migrated.published_revision_id)
            self.assertEqual(
                visitor.confirm(legacy_request["operation_id"])["created_node_id"],
                legacy["created_node_id"],
            )

            request = self._create_request(visitor.graph(), name="Audience visitor")
            self.assertEqual(visitor.prepare(request)["status"], "prepared")
            created = visitor.confirm(request["operation_id"])
            node = created["created_node_id"]
            linked = visitor.prepare({
                "operation_id": self._operation_id(),
                "expected_revision_id": created["graph"]["revision_id"],
                "kind": "connect", "source_id": node,
                "target_id": self._id(created["graph"], "Mara"), "predicate": "knows",
            })
            self.assertEqual(linked["status"], "prepared")
            final = visitor.confirm(linked["operation_id"])["graph"]
            self.assertEqual(visitor.confirm(linked["operation_id"])["graph"], final)
            stored = self.repository.get_revision(graph["world_id"], final["revision_id"])
            authored = [a for a in stored.graph_payload["assertions"] if a["subject_entity_id"] == node]
            self.assertEqual(len(authored), 3)
            self.assertTrue(all(a["metadata"]["lifecycle"] == "active" for a in authored))
            self.assertTrue(all("standing" not in a["metadata"] for a in authored))
            self.assertTrue(any("Audience visitor" in x["text"] for x in visitor.node_sources(node)["sources"]))
        finally:
            visitor.close()

        # The deployment keeps the V1 template pin until Core can copy V2.
        # Reopening this existing guest must recover its destination, not allocate again.
        reopened = NativeGraphDemoService(
            self.repository, self.state_dir / "visitor-audience", storage_label="test-memory",
            allocation_id="visitor:audience", source_snapshot=snapshot,
        )
        try:
            self.assertEqual(reopened.graph(), final)
            self.assertEqual(reopened.confirm(linked["operation_id"])["graph"], final)
        finally:
            reopened.close()

    def test_hosted_guest_rejects_legacy_template_and_legacy_copy(self) -> None:
        source = self.service.graph()
        snapshot = (source["world_id"], source["revision_id"], datetime.now(UTC))
        for already_allocated in (False, True):
            with self.subTest(already_allocated=already_allocated):
                allocation = f"visitor:legacy-{already_allocated}"
                state = self.state_dir / allocation
                if already_allocated:
                    legacy = NativeGraphDemoService(
                        self.repository, state, allocation_id=allocation, source_snapshot=snapshot,
                    )
                    try:
                        self.assertTrue(legacy.graph()["nodes"])
                    finally:
                        legacy.close()
                hosted = NativeGraphDemoService(
                    self.repository, state, allocation_id=allocation, source_snapshot=snapshot,
                    require_audience_snapshot=True,
                )
                try:
                    with self.assertRaisesRegex(DemoError, "The shared World is unavailable"):
                        hosted.graph()
                finally:
                    hosted.close()
        self.assertEqual(self.service.graph(), source)

    def test_fresh_guest_copies_audience_template_and_reopens_its_edit(self) -> None:
        from dungeonmind.application.vnext.audience_migration import publish_audience_graph_migration
        from graph_memory.vnext.domain_runtime import GM_LABEL, PLAYER_LABEL

        source = self.service.graph()
        migrated = publish_audience_graph_migration(
            self.repository, space_id=source["world_id"],
            expected_parent_revision_id=source["revision_id"],
            domain_contract=self.service._domain, publication_id="template-audience",
            created_at=datetime.now(UTC), gm_label=GM_LABEL, player_label=PLAYER_LABEL,
        )
        snapshot = (source["world_id"], migrated.published_revision_id, datetime.now(UTC))
        state = self.state_dir / "fresh-visitor-audience"
        visitor = NativeGraphDemoService(
            self.repository, state, storage_label="test-memory",
            allocation_id="visitor:fresh-audience", source_snapshot=snapshot, require_audience_snapshot=True,
        )
        try:
            graph = visitor.graph()
            self.assertNotEqual(graph["world_id"], source["world_id"])
            baseline = self.repository.get_revision(graph["world_id"], graph["revision_id"])
            self.assertEqual(baseline.revision.graph_schema, "dm_vnext_graph_v2")
            self.assertEqual({n["name"] for n in graph["nodes"]}, {n["name"] for n in source["nodes"]})
            mara = self._id(graph, "Mara")
            self.assertTrue(visitor.node_sources(mara)["sources"])
            request = self._create_request(graph, name="Fresh audience visitor")
            self.assertEqual(visitor.prepare(request)["status"], "prepared")
            committed = visitor.confirm(request["operation_id"])
            self.assertEqual(committed["status"], "committed")
            self.assertTrue(visitor.node_sources(committed["created_node_id"])["sources"])
        finally:
            visitor.close()

        reopened = NativeGraphDemoService(
            self.repository, state, storage_label="test-memory",
            allocation_id="visitor:fresh-audience", source_snapshot=snapshot, require_audience_snapshot=True,
        )
        try:
            self.assertEqual(reopened.graph(), committed["graph"])
            self.assertEqual(reopened.confirm(request["operation_id"]), committed)
        finally:
            reopened.close()
        self.assertEqual(self.service.graph()["revision_id"], migrated.published_revision_id)

    def test_snapshot_uses_source_world_manual_profile(self) -> None:
        from graph_memory.vnext.domain_runtime import dungeonbuddy_dnd5e_manual_profile

        self.service._profile = dungeonbuddy_dnd5e_manual_profile()
        source = self.service.graph()
        visitor = NativeGraphDemoService(
            self.repository, self.state_dir / "manual-profile", storage_label="test-memory",
            allocation_id="visitor:manual-profile",
            source_snapshot=(source["world_id"], source["revision_id"], datetime.now(UTC)),
        )
        try:
            copied = visitor.graph()
            self.assertEqual(visitor._profile.profile_revision, "4")
            prepared = visitor.prepare(self._create_request(copied, name="Guest manual"))
            changed = visitor.confirm(prepared["operation_id"])["graph"]
            self.assertTrue(any(node["name"] == "Guest manual" for node in changed["nodes"]))
            self.assertFalse(any(node["name"] == "Guest manual" for node in self.service.graph()["nodes"]))
        finally:
            visitor.close()

    def test_snapshot_copy_recovers_after_lost_response(self) -> None:
        from apps.live_control_server.native_graph_demo import service as graph_service

        source = self.service.graph()
        snapshot = (source["world_id"], source["revision_id"], datetime.now(UTC))
        state = self.state_dir / "visitor-recovery"
        visitor = NativeGraphDemoService(
            self.repository, state, storage_label="test-memory",
            allocation_id="visitor:recovery", source_snapshot=snapshot,
        )
        actual_copy = graph_service.copy_native_world

        def lose_response(**kwargs):
            actual_copy(**kwargs)
            raise PersistenceUnavailableError("response lost")

        try:
            with mock.patch.object(graph_service, "copy_native_world", side_effect=lose_response):
                with self.assertRaises(DemoError):
                    visitor.graph()
            recovered = visitor.graph()
            self.assertNotEqual(recovered["world_id"], source["world_id"])
            self.assertEqual(len(recovered["nodes"]), len(source["nodes"]))
            self.assertEqual(self.service.graph()["revision_id"], source["revision_id"])
        finally:
            visitor.close()

    def test_node_sources_reuses_shared_evidence_and_bounds_response(self) -> None:
        from apps.live_control_server.native_graph_demo import service as graph_service

        graph = self.service.graph()
        mara = self._id(graph, "Mara")
        actual = graph_service.open_admitted_native_text
        with mock.patch.object(graph_service, "open_admitted_native_text", wraps=actual) as reader:
            sources = self.service.node_sources(mara)["sources"]
        evidence_ids = [call.args[1] for call in reader.call_args_list]
        self.assertEqual(len(evidence_ids), len(set(evidence_ids)))
        self.assertGreaterEqual(len(sources), len(evidence_ids))

        def huge(context, ref):
            result = actual(context, ref)
            return result.model_copy(update={"body_text": "a" * 1_048_576,
                                              "span_start_byte": 0,
                                              "span_end_byte": 1_048_576})
        with mock.patch.object(graph_service, "open_admitted_native_text", side_effect=huge):
            with self.assertRaises(DemoError) as rejected:
                self.service.node_sources(mara)
        self.assertEqual(rejected.exception.code, "source_limit_reached")

    def test_snapshot_supports_more_than_the_local_playground_limit(self) -> None:
        from dungeonmind.application.vnext.publication import _publish_validated_command
        from dungeonmind.application.vnext.world_copy import _command

        source = self.service.graph()
        stored = self.repository.get_revision(source["world_id"], source["revision_id"])
        payload = copy.deepcopy(stored.graph_payload)
        template = next(item for item in payload["assertions"] if item["predicate"] == "dnd5e:name")
        for index in range(67):
            entity_id = f"entity:guest-fixture-{index}"
            payload["entities"].append({"entity_id": entity_id})
            assertion = copy.deepcopy(template)
            assertion["assertion_id"] = f"assertion:guest-fixture-{index}"
            assertion["subject_entity_id"] = entity_id
            assertion["value"]["value"] = f"Person {index}"
            payload["assertions"].append(assertion)
        now = datetime.now(UTC)
        published = _publish_validated_command(
            _command(source["world_id"], stored, payload, "fixture:large", now),
            publication_id="fixture:large", repository=self.repository,
        )
        visitor = NativeGraphDemoService(
            self.repository, self.state_dir / "large", storage_label="test-memory",
            allocation_id="visitor:large", source_snapshot=(source["world_id"], published.published_revision_id, now),
        )
        try:
            graph = visitor.graph()
            self.assertEqual(len(graph["nodes"]), 70)
            self.assertEqual(visitor.prepare(self._create_request(graph, name="Guest added"))["status"], "prepared")
        finally:
            visitor.close()

    def test_snapshot_rejects_unnamed_node_before_allocation(self) -> None:
        from dungeonmind.application.vnext.publication import _publish_validated_command
        from dungeonmind.application.vnext.world_copy import _command

        source = self.service.graph()
        stored = self.repository.get_revision(source["world_id"], source["revision_id"])
        payload = copy.deepcopy(stored.graph_payload)
        payload["entities"].append({"entity_id": "entity:unnamed"})
        now = datetime.now(UTC)
        published = _publish_validated_command(
            _command(source["world_id"], stored, payload, "fixture:unnamed", now),
            publication_id="fixture:unnamed", repository=self.repository,
        )
        visitor = NativeGraphDemoService(
            self.repository, self.state_dir / "unnamed", storage_label="test-memory",
            allocation_id="visitor:unnamed", source_snapshot=(source["world_id"], published.published_revision_id, now),
        )
        try:
            with self.assertRaises(DemoError):
                visitor.graph()
            self.assertIsNone(self.repository.get_space_provisioning_receipt("native-world-copy:visitor:unnamed"))
        finally:
            visitor.close()

    def _create_request(
        self, graph: dict[str, Any], *, name: str = "Ivo", kind: str = "person"
    ) -> dict[str, str]:
        return {
            "operation_id": self._operation_id(),
            "expected_revision_id": graph["revision_id"],
            "kind": "create_object",
            "name": name,
            "object_kind": kind,
        }

    def test_seed_is_admitted_and_published_by_native_authorities(self) -> None:
        graph = self.service.graph()

        self.assertEqual(graph["storage"], "test-memory")
        self.assertEqual(
            {(node["name"], node["kind"]) for node in graph["nodes"]},
            {
                ("Mara", "person"),
                ("Tomas", "person"),
                ("Lantern Inn", "location"),
            },
        )
        self.assertEqual(len(graph["edges"]), 4)
        self.assertEqual(
            {
                (edge["predicate"], edge["source_id"], edge["target_id"])
                for edge in graph["edges"]
            },
            {
                ("knows", self._id(graph, "Mara"), self._id(graph, "Tomas")),
                ("knows", self._id(graph, "Tomas"), self._id(graph, "Mara")),
                ("visits", self._id(graph, "Mara"), self._id(graph, "Lantern Inn")),
                ("visits", self._id(graph, "Tomas"), self._id(graph, "Lantern Inn")),
            },
        )
        self.assertEqual(graph["capabilities"]["object_kinds"], ["person", "location"])
        self.assertFalse(graph["capabilities"]["rename"])
        self.assertFalse(graph["capabilities"]["delete"])
        self.assertEqual(len(graph["limitations"]), 1)

        source = self.repository.get_native_source_admission_receipt(
            graph["world_id"], "native-graph-demo:seed-source:v1"
        )
        publication = self.repository.get_prospective_publication(
            graph["world_id"], "prepared:native-graph-demo-seed-v1"
        )
        self.assertIsNotNone(source)
        self.assertIsNotNone(publication)
        self.assertEqual(
            source.published_revision_id,
            publication.publication_receipt.expected_parent_revision_id,
        )

        head = self.repository.get_head(graph["world_id"])
        stored = self.repository.get_revision(graph["world_id"], head.head_revision_id)
        self.assertEqual(stored.revision.revision_id, graph["revision_id"])
        self.assertEqual(stored.graph_payload_sha256, graph["graph_sha256"])
        self.assertTrue(all(node["id"].startswith("ent:") for node in graph["nodes"]))
        self.assertTrue(all(edge["id"].startswith("asrt:") for edge in graph["edges"]))

    def test_injected_store_and_allocation_keep_guest_graphs_separate(self) -> None:
        first_graph = self.service.graph()
        second_temp = tempfile.TemporaryDirectory()
        store = NativeGraphDemoStore(Path(second_temp.name))
        second = NativeGraphDemoService(
            self.repository,
            storage_label="test-memory",
            store=store,
            allocation_id="buddy-index-graph:test-session-two",
        )
        try:
            second_graph = second.graph()
            self.assertNotEqual(first_graph["world_id"], second_graph["world_id"])
            self.assertEqual(len(first_graph["nodes"]), len(second_graph["nodes"]))
            first_ids = {node["id"] for node in first_graph["nodes"]}
            second_ids = {node["id"] for node in second_graph["nodes"]}
            self.assertTrue(first_ids.isdisjoint(second_ids))
            self.assertEqual(self.service.graph()["world_id"], first_graph["world_id"])
        finally:
            second.close()
            second_temp.cleanup()

    def test_create_prepare_confirm_and_replay_use_exact_native_readback(self) -> None:
        before = self.service.graph()
        request = self._create_request(before)

        prepared = self.service.prepare(request)
        self.assertEqual(prepared["status"], "prepared")
        self.assertNotEqual(prepared["parent_revision_id"], before["revision_id"])
        operation_source = self.repository.get_native_source_admission_receipt(
            before["world_id"],
            "native-graph-demo:operation-source:"
            + request["operation_id"].replace("-", ""),
        )
        self.assertIsNotNone(operation_source)
        exact_source = self.repository.open_native_source_view(
            before["world_id"]
        ).get_native_text_source(
            source_artifact_id=operation_source.source_artifact_id,
            source_revision_id=operation_source.source_revision_id,
            span_id=operation_source.bindings[0].span_id,
        )
        self.assertEqual(
            exact_source.body_bytes, b"Authored demo entry: Ivo is a person.\n"
        )

        committed = self.service.confirm(request["operation_id"])
        self.assertEqual(committed["status"], "committed")
        after = committed["graph"]
        self.assertEqual(len(after["nodes"]), 4)
        self.assertEqual(len(after["edges"]), len(before["edges"]))
        created = next(node for node in after["nodes"] if node["name"] == "Ivo")
        self.assertEqual(created["kind"], "person")
        self.assertEqual(committed["created_node_id"], created["id"])
        receipt = self.repository.get_prospective_publication(
            before["world_id"], "prepared:" + request["operation_id"].replace("-", "")
        )
        self.assertIsNotNone(receipt)
        self.assertEqual(
            receipt.publication_receipt.published_revision_id, after["revision_id"]
        )

        replay = self.service.confirm(request["operation_id"])
        self.assertEqual(replay["graph"]["revision_id"], after["revision_id"])
        self.assertEqual(len(replay["graph"]["nodes"]), 4)
        self.assertEqual(replay["created_node_id"], created["id"])
        operation_status = self.service.operation(request["operation_id"])
        self.assertEqual(operation_status["created_node_id"], created["id"])
        prepared_replay = self.service.prepare(request)
        self.assertEqual(prepared_replay["status"], "committed")
        self.assertEqual(prepared_replay["graph"]["revision_id"], after["revision_id"])
        self.assertEqual(prepared_replay["created_node_id"], created["id"])

    def test_connect_uses_safe_custom_predicate_and_duplicate_intent_is_refused(
        self,
    ) -> None:
        graph = self.service.graph()
        request = {
            "operation_id": self._operation_id(),
            "expected_revision_id": graph["revision_id"],
            "kind": "connect",
            "source_id": self._id(graph, "Mara"),
            "target_id": self._id(graph, "Tomas"),
            "predicate": "helps.out",
        }
        prepared = self.service.prepare(request)
        self.assertEqual(prepared["status"], "prepared")
        result = self.service.confirm(request["operation_id"])
        self.assertNotIn("created_node_id", result)
        self.assertEqual(len(result["graph"]["edges"]), 5)
        new_edge = next(
            edge
            for edge in result["graph"]["edges"]
            if edge["predicate"] == "helps.out"
        )
        self.assertTrue(new_edge["id"].startswith("asrt:"))
        self.assertNotIn(
            "created_node_id", self.service.operation(request["operation_id"])
        )
        self.assertNotIn(
            "created_node_id", self.service.confirm(request["operation_id"])
        )

        duplicate_graph = result["graph"]
        duplicate = self.service.prepare(
            {
                **request,
                "operation_id": self._operation_id(),
                "expected_revision_id": duplicate_graph["revision_id"],
            }
        )
        self.assertEqual(duplicate["status"], "already_exists")
        self.assertNotIn("created_node_id", duplicate)
        self.assertEqual(
            duplicate["graph"]["revision_id"], duplicate_graph["revision_id"]
        )

    def test_stale_parent_unknown_fields_and_world_injection_are_rejected(self) -> None:
        graph = self.service.graph()
        request = self._create_request(graph)
        with self.assertRaises(DemoError) as stale:
            self.service.prepare({**request, "expected_revision_id": "rev:stale"})
        self.assertEqual(stale.exception.code, "stale_revision")
        self.assertIsNone(
            self.repository.get_native_source_admission_receipt(
                graph["world_id"],
                "native-graph-demo:operation-source:"
                + request["operation_id"].replace("-", ""),
            )
        )
        with self.assertRaises(DemoError) as extra:
            self.service.prepare({**request, "world_id": "space:another"})
        self.assertEqual(extra.exception.code, "invalid_request")
        with self.assertRaises(DemoError) as event:
            self.service.prepare(
                {**request, "object_kind": "event", "name": "Lantern Festival"}
            )
        self.assertEqual(event.exception.code, "unsupported_kind")
        self.assertIsNone(
            self.repository.get_native_source_admission_receipt(
                graph["world_id"],
                "native-graph-demo:operation-source:"
                + request["operation_id"].replace("-", ""),
            )
        )

    def test_name_and_relationship_label_byte_caps_precede_native_writes(self) -> None:
        graph = self.service.graph()
        before_head = self.repository.get_head(graph["world_id"])
        too_long_name = self._create_request(graph, name="n" * 129)
        with self.assertRaises(DemoError) as name_limit:
            self.service.prepare(too_long_name)
        self.assertEqual(name_limit.exception.code, "limit_exceeded")
        self.assertEqual(self.repository.get_head(graph["world_id"]), before_head)

        too_long_label = {
            "operation_id": self._operation_id(),
            "expected_revision_id": graph["revision_id"],
            "kind": "connect",
            "source_id": self._id(graph, "Mara"),
            "target_id": self._id(graph, "Tomas"),
            "predicate": "a" * 129,
        }
        with self.assertRaises(DemoError) as label_limit:
            self.service.prepare(too_long_label)
        self.assertEqual(label_limit.exception.code, "limit_exceeded")
        self.assertEqual(self.repository.get_head(graph["world_id"]), before_head)

    def test_reused_operation_id_is_bound_to_exact_canonical_input(self) -> None:
        graph = self.service.graph()
        request = self._create_request(graph)
        first = self.service.prepare(request)
        replay = self.service.prepare(request)
        self.assertEqual(replay["status"], "prepared")
        self.assertEqual(replay["parent_revision_id"], first["parent_revision_id"])
        with self.assertRaises(DemoError) as conflict:
            self.service.prepare({**request, "name": "Different"})
        self.assertEqual(conflict.exception.code, "operation_id_conflict")

    def test_same_name_does_not_define_identity_or_break_seed_restart_check(
        self,
    ) -> None:
        graph = self.service.graph()
        request = self._create_request(graph, name="Mara")
        self.service.prepare(request)
        committed = self.service.confirm(request["operation_id"])
        self.assertEqual(committed["status"], "committed")
        publication = self.repository.get_prospective_publication(
            graph["world_id"], "prepared:" + request["operation_id"].replace("-", "")
        )
        self.assertIsNotNone(publication)
        native_created = next(
            item
            for item in publication.prospective_result.results
            if item.client_op_id == "new-object" and item.result_kind == "entity"
        )
        self.assertEqual(committed["created_node_id"], native_created.durable_id)
        maras = [node for node in committed["graph"]["nodes"] if node["name"] == "Mara"]
        self.assertEqual(len(maras), 2)
        self.assertEqual(len({node["id"] for node in maras}), 2)
        self.assertIn(committed["created_node_id"], {node["id"] for node in maras})
        self.service.close()

        restarted = NativeGraphDemoService(
            self.repository, self.state_dir, storage_label="test-memory"
        )
        self.assertEqual(
            len(
                [node for node in restarted.graph()["nodes"] if node["name"] == "Mara"]
            ),
            2,
        )
        self.assertEqual(
            restarted.operation(request["operation_id"])["created_node_id"],
            native_created.durable_id,
        )
        restarted.close()

    def test_lost_response_recovers_native_receipt_before_replay(self) -> None:
        graph = self.service.graph()
        request = self._create_request(graph, name="Rin")
        self.service.prepare(request)
        record = self.service._store.get_operation(request["operation_id"])
        prepared = self.service._record_prepared(record)

        # Simulate native publication succeeding while the local response/journal
        # update is lost. Operation status must recover this receipt and exact child.
        self.service._runtime(
            prepared_id=prepared.prepared_change_id
        ).commit_prepared_change(prepared, confirmed_by="native-graph-demo-user")
        recovered = self.service.operation(request["operation_id"])
        self.assertEqual(recovered["status"], "committed")
        self.assertEqual(len(recovered["graph"]["nodes"]), 4)
        recovered_node = next(
            node for node in recovered["graph"]["nodes"] if node["name"] == "Rin"
        )
        self.assertEqual(recovered["created_node_id"], recovered_node["id"])
        self.assertEqual(
            self.service.operation(request["operation_id"])["status"], "committed"
        )
        self.assertEqual(
            self.service.operation(request["operation_id"])["created_node_id"],
            recovered_node["id"],
        )

    def test_unknown_commit_without_receipt_stays_unknown_and_is_not_redispatched(
        self,
    ) -> None:
        graph = self.service.graph()
        request = self._create_request(graph, name="Tavi")
        self.service.prepare(request)
        self.service._store.mark_operation_unknown(
            request["operation_id"], updated_at="test"
        )
        publication_id = "prepared:" + request["operation_id"].replace("-", "")

        operation = self.service.operation(request["operation_id"])
        self.assertEqual(operation["status"], "unknown")
        prepared_again = self.service.prepare(request)
        self.assertEqual(prepared_again["status"], "unknown")
        confirmed_again = self.service.confirm(request["operation_id"])
        self.assertEqual(confirmed_again["status"], "unknown")
        self.assertIsNone(
            self.repository.get_publication_receipt(graph["world_id"], publication_id)
        )
        self.assertIsNone(
            self.repository.get_prospective_publication(
                graph["world_id"], publication_id
            )
        )

    def test_prepared_journal_tamper_is_detected_before_native_commit(self) -> None:
        graph = self.service.graph()
        request = self._create_request(graph, name="Uma")
        self.service.prepare(request)
        connection = sqlite3.connect(self.state_dir / "native_graph_demo.sqlite3")
        try:
            row = connection.execute(
                "SELECT prepared_json FROM demo_operations WHERE operation_id = ?",
                (request["operation_id"],),
            ).fetchone()
            prepared_json = row[0]
            connection.execute(
                "UPDATE demo_operations SET prepared_json = ? WHERE operation_id = ?",
                (
                    prepared_json.replace('"new-object-name"', '"changed-name"'),
                    request["operation_id"],
                ),
            )
            connection.commit()
        finally:
            connection.close()
        with self.assertRaises(DemoError) as tampered:
            self.service.confirm(request["operation_id"])
        self.assertEqual(tampered.exception.code, "journal_integrity_failure")
        self.assertIsNone(
            self.repository.get_publication_receipt(
                graph["world_id"],
                "prepared:" + request["operation_id"].replace("-", ""),
            )
        )

    def test_substituted_operation_row_id_cannot_confirm_prepared_intent(self) -> None:
        graph = self.service.graph()
        request = self._create_request(graph, name="Rhea")
        self.service.prepare(request)
        substituted_id = self._operation_id()
        connection = sqlite3.connect(self.state_dir / "native_graph_demo.sqlite3")
        try:
            connection.execute(
                "UPDATE demo_operations SET operation_id = ? WHERE operation_id = ?",
                (substituted_id, request["operation_id"]),
            )
            connection.commit()
        finally:
            connection.close()

        with self.assertRaises(DemoError) as tampered:
            self.service.confirm(substituted_id)
        self.assertEqual(
            tampered.exception.code, "prepared_operation_integrity_failure"
        )
        self.assertIsNone(
            self.repository.get_publication_receipt(
                graph["world_id"],
                "prepared:" + substituted_id.replace("-", ""),
            )
        )

    def test_reservation_parent_must_match_hashed_request_before_recovery(self) -> None:
        graph = self.service.graph()
        request = self._create_request(graph, name="Sera")
        normalized, request_json = self.service._validate_prepare_request(request)
        with self.service._store.atomic():
            self.service._store.reserve_operation(
                operation_id=request["operation_id"],
                request_json=request_json,
                parent_revision_id=graph["revision_id"],
                updated_at="test",
            )

        connection = sqlite3.connect(self.state_dir / "native_graph_demo.sqlite3")
        try:
            connection.execute(
                "UPDATE demo_operation_reservations SET parent_revision_id = ? WHERE operation_id = ?",
                ("tampered-parent", request["operation_id"]),
            )
            connection.commit()
        finally:
            connection.close()

        recovered = self.service.operation(normalized["operation_id"])
        self.assertEqual(recovered["status"], "unknown")
        self.assertEqual(
            self.repository.get_head(graph["world_id"]).head_revision_id,
            graph["revision_id"],
        )
        self.assertIsNone(
            self.repository.get_native_source_admission_receipt(
                graph["world_id"],
                "native-graph-demo:operation-source:"
                + request["operation_id"].replace("-", ""),
            )
        )

    def test_commit_crash_persists_unknown_before_dispatch_across_restart(self) -> None:
        graph = self.service.graph()
        request = self._create_request(graph, name="Tera")
        self.service.prepare(request)
        publication_id = "prepared:" + request["operation_id"].replace("-", "")
        dispatches: list[str] = []

        class SimulatedProcessCrash(BaseException):
            pass

        class CrashingRuntime:
            def commit_prepared_change(self, *_args: Any, **_kwargs: Any) -> Any:
                dispatches.append("attempted")
                raise SimulatedProcessCrash()

        self.service._runtime = lambda **_kwargs: CrashingRuntime()
        with self.assertRaises(SimulatedProcessCrash):
            self.service.confirm(request["operation_id"])
        record = self.service._store.get_operation(request["operation_id"])
        self.assertEqual(record["status"], "unknown")
        self.assertEqual(dispatches, ["attempted"])
        self.assertIsNone(
            self.repository.get_publication_receipt(graph["world_id"], publication_id)
        )

        self.service.close()
        restarted = NativeGraphDemoService(
            self.repository, self.state_dir, storage_label="test-memory"
        )
        self.service = restarted

        class NeverDispatchRuntime:
            def commit_prepared_change(self, *_args: Any, **_kwargs: Any) -> Any:
                dispatches.append("redispatched")
                raise AssertionError("unknown commit outcome must not be redispatched")

        restarted._runtime = lambda **_kwargs: NeverDispatchRuntime()
        self.assertEqual(
            restarted.operation(request["operation_id"])["status"], "unknown"
        )
        self.assertEqual(
            restarted.confirm(request["operation_id"])["status"], "unknown"
        )
        self.assertEqual(dispatches, ["attempted"])

    def test_stale_preparation_after_other_source_admission_requires_new_review(
        self,
    ) -> None:
        first_graph = self.service.graph()
        first = self._create_request(first_graph, name="Milo")
        self.service.prepare(first)
        second_parent = self.service.graph()
        second = self._create_request(second_parent, name="Nia")
        self.service.prepare(second)

        stale = self.service.confirm(first["operation_id"])
        self.assertEqual(stale["status"], "rejected")
        self.assertEqual(stale["code"], "stale_revision")
        self.assertIn("current graph", stale["error"])
        recovered = self.service.operation(first["operation_id"])
        self.assertEqual(recovered["status"], "rejected")
        self.assertEqual(recovered["code"], "stale_revision")
        replayed = self.service.prepare(first)
        self.assertEqual(replayed["status"], "rejected")
        self.assertIsNone(
            self.repository.get_publication_receipt(
                first_graph["world_id"],
                "prepared:" + first["operation_id"].replace("-", ""),
            )
        )

    def test_operation_lookup_distinguishes_not_found_from_recorded_unknown(
        self,
    ) -> None:
        missing_id = self._operation_id()
        self.assertEqual(
            self.service.operation(missing_id),
            {"operation_id": missing_id, "status": "not_found"},
        )
        graph = self.service.graph()
        request = self._create_request(graph, name="Jules")
        self.service.prepare(request)
        self.service._store.mark_operation_unknown(
            request["operation_id"], updated_at="test"
        )
        self.assertEqual(
            self.service.operation(request["operation_id"])["status"], "unknown"
        )

    def test_operation_reservation_recovers_admitted_source_without_duplicate_write(
        self,
    ) -> None:
        graph = self.service.graph()
        request = self._create_request(graph, name="Kei")
        normalized, request_json = self.service._validate_prepare_request(request)
        with self.service._store.atomic():
            self.service._store.reserve_operation(
                operation_id=request["operation_id"],
                request_json=request_json,
                parent_revision_id=graph["revision_id"],
                updated_at="test",
            )
            with self.service._store.checkpoint():
                pass

        receipt = self.service._admit_operation_source(
            normalized, expected_parent_revision_id=graph["revision_id"]
        )
        head_after_admission = self.repository.get_head(graph["world_id"])
        self.assertEqual(
            head_after_admission.head_revision_id, receipt.published_revision_id
        )
        recovered = self.service.operation(request["operation_id"])
        self.assertEqual(recovered["status"], "prepared")
        self.assertEqual(self.service._store.operation_count(), 2)
        self.assertIsNone(self.service._store.get_reservation(request["operation_id"]))
        self.assertEqual(
            self.repository.get_head(graph["world_id"]).head_revision_id,
            head_after_admission.head_revision_id,
        )

    def test_prepare_persists_reservation_before_native_source_admission(self) -> None:
        graph = self.service.graph()
        request = self._create_request(graph, name="Venn")
        original_admit = self.service._admit_operation_source
        observations: list[bool] = []

        def check_reserved(request_data: dict[str, str], **kwargs: Any):
            reservation = self.service._store.get_reservation(request["operation_id"])
            observations.append(reservation is not None)
            self.assertIsNone(
                self.repository.get_native_source_admission_receipt(
                    graph["world_id"],
                    "native-graph-demo:operation-source:"
                    + request["operation_id"].replace("-", ""),
                )
            )
            return original_admit(request_data, **kwargs)

        self.service._admit_operation_source = check_reserved
        prepared = self.service.prepare(request)
        self.assertEqual(prepared["status"], "prepared")
        self.assertEqual(observations, [True])
        self.assertIsNone(self.service._store.get_reservation(request["operation_id"]))

    def test_native_read_outage_does_not_relabel_committed_outcome(self) -> None:
        graph = self.service.graph()
        request = self._create_request(graph, name="Native outage witness")
        self.service.prepare(request)
        committed = self.service.confirm(request["operation_id"])
        self.assertEqual(committed["status"], "committed")
        head = self.repository.get_head(graph["world_id"])
        failures = (
            PersistenceUnavailableError("offline"),
            PersistenceIntegrityError("unverifiable"),
            OSError("transport unavailable"),
            RuntimeError("unexpected read failure"),
            DemoError("native_authority_unavailable", "Unavailable", 503),
        )
        for method in ("get_native_source_admission_receipt", "get_revision"):
            for failure in failures:
                with self.subTest(method=method, failure=type(failure).__name__):
                    with (
                        mock.patch.object(self.repository, method, side_effect=failure),
                        mock.patch.object(
                            self.service,
                            "_runtime",
                            side_effect=AssertionError("must not redispatch"),
                        ),
                    ):
                        for action in (self.service.operation, self.service.confirm):
                            with self.assertRaises(DemoError) as error:
                                action(request["operation_id"])
                            self.assertEqual(error.exception.status, 503)
                            self.assertNotIn("was not committed", str(error.exception))
                    self.assertEqual(
                        self.service._store.get_operation(request["operation_id"])[
                            "status"
                        ],
                        "committed",
                    )
                    self.assertEqual(self.repository.get_head(graph["world_id"]), head)
        recovered = self.service.operation(request["operation_id"])
        self.assertEqual(recovered["status"], "committed")
        self.assertEqual(recovered["graph"], committed["graph"])

    def test_operation_quota_is_enforced_before_native_source_or_head_change(
        self,
    ) -> None:
        graph = self.service.graph()
        before_head = self.repository.get_head(graph["world_id"])
        request = self._create_request(graph, name="Lio")
        self.service._store.max_operations = self.service._store.operation_count()

        with self.assertRaises(DemoError) as full:
            self.service.prepare(request)
        self.assertEqual(full.exception.code, "operation_limit_reached")
        self.assertEqual(self.repository.get_head(graph["world_id"]), before_head)
        self.assertIsNone(
            self.repository.get_native_source_admission_receipt(
                graph["world_id"],
                "native-graph-demo:operation-source:"
                + request["operation_id"].replace("-", ""),
            )
        )
        self.assertIsNone(self.service._store.get_reservation(request["operation_id"]))

    @staticmethod
    def _id(graph: dict[str, Any], name: str) -> str:
        return next(node["id"] for node in graph["nodes"] if node["name"] == name)


if __name__ == "__main__":
    unittest.main()


def _legacy_postgres_template(repo, state_dir):
    from dungeonmind.application.vnext import create_empty_space

    template = NativeGraphDemoService(repo, state_dir)
    create_empty_space(
        repository=repo,
        allocation_id=template._allocation_id,
        created_at=datetime.now(UTC),
        domain_contract=template._domain,
        semantic_profile=template._profile,
    )
    return template


def _forbid_guest_genesis_payload(repo, allocation_id, monkeypatch):
    allocation = repo.get_space_provisioning_receipt(f"native-world-copy:{allocation_id}")
    assert allocation is not None
    genesis = (allocation.space_id, allocation.publication_receipt.published_revision_id)
    for method in ("get_revision", "_read_record_graph"):
        read = getattr(repo, method)

        def guarded(space, revision, *, read=read):
            assert (space, revision) != genesis, "Guest copy reopened its genesis payload"
            return read(space, revision)

        monkeypatch.setattr(repo, method, guarded)


def test_reopen_guest_graph_after_record_publication(
    tmp_path, native_core_dsn, application_state_dsn, monkeypatch,
):
    from dataclasses import replace
    from hashlib import sha256

    import pytest
    from dungeonmind.application.vnext.audience_migration import publish_audience_graph_migration
    from dungeonmind.contracts.vnext.native_source import NativeTextSourceAdmissionV1
    from dungeonmind.infrastructure.postgres import PostgresDatabase, PostgresNativeSourceEvidenceRepository
    from dungeonmind.infrastructure.postgres import record_world_copy
    from dungeonmind.infrastructure.postgres.record_add import RecordAddCommand
    from dungeonmind.infrastructure.postgres.record_source import RecordSourceCommand
    from graph_memory.vnext.domain_runtime import GM_LABEL, PLAYER_LABEL
    from worldkeeper.integrations.dungeonmind.record_commit import DungeonMindRecordCommitAuthority

    from application_state.engine import connect
    from application_state.index_graph.sessions import create_session
    from application_state.index_graph.store import IndexGraphStore
    from apps.live_control_server.native_graph_demo import service as demo
    from tests.test_record_statement_write import convert_lane

    db = PostgresDatabase(native_core_dsn)
    repo = PostgresNativeSourceEvidenceRepository(db)
    def admit(service, space, parent, admission_id):
        body = b"A new note stays in this guest's Graph."
        digest = sha256(body).hexdigest()
        command = RecordSourceCommand(
            request=NativeTextSourceAdmissionV1(
                space_id=space,
                admission_id=admission_id,
                expected_parent_revision_id=parent,
                created_at=datetime.now(UTC),
                body_text=body.decode(),
                expected_body_sha256=digest,
                source_classification="dungeonbuddy.source:worldbuilding",
                authority="primary",
                visibility={"kind": "labels_any", "labels": [GM_LABEL]},
                spans=[dict(
                    client_ref="note", evidence_role="support", start_byte=0, end_byte=len(body),
                    expected_slice_sha256=digest,
                )],
            ),
            domain_contract=service._domain,
            semantic_profile=service._profile,
            authorize=lambda _, request: request.space_id == space,
        )
        intent = command.prepare(db)
        command.dispatch(db, intent)
        receipt = command.read(db, intent)
        assert receipt is not None
        return receipt

    template = _legacy_postgres_template(repo, tmp_path / "template")
    try:
        graph = template.graph()
        pin = publish_audience_graph_migration(
            repo,
            space_id=graph["world_id"],
            expected_parent_revision_id=graph["revision_id"],
            domain_contract=template._domain,
            publication_id="template:audience",
            created_at=datetime.now(UTC),
            gm_label=GM_LABEL,
            player_label=PLAYER_LABEL,
        )
        convert_lane(db, graph["world_id"], pin.published_revision_id)
        native_pin = admit(
            template, graph["world_id"], pin.published_revision_id, "template:record-source",
        ).publication_receipt.published_revision_id
    finally:
        template.close()

    upgrade_core_fixture("head")
    _, session = create_session()
    kwargs = dict(
        allocation_id=session.allocation_id,
        source_snapshot=(graph["world_id"], native_pin, datetime.now(UTC)),
        require_audience_snapshot=True,
        capacity_cache=demo.GraphCapacityCache(),
    )

    def open_guest(**options):
        return NativeGraphDemoService(
            repo, store=IndexGraphStore(session.session_id, session.allocation_id), **kwargs, **options,
        )

    class RestrictedRepository(PostgresNativeSourceEvidenceRepository):
        def get_revision(self, space_id, revision_id):
            if (space_id, revision_id) == (graph["world_id"], native_pin):
                raise DemoError("template_access_denied", "Shared World access denied.", 403)
            return super().get_revision(space_id, revision_id)

    restricted_id = "guest:record-template-access-denied"
    restricted = NativeGraphDemoService(
        RestrictedRepository(db), tmp_path / "restricted", **{**kwargs, "allocation_id": restricted_id},
    )
    try:
        with pytest.raises(DemoError, match="Shared World access denied"):
            restricted.initialize_world_binding()
        assert repo.get_space_provisioning_receipt(f"native-world-copy:{restricted_id}") is None
    finally:
        restricted.close()

    denied_id = "guest:record-template-too-large"
    denied = NativeGraphDemoService(
        repo, tmp_path / "denied", read_source_record_metadata=True,
        **{**kwargs, "allocation_id": denied_id},
    )
    try:
        with monkeypatch.context() as limited:
            limited.setattr(demo, "_MAX_GRAPH_BYTES", 1)
            with pytest.raises(DemoError, match="exceeds this session's graph capacity"):
                denied.initialize_world_binding()
        assert denied._store.get_metadata("source_snapshot") is None
        assert repo.get_space_provisioning_receipt(f"native-world-copy:{denied_id}") is None
    finally:
        denied.close()

    visitor = open_guest(read_source_record_metadata=True)
    try:
        with monkeypatch.context() as binding:
            read = PostgresNativeSourceEvidenceRepository._read_record_graph
            exported_pins = []

            def read_template_only(repository, space_id, revision_id):
                assert (space_id, revision_id) == (graph["world_id"], native_pin)
                exported_pins.append(revision_id)
                return read(repository, space_id, revision_id)

            binding.setattr(PostgresNativeSourceEvidenceRepository, "_read_record_graph", read_template_only)
            visitor.initialize_world_binding()
            assert exported_pins == [native_pin]
        before = visitor.graph()
        mara = next(node["id"] for node in before["nodes"] if node["name"] == "Mara")
        sources = visitor.node_sources(mara)
        space = before["world_id"]
        with db.transaction() as conn:
            assert conn.execute(
                """SELECT bool_and(record_backed AND graph_payload IS NULL) AS complete
                   FROM dungeonmind.knowledge_revisions WHERE space_id=%s""",
                (space,),
            ).fetchone()["complete"]

        previous_payload_size = len(
            repo._read_record_graph(space, before["revision_id"])._payload_json.encode("utf-8")
        )
        with monkeypatch.context() as limited:
            limited.setattr(demo, "_MAX_GRAPH_BYTES", previous_payload_size)
            assert visitor.graph() == before  # A payload exactly at the cap is allowed.
            receipt = admit(visitor, space, before["revision_id"], "guest:record-source")
            head = receipt.publication_receipt.published_revision_id
            request = dict(
                kind="create_object", operation_id=str(uuid.uuid4()),
                expected_revision_id=before["revision_id"], object_kind="person", name="Visitor",
            )
            # The newer revision adds only evidence. It fits the row limits but
            # exceeds the byte cap, even when an earlier pin passed the same cap.
            for pin in (before["revision_id"], head):
                with pytest.raises(DemoError, match="demo read cap") as error:
                    visitor.prepare({**request, "expected_revision_id": pin})
                assert (error.value.code, error.value.status) == ("native_graph_limit_failure", 503)
            with pytest.raises(DemoError, match="demo read cap") as error:
                visitor.node_sources(mara)
            assert (error.value.code, error.value.status) == ("native_graph_limit_failure", 503)
            assert visitor._store.get_reservation(request["operation_id"]) is None
            assert repo.get_native_source_admission_receipt(
                space, visitor._operation_source_id(request),
            ) is None
            assert repo.get_head(space).head_revision_id == head
    finally:
        visitor.close()

    _forbid_guest_genesis_payload(repo, kwargs["allocation_id"], monkeypatch)
    reopened = open_guest(read_source_record_metadata=True)
    try:
        def forbid_copy_work(*args, **kwargs):
            pytest.fail("reopening a saved guest replayed copy work or wrote its binding")

        save_metadata = reopened._store.set_metadata

        def allow_only_verified_size(key, value):
            assert key == demo._GRAPH_SIZE_METADATA
            save_metadata(key, value)

        with monkeypatch.context() as warm:
            warm.setattr(record_world_copy, "_verify_transition", forbid_copy_work)
            warm.setattr(repo, "get_space_provisioning_receipt", forbid_copy_work)
            warm.setattr(demo, "read_retained_record_metadata_if_active", forbid_copy_work)
            warm.setattr(reopened._store, "set_metadata", allow_only_verified_size)
            warm.setattr(reopened._store, "checkpoint", forbid_copy_work)
            with monkeypatch.context() as binding:
                queries = []
                execute = reopened._store._execute

                def observe_bindings(query, params):
                    if "FROM application_state.index_graph_bindings" in query:
                        queries.append(tuple(params[1]))
                    return execute(query, params)

                binding.setattr(reopened._store, "_execute", observe_bindings)
                binding.setattr(repo, "_read_record_graph", forbid_copy_work)
                binding.setattr(demo, "read_record_head_if_active", forbid_copy_work)
                reopened.initialize_world_binding()
                assert queries == [("source_snapshot", "space_id", "genesis_revision_id")]
            after = reopened.graph()
        assert after["world_id"] == before["world_id"]
        assert after["revision_id"] == receipt.publication_receipt.published_revision_id
        assert after["nodes"] == before["nodes"]
        assert after["edges"] == before["edges"]
        assert reopened.node_sources(mara) == sources
        assert repo.get_head(graph["world_id"]).head_revision_id == native_pin

        def forbid_graph_encoding(*args, **kwargs):
            pytest.fail("Buddy re-encoded DungeonMind's canonical record export")

        with monkeypatch.context() as exported:
            exported.setattr(demo, "canonical_graph_json", forbid_graph_encoding)
            assert reopened.graph() == after

        read = repo._read_record_graph
        reads = []

        def observe(space_id, revision_id):
            reads.append((space_id, revision_id))
            return read(space_id, revision_id)

        with monkeypatch.context() as observed:
            observed.setattr(repo, "_read_record_graph", observe)
            observed.setattr(demo, "open_admitted_native_text", forbid_copy_work)
            assert reopened.node_sources(mara) == sources
            with pytest.raises(DemoError) as missing:
                reopened.node_sources("ent:missing")
            assert (missing.value.code, missing.value.status) == ("node_not_found", 404)
        assert reads == []  # The worker already verified the current display revision.
        pin = (space, after["revision_id"])
        with monkeypatch.context() as cold:
            cold.setattr(reopened, "_capacity_cache", demo.GraphCapacityCache())
            cold.setattr(repo, "_read_record_graph", observe)
            assert reopened.node_sources(mara) == sources
            with pytest.raises(DemoError) as missing:
                reopened.node_sources("ent:missing")
            assert (missing.value.code, missing.value.status) == ("node_not_found", 404)
        assert reads == []

        with monkeypatch.context() as uncached:
            uncached.setattr(reopened, "_capacity_cache", demo.GraphCapacityCache())
            uncached.setattr(reopened, "_saved_graph_size", lambda _: None)
            uncached.setattr(repo, "_read_record_graph", observe)
            assert reopened.node_sources(mara) == sources
        assert reads == [pin]  # A missing size proof still requires exact display verification.

        with monkeypatch.context() as unscoped:
            unscoped.setattr(demo, "read_record_evidence_excerpts_if_active", lambda *args, **kwargs: None)
            assert reopened.node_sources(mara) == sources

        def wrong_space(space_id, revision_id):
            actual = read(space_id, revision_id)
            foreign = actual.revision.model_copy(update={"space_id": graph["world_id"]})
            return replace(actual, revision=foreign)

        with monkeypatch.context() as corrupt:
            corrupt.setattr(reopened, "_capacity_cache", demo.GraphCapacityCache())
            corrupt.setattr(reopened, "_saved_graph_size", lambda _: None)
            corrupt.setattr(repo, "_read_record_graph", wrong_space)
            with pytest.raises(DemoError, match="exact readback"):
                reopened.node_sources(mara)

            corrupt.setattr(repo, "_read_record_graph", lambda space_id, _: read(
                space_id, before["revision_id"],
            ))
            with pytest.raises(DemoError, match="exact readback"):
                reopened.graph()

            corrupt.setattr(repo, "_read_record_graph", lambda space, revision: replace(
                read(space, revision), graph_payload_sha256="0" * 64,
            ))
            with pytest.raises(DemoError, match="exact readback"):
                reopened.graph()

            def changed_wire(space_id, revision_id):
                actual = read(space_id, revision_id)
                return replace(actual, _payload_json=f"{actual._payload_json} ")

            corrupt.setattr(repo, "_read_record_graph", changed_wire)
            with pytest.raises(DemoError, match="exact readback"):
                reopened.graph()
        with reopened._store.atomic():
            reopened._store.set_metadata("genesis_revision_id", after["revision_id"])
    finally:
        reopened.close()

    editor = open_guest(read_source_record_metadata=True)
    try:
        request = {**request, "expected_revision_id": after["revision_id"], "name": "Élan"}
        # A stale local completion pin uses full recovery and repairs the
        # binding to its original completion rather than copying a new World.
        assert editor.graph() == after
        assert editor._store.get_metadata("genesis_revision_id") == before["revision_id"]
        base_capacity = editor._capacity_cache.get(editor._capacity_key(after["revision_id"]))
        assert base_capacity is not None

        def forbid_graph_read(*args):
            pytest.fail("Create rebuilt the already verified record Graph")

        with monkeypatch.context() as cold:
            cold.setattr(editor, "_capacity_cache", demo.GraphCapacityCache())
            cold.setattr(repo, "_read_record_graph", forbid_graph_read)
            assert editor.prepare(request)["status"] == "prepared"

        def preflight_unavailable(*args):
            raise PersistenceUnavailableError("simulated plan read failure")

        with monkeypatch.context() as preflight:
            preflight.setattr(DungeonMindRecordCommitAuthority, "_plan", preflight_unavailable)
            assert editor.confirm(request["operation_id"], record_receipt_only=True, draft=request)["status"] == "unknown"
            assert editor._store.get_operation(request["operation_id"])["status"] == "prepared"

        with monkeypatch.context() as warm:
            warm.setattr(repo, "_read_record_graph", forbid_graph_read)
            prepared = editor.prepare(request)
            assert prepared["status"] == "prepared"
            assert editor.prepare(request) == prepared

            def forbid_result_lookup(*args):
                pytest.fail("fresh confirmation read the result before locked dispatch")

            original_dispatch = RecordAddCommand.dispatch

            def lose_dispatch_reply(command, database, intent):
                with connect(application_state_dsn) as app:
                    state = app.execute(
                        "SELECT status FROM application_state.index_graph_operations "
                        "WHERE session_id=%s AND operation_id=%s",
                        (session.session_id, request["operation_id"]),
                    ).fetchone()
                assert state == ("unknown",)
                original_dispatch(command, database, intent)
                raise PersistenceUnavailableError("simulated lost commit reply")

            warm.setattr(DungeonMindRecordCommitAuthority, "read_prepared_change", forbid_result_lookup)
            warm.setattr(RecordAddCommand, "dispatch", lose_dispatch_reply)
            receipt = editor.confirm(request["operation_id"], record_receipt_only=True, draft=request)
            assert receipt["status"] == "committed"
            assert receipt["display_patch"]["node"] == {
                "id": receipt["change"]["created_node_id"], "name": "Élan", "kind": "person",
            }
        child_id = receipt["change"]["committed_revision_id"]
        child_capacity = editor._capacity_cache.get(editor._capacity_key(child_id))
        assert child_capacity is not None
        confirmed = editor.confirm(request["operation_id"])
        assert confirmed["status"] == "committed"
        assert len(confirmed["graph"]["nodes"]) == len(after["nodes"]) + 1
        assert confirmed["graph"]["nodes"][receipt["display_patch"]["node_position"]] == receipt["display_patch"]["node"]
        assert editor.confirm(request["operation_id"]) == confirmed
        readback = repo._read_record_graph(space, confirmed["graph"]["revision_id"])
        byte_count = len(readback._payload_json.encode("utf-8"))
        assert byte_count > len(readback._payload_json)
        assert child_capacity.size.payload_bytes == byte_count
        assert editor._saved_graph_size(child_id) == child_capacity.size
        for cap in (byte_count, byte_count - 1):
            with monkeypatch.context() as limited_patch:
                limited_patch.setattr(demo, "_MAX_GRAPH_BYTES", cap)
                limited_patch.setattr(repo, "_read_record_graph", forbid_graph_read)
                editor._capacity_cache.remember(editor._capacity_key(after["revision_id"]), base_capacity)
                replay = editor.operation(request["operation_id"], record_receipt_only=True, draft=request)
                assert replay["change"] == receipt["change"]
                assert ("display_patch" in replay) == (cap == byte_count)
        with monkeypatch.context() as cold:
            cold.setattr(editor, "_capacity_cache", demo.GraphCapacityCache())
            cold.setattr(repo, "_read_record_graph", forbid_graph_read)
            assert editor.operation(request["operation_id"], record_receipt_only=True, draft=request) == {
                key: value for key, value in receipt.items() if key != "display_patch"
            }
        with monkeypatch.context() as limit:
            limit.setattr(demo, "_MAX_GRAPH_BYTES", byte_count)
            assert editor.graph() == confirmed["graph"]
            limit.setattr(demo, "_MAX_GRAPH_BYTES", byte_count - 1)
            with pytest.raises(DemoError, match="demo read cap") as error:
                editor.graph()
            assert (error.value.code, error.value.status) == ("native_graph_limit_failure", 503)

        assert editor.graph() == confirmed["graph"]
        assert editor._saved_graph_size(child_id) == child_capacity.size
        advanced = admit(editor, space, child_id, "guest:advanced-display")
        advanced_id = advanced.publication_receipt.published_revision_id
        assert editor._saved_graph_size(advanced_id) is None
        with monkeypatch.context() as cold:
            cold.setattr(editor, "_capacity_cache", demo.GraphCapacityCache())
            with pytest.raises(DemoError) as stale_prepare:
                editor.prepare({
                    **request, "operation_id": str(uuid.uuid4()), "expected_revision_id": child_id,
                })
            assert stale_prepare.value.code == "stale_revision"

        with monkeypatch.context() as stale:
            stale.setattr(repo, "_read_record_graph", forbid_graph_read)
            replay = editor.operation(request["operation_id"], record_receipt_only=True, draft=request)
            assert replay["change"] == receipt["change"]
            assert "display_patch" not in replay

        current = editor.graph()
        material = editor._store.get_metadata(demo._GRAPH_SIZE_METADATA)
        assert material is not None
        with editor._store.atomic():
            editor._store.set_metadata(demo._GRAPH_SIZE_METADATA, material + " ")
        assert editor._saved_graph_size(advanced_id) is None
        assert editor.graph() == current

        draft = {
            "kind": "connect", "operation_id": str(uuid.uuid4()),
            "expected_revision_id": advanced_id, "source_id": receipt["change"]["created_node_id"],
            "target_id": mara, "predicate": "knows",
        }
        with monkeypatch.context() as cold:
            cold.setattr(editor, "_capacity_cache", demo.GraphCapacityCache())
            cold.setattr(repo, "_read_record_graph", forbid_graph_read)
            assert editor.prepare(draft)["status"] == "prepared"
            connect = editor.confirm(draft["operation_id"], record_receipt_only=True, draft=draft)
        assert connect["status"] == "committed"
        assert connect["display_patch"]["edge"]["source_id"] == draft["source_id"]
        connected_id = connect["change"]["committed_revision_id"]
        size = editor._saved_graph_size(connected_id)
        assert size is not None and size.edges == len(current["edges"]) + 1
        assert size.payload_bytes == len(read(space, connected_id)._payload_json.encode("utf-8"))

        faults = []

        def fail_only_graph_size(action):
            def run(key, *args):
                if key == demo._GRAPH_SIZE_METADATA:
                    faults.append("write" if args else "read")
                    editor._store._execute("SELECT 1 / 0")
                return action(key, *args)
            return run

        next_draft = {
            **request, "operation_id": str(uuid.uuid4()), "expected_revision_id": connected_id,
            "name": "Oona",
        }
        with monkeypatch.context() as outage:
            outage.setattr(editor, "_capacity_cache", demo.GraphCapacityCache())
            outage.setattr(editor._store, "get_metadata", fail_only_graph_size(editor._store.get_metadata))
            assert editor.prepare(next_draft)["status"] == "prepared"
        with monkeypatch.context() as outage:
            outage.setattr(editor._store, "set_metadata", fail_only_graph_size(editor._store.set_metadata))
            assert editor.graph()["revision_id"] != connected_id  # The prepared source is current.
            saved = editor.confirm(next_draft["operation_id"], record_receipt_only=True, draft=next_draft)
            assert saved["status"] == "committed"
            assert editor._store.get_operation(next_draft["operation_id"])["status"] == "committed"
            full_replay = editor.confirm(next_draft["operation_id"])
            assert full_replay["status"] == "committed"
            assert full_replay["graph"]["revision_id"] == saved["change"]["committed_revision_id"]
        assert faults == ["read", "write", "write", "write"]

        starting = editor.graph(include_order_keys=True)
        assert all(node["name_sort_key"] == node["name"].casefold() for node in starting["nodes"])
        assert all("name_sort_key" not in node for node in editor.graph()["nodes"])
        cold_create = {
            **request, "operation_id": str(uuid.uuid4()),
            "expected_revision_id": starting["revision_id"], "name": "ßara",
        }
        with monkeypatch.context() as cold:
            cold.setattr(editor, "_capacity_cache", demo.GraphCapacityCache())
            cold.setattr(repo, "_read_record_graph", forbid_graph_read)
            assert editor.prepare(cold_create)["status"] == "prepared"
            saved_create = editor.confirm(
                cold_create["operation_id"], record_receipt_only=True, draft=cold_create, include_order_keys=True,
            )
        new_id = saved_create["change"]["created_node_id"]
        assert saved_create["display_patch"] == {
            "node": {"id": new_id, "name": "ßara", "kind": "person", "name_sort_key": "ssara"},
            "name_order_version": starting["name_order_version"],
        }
        latest = editor.graph(include_order_keys=True)
        assert latest["revision_id"] == saved_create["change"]["committed_revision_id"]
        assert saved_create["display_patch"]["node"] in latest["nodes"]
    finally:
        editor.close()


def test_converted_guest_create_connect_and_recover_the_same_operation(
    tmp_path, native_core_dsn, monkeypatch,
):
    import pytest
    from apps.live_control_server.native_graph_demo import record_operations, service as demo
    from apps.live_control_server.native_graph_demo.service import GraphCapacityCache
    from dungeonmind.infrastructure.postgres.record_source import RecordSourceCommand
    from dungeonmind.application.vnext.world_copy import copy_native_world
    from graph_memory.vnext.domain_runtime import GM_LABEL
    from dungeonmind.infrastructure.postgres import PostgresDatabase, PostgresNativeSourceEvidenceRepository
    from tests.test_record_statement_write import convert_lane

    db = PostgresDatabase(native_core_dsn)
    repo = PostgresNativeSourceEvidenceRepository(db)
    template = _legacy_postgres_template(repo, tmp_path / "template")
    try:
        source = template.graph()
    finally:
        template.close()
    options = dict(
        allocation_id="guest:record-edits",
        source_snapshot=(source["world_id"], source["revision_id"], datetime.now(UTC)),
        capacity_cache=GraphCapacityCache(),
    )
    copy_native_world(
        repository=repo,
        operation_id=options["allocation_id"],
        source_space_id=source["world_id"],
        source_revision_id=source["revision_id"],
        created_at=options["source_snapshot"][2],
        domain_contract=template._domain,
        semantic_profile=template._profile,
        audience_labels=[GM_LABEL],
    )
    guest = NativeGraphDemoService(repo, tmp_path / "guest", **options)
    try:
        original = guest.graph()
        convert_lane(db, original["world_id"], original["revision_id"])
        reserved_head_reads = []
        prepare_reserved = record_operations.prepare_reserved
        read_head = repo.get_head

        def observe_reserved_head(service, database, request, reservation, **kwargs):
            def count_head(space_id):
                reserved_head_reads.append(request["operation_id"])
                return read_head(space_id)

            with monkeypatch.context() as scoped:
                scoped.setattr(repo, "get_head", count_head)
                return prepare_reserved(service, database, request, reservation, **kwargs)

        monkeypatch.setattr(record_operations, "prepare_reserved", observe_reserved_head)
        operation = str(uuid.uuid4())
        class InterruptedProcess(BaseException):
            pass

        request = dict(
            kind="create_object", operation_id=operation, expected_revision_id=original["revision_id"],
            object_kind="person", name="Record Visitor",
        )
        dispatch = RecordSourceCommand.dispatch

        def interrupt_after_source(command, database, intent):
            dispatch(command, database, intent)
            raise InterruptedProcess

        with monkeypatch.context() as interrupted:
            interrupted.setattr(RecordSourceCommand, "dispatch", interrupt_after_source)
            with pytest.raises(InterruptedProcess):
                guest.prepare(request)
        prepare = guest.operation(operation)
        assert prepare["status"] == "prepared", prepare
        assert guest.operation(operation) == prepare
        assert reserved_head_reads == []

        different_draft = {**request, "name": "Different person"}
        for action in (guest.confirm, guest.operation):
            with pytest.raises(DemoError) as conflict:
                action(operation, record_receipt_only=True, draft=different_draft)
            assert (conflict.value.code, conflict.value.status) == ("operation_id_conflict", 409)
        assert repo.get_head(original["world_id"]).head_revision_id == prepare["parent_revision_id"]
        def interrupt_before_journal(*args, **kwargs):
            raise InterruptedProcess

        from worldkeeper.integrations.dungeonmind import record_commit as keeper_commit

        compile_plan = mock.Mock(wraps=keeper_commit.compile_prepared_change_to_dungeonmind)
        with monkeypatch.context() as interrupted:
            interrupted.setattr(keeper_commit, "compile_prepared_change_to_dungeonmind", compile_plan)
            interrupted.setattr(record_operations, "compile_prepared_change_to_dungeonmind", compile_plan, raising=False)
            interrupted.setattr(guest._store, "mark_operation_committed", interrupt_before_journal)
            with pytest.raises(InterruptedProcess):
                guest.confirm(operation)
        compile_plan.assert_called_once()

        def display_unavailable():
            raise DemoError("native_authority_unavailable", "Graph display is unavailable.", 503)

        with monkeypatch.context() as outage:
            outage.setattr(guest, "_read_graph", display_unavailable)
            assert guest.confirm(operation)["status"] == "unknown"
            receipt = guest.operation(operation, record_receipt_only=True, draft=request)
            assert guest.confirm(operation, record_receipt_only=True, draft=request) == receipt
        created = guest.operation(operation)
        assert created["status"] == "committed", created
        saved_id = created["created_node_id"]
        assert receipt == {
            "schema": "dmb_guest_graph_change_v1",
            "status": "committed",
            "world_id": original["world_id"],
            "operation_id": operation,
            "change": {
                "kind": "create_object",
                "expected_revision_id": original["revision_id"],
                "committed_revision_id": created["graph"]["revision_id"],
                "verified_revision_id": created["graph"]["revision_id"],
                "created_node_id": saved_id,
            },
        }
        assert saved_id in {node["id"] for node in created["graph"]["nodes"]}

        abandoned, unpublished = str(uuid.uuid4()), str(uuid.uuid4())
        with monkeypatch.context() as interrupted:
            interrupted.setattr(RecordSourceCommand, "dispatch", interrupt_before_journal)
            for unseen in (unpublished, abandoned):
                with pytest.raises(InterruptedProcess):
                    guest.prepare(dict(
                        kind="create_object", operation_id=unseen,
                        expected_revision_id=created["graph"]["revision_id"],
                        object_kind="person", name="Unpublished Visitor",
                    ))
        assert guest.operation(unpublished) == {"operation_id": unpublished, "status": "not_found"}
        assert guest._store.get_reservation(unpublished) is None
        assert reserved_head_reads == [unpublished]

        other = next(node["id"] for node in original["nodes"] if node["name"] == "Mara")
        link_id = str(uuid.uuid4())
        link_request = dict(
            kind="connect", operation_id=link_id, expected_revision_id=created["graph"]["revision_id"],
            source_id=saved_id, target_id=other, predicate="knows",
        )

        def unavailable(*args):
            raise PersistenceIntegrityError("native authority unavailable")

        with monkeypatch.context() as fault:
            fault.setattr(record_operations, "copied_link", unavailable)
            with pytest.raises(DemoError) as warm:
                guest.prepare(link_request)
            fault.setattr(guest, "_capacity_cache", None)
            fault.setattr(guest, "_read_pinned_payload", unavailable)
            with pytest.raises(DemoError) as cold:
                guest.prepare(link_request)
        assert (warm.value.code, warm.value.status, str(warm.value)) == (
            cold.value.code, cold.value.status, str(cold.value),
        ) == ("native_authority_unavailable", 503, "The native DungeonMind graph could not be read.")
        assert guest._store.get_reservation(link_id) is None

        def forbid_graph_read(*args):
            pytest.fail("record Connect exported the Graph during prepare or recovery")

        with monkeypatch.context() as capped:
            capped.setattr(guest, "_max_edges", len(created["graph"]["edges"]))
            assert guest.graph() == created["graph"]
            capped.setattr(repo, "_read_record_graph", forbid_graph_read)
            with pytest.raises(DemoError) as full:
                guest.prepare(link_request)
            assert full.value.code == "edge_limit_reached"
            assert guest._store.get_reservation(link_id) is None

        with monkeypatch.context() as scoped:
            scoped.setattr(repo, "_read_record_graph", forbid_graph_read)
            unknown_id = str(uuid.uuid4())
            with pytest.raises(DemoError) as unknown:
                guest.prepare({**link_request, "operation_id": unknown_id, "target_id": "ent:missing"})
            assert unknown.value.code == "unknown_endpoint"
            assert guest._store.get_reservation(unknown_id) is None
            with monkeypatch.context() as interrupted:
                interrupted.setattr(RecordSourceCommand, "dispatch", interrupt_after_source)
                with pytest.raises(InterruptedProcess):
                    guest.prepare(link_request)
            link = guest.operation(link_id)
            assert guest.prepare(link_request) == link
        assert link["status"] == "prepared", link

        with monkeypatch.context() as scoped:
            scoped.setattr(repo, "_read_record_graph", forbid_graph_read)
            link_receipt = guest.confirm(link_id, record_receipt_only=True, draft=link_request)
            assert guest.operation(link_id, record_receipt_only=True, draft=link_request) == link_receipt

        read = repo._read_record_graph
        exports = []

        def observe(space, revision):
            exports.append((space, revision))
            return read(space, revision)

        with monkeypatch.context() as traced:
            traced.setattr(repo, "_read_record_graph", observe)
            linked = guest.confirm(link_id)
        assert exports == [(original["world_id"], linked["graph"]["revision_id"])]
        assert linked["status"] == "committed", linked
        assert guest.operation(abandoned)["code"] == "stale_revision"
        assert reserved_head_reads == [unpublished, abandoned]
        assert repo.get_head(original["world_id"]).head_revision_id == linked["graph"]["revision_id"]
        edge = next(edge for edge in linked["graph"]["edges"]
                    if edge["source_id"] == saved_id and edge["target_id"] == other)
        assert link_receipt == {
            "schema": "dmb_guest_graph_change_v1",
            "status": "committed",
            "world_id": original["world_id"],
            "operation_id": link_id,
            "change": {
                "kind": "connect",
                "expected_revision_id": created["graph"]["revision_id"],
                "committed_revision_id": linked["graph"]["revision_id"],
                "verified_revision_id": linked["graph"]["revision_id"],
                "assertion_id": edge["id"],
            },
            "display_patch": {"edge": edge},
        }
        duplicate_id = str(uuid.uuid4())
        duplicate = guest.prepare({
            **link_request, "operation_id": duplicate_id,
            "expected_revision_id": linked["graph"]["revision_id"],
        })
        assert duplicate == {
            "status": "already_exists", "message": "That directed relationship already exists.",
            "graph": linked["graph"],
        }
        assert guest._store.get_reservation(duplicate_id) is None
    finally:
        guest.close()

    _forbid_guest_genesis_payload(repo, options["allocation_id"], monkeypatch)
    reopened = NativeGraphDemoService(repo, tmp_path / "guest", **options)
    try:
        assert reopened.confirm(operation)["created_node_id"] == saved_id
        assert reopened.operation(link_id) == linked
        with monkeypatch.context() as unscoped:
            unscoped.setattr(demo, "read_record_evidence_excerpts_if_active", lambda *args, **kwargs: None)
            authored_sources = reopened.node_sources(saved_id)
        assert authored_sources["sources"]

        def forbid_body(*args, **kwargs):
            pytest.fail("record-backed guest excerpts must not request full source bodies")

        monkeypatch.setattr(demo, "open_admitted_native_text", forbid_body)
        assert reopened.node_sources(saved_id) == authored_sources
        assert repo.get_head(source["world_id"]).head_revision_id == source["revision_id"]
        with db.transaction() as conn:
            assert conn.execute(
                """SELECT bool_and(record_backed AND graph_payload IS NULL) AS complete
                   FROM dungeonmind.knowledge_revisions WHERE space_id=%s""",
                (original["world_id"],),
            ).fetchone()["complete"]
    finally:
        reopened.close()


def test_conversion_after_an_interrupted_legacy_guest_source(tmp_path, native_core_dsn, monkeypatch):
    import pytest
    from dungeonmind.application.vnext.world_copy import copy_native_world
    from graph_memory.vnext.domain_runtime import GM_LABEL
    from dungeonmind.infrastructure.postgres import PostgresDatabase, PostgresNativeSourceEvidenceRepository
    from tests.test_record_statement_write import convert_lane

    db = PostgresDatabase(native_core_dsn)
    repo = PostgresNativeSourceEvidenceRepository(db)
    template = _legacy_postgres_template(repo, tmp_path / "template")
    try:
        source = template.graph()
    finally:
        template.close()
    options = dict(
        allocation_id="guest:already-admitted",
        source_snapshot=(source["world_id"], source["revision_id"], datetime.now(UTC)),
    )
    copy_native_world(
        repository=repo,
        operation_id=options["allocation_id"],
        source_space_id=source["world_id"],
        source_revision_id=source["revision_id"],
        created_at=options["source_snapshot"][2],
        domain_contract=template._domain,
        semantic_profile=template._profile,
        audience_labels=[GM_LABEL],
    )
    guest = NativeGraphDemoService(repo, tmp_path / "guest", **options)
    try:
        original = guest.graph()
        operation = str(uuid.uuid4())

        class InterruptedProcess(BaseException):
            pass

        def interrupt_before_journal(*args, **kwargs):
            raise InterruptedProcess

        with monkeypatch.context() as interrupted:
            interrupted.setattr(guest._store, "promote_reservation", interrupt_before_journal)
            with pytest.raises(InterruptedProcess):
                guest.prepare(dict(
                    kind="create_object", operation_id=operation,
                    expected_revision_id=original["revision_id"],
                    object_kind="person", name="Legacy Pending Visitor",
                ))
        head = repo.get_head(original["world_id"]).head_revision_id
        assert head != original["revision_id"]
        convert_lane(db, original["world_id"], head)
        replay = guest.operation(operation)
        assert replay["status"] == "rejected" and replay["code"] == "stale_revision"
        assert "converted after source admission" in replay["error"]
        assert repo.get_head(original["world_id"]).head_revision_id == head
    finally:
        guest.close()


def test_postgres_demo_seed_reopens_as_record_storage(tmp_path, record_core_dsn, monkeypatch):
    import pytest
    from worldkeeper.integrations.dungeonmind.runtime import DungeonMindWorldKeeperRuntime
    from dungeonmind.infrastructure.postgres import PostgresDatabase, PostgresNativeSourceEvidenceRepository

    db = PostgresDatabase(record_core_dsn)
    repo = PostgresNativeSourceEvidenceRepository(db)
    source = NativeGraphDemoService(repo, tmp_path / "record-demo")

    class InterruptedProcess(BaseException):
        pass

    def interrupt_before_dispatch(*args, **kwargs):
        raise InterruptedProcess

    try:
        with monkeypatch.context() as interrupted:
            interrupted.setattr(DungeonMindWorldKeeperRuntime, "commit_prepared_change", interrupt_before_dispatch)
            with pytest.raises(InterruptedProcess):
                source.graph()
    finally:
        source.close()
    with db.transaction() as conn:
        assert conn.execute(
            "SELECT count(*) AS n FROM dungeonmind.knowledge_revisions"
        ).fetchone()["n"] == 2

    source = NativeGraphDemoService(repo, tmp_path / "record-demo")
    try:
        first = source.graph()
        mara = next(node["id"] for node in first["nodes"] if node["name"] == "Mara")
        citations = source.node_sources(mara)
        assert citations["sources"]
    finally:
        source.close()
    reopened = NativeGraphDemoService(repo, tmp_path / "record-demo")
    try:
        assert reopened.graph() == first
        assert reopened.node_sources(mara) == citations
    finally:
        reopened.close()
    with db.transaction() as conn:
        assert conn.execute(
            """SELECT count(*) AS n, bool_and(record_backed AND graph_payload IS NULL) AS records
               FROM dungeonmind.knowledge_revisions WHERE space_id=%s""",
            (first["world_id"],),
        ).fetchone() == dict(n=3, records=True)
        assert not conn.execute(
            "SELECT 1 FROM dungeonmind.knowledge_native_read_artifacts WHERE space_id=%s", (first["world_id"],),
        ).fetchone()
