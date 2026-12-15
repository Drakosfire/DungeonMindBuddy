from types import SimpleNamespace
from unittest import TestCase
from .probes import walk_counts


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
        from .probes import term_probe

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
        from .probes import vectors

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
