from types import SimpleNamespace
from unittest import TestCase
from rules_precision.probes import walk_counts


class TraversalProbe(TestCase):
    def test_requires_distinct_supported_destination_and_working_walk(self):
        worker = SimpleNamespace(
            causal={"a": {"b": 2, "c": 5, "a": 3, "missing": 2}},
            view=SimpleNamespace(objects={k: SimpleNamespace(label=k) for k in "abc"}),
            supports={k: [k] for k in "abc"},
            traverse=lambda label, seeds: (seeds + ["c"], set()),
        )
        self.assertEqual(
            walk_counts(worker), dict(typed_edges=1, mechanics_links=1, walk_probe=0)
        )
        worker.traverse = lambda label, seeds: (seeds + ["b"], set())
        self.assertEqual(walk_counts(worker)["walk_probe"], 1)
        worker.supports["b"] = []
        self.assertEqual(walk_counts(worker)["typed_edges"], 0)
        worker.causal = {}
        self.assertEqual(
            walk_counts(worker), dict(typed_edges=0, mechanics_links=0, walk_probe=0)
        )

    def test_term_must_add_evidence(self):
        from rules_precision.probes import term_probe

        graph = SimpleNamespace(
            edges={"a": {("b", "glossary term")}},
            claims={"b": {"node": {"term": "concept"}}},
            refs={"a": {"p"}, "b": {"p"}},
        )
        self.assertEqual(term_probe(graph), 0)
        graph.refs["b"] = {"q"}
        graph.follow = lambda *a, **kw: ({"p"}, [])
        self.assertEqual(term_probe(graph), 0)
        graph.follow = lambda *a, **kw: (
            {"p", "q"},
            [dict(source="a", target="b", kind="glossary term", added_ids=["q"])],
        )
        self.assertEqual(term_probe(graph), 1)

    def test_dense_rows_must_be_usable(self):
        from rules_precision.probes import vectors

        try:
            import numpy as np
        except ImportError:
            self.skipTest("requires the offline model environment")
        rows = np.ones((2, 768))
        self.assertEqual(vectors(rows, 2), 2)
        for invalid in (0, np.nan):
            rows[1] = invalid
            with self.assertRaises(ValueError):
                vectors(rows, 2)


class ReaderStartup(TestCase):
    def test_inactive_walk_and_specialized_route(self):
        from rules_precision.reader import require_ready, REQUIRED

        good = dict.fromkeys(REQUIRED, 1)
        require_ready(good)
        for key in REQUIRED:
            for value in (0, -1, True, None):
                with self.assertRaisesRegex(ValueError, key):
                    require_ready(dict(good, **{key: value}))

    def test_read_only_inventory_rejects_index_or_model_drift(self):
        import hashlib
        from pathlib import Path
        import tempfile
        from rules_precision.reader import digest, verify

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            pins = {}
            for name in (
                "inputs.json",
                "passage-vectors.npy",
                "claim-vectors-de2ab44.npy",
            ):
                (root / name).write_bytes(b"data")
                pins[name] = digest(root / name)
            inventory = ""
            for name in ("ettin", "mpnet"):
                (root / name).mkdir()
                path = root / name / "config.json"
                path.write_bytes(b"{}")
                inventory += f"{name}/config.json {digest(path)}\n"
            models = hashlib.sha256(inventory.encode()).hexdigest()
            verify(root, pins, models)
            with self.assertRaisesRegex(ValueError, "snapshot"):
                verify(root, {}, models)
            path.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "inventory"):
                verify(root, pins, models)

    def test_worker_refuses_inherited_snapshot_or_late_hash_seed(self):
        from pathlib import Path
        import sys
        from unittest.mock import patch
        from rules_precision import reader

        with patch.dict(sys.modules, {"rules_precision.snapshot": object()}):
            with self.assertRaisesRegex(RuntimeError, "fresh process"):
                reader.open_reviewed(Path("."), {}, "")
        with patch.dict(reader.os.environ, {"PYTHONHASHSEED": "0"}), patch.object(
            reader.sys, "flags", type("Flags", (), {"hash_randomization": 1})
        ):
            with self.assertRaisesRegex(RuntimeError, "PYTHONHASHSEED"):
                reader.open_reviewed(Path("."), {}, "")

    def test_mixed_diagnostic_never_loads_unpinned_search_vectors(self):
        from rules_precision.reader import select_reviewed

        data = dict(source={}, chunks={}, objects={}, supports={}, owners={}, adjacent={})
        for key in ("search_claims", "walk_source", "index_fields", "source_only"):
            with self.assertRaisesRegex(ValueError, "snapshot fields"):
                select_reviewed(dict(data, **{key: []}))
        select_reviewed(data)
        self.assertTrue(data["without_srd_routes"])


class Restart(TestCase):
    def test_only_remove_dead_socket(self):
        from pathlib import Path
        import socket
        import tempfile
        from rules_precision.hosted_worker import clear_stale

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "precision.sock"
            clear_stale(path)
            with socket.socket(socket.AF_UNIX) as listener:
                listener.bind(str(path))
                listener.listen()
                with self.assertRaises(RuntimeError):
                    clear_stale(path)
            clear_stale(path)
            self.assertFalse(path.exists())
            path.touch()
            with self.assertRaises(ValueError):
                clear_stale(path)
            self.assertTrue(path.is_file())
