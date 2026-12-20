"""Source-only boundaries for saved automatic substitutions."""

import unittest
from .adapter import passages, project
from .comparison import profile, PROFILE
from rules_precision.table_grid import grid


class Adapter(unittest.TestCase):
    def setUp(self):
        self.chunks, self.units = passages(
            {"k": dict(text="A", refs=["r"], heading="First", page=2)}, {}
        )
        self.citation = dict(key="r", physical=2, source=dict(version="v"))
        self.row = dict(
            subject="A",
            object="B",
            references="",
            binding=dict(citations=[self.citation]),
            rejection=False,
        )
        self.records = {"a": self.row, "b": dict(self.row, subject=" b ", object="")}
        self.index = {"a": ["A", ["k"]], "b": ["B", ["k"]]}

    def build(self):
        return project(
            self.chunks,
            self.units,
            self.records,
            {"a": ["r"], "b": ["r"]},
            self.index,
            "v",
            True,
        )

    def test_boundaries(self):
        for field, value in [
            ("physical", 1),
            ("source", dict(version="other")),
            ("key", "unknown"),
        ]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.row["binding"] = dict(citations=[self.citation | {field: value}])
                self.build()

    def test_order(self):
        self.index = dict(reversed(self.index.items()))
        with self.assertRaises(ValueError):
            self.build()

    def test_owner_and_edge(self):
        result = self.build()
        self.assertEqual(result["owners"]["k"], ["a", "b"])
        self.assertEqual(
            result["source"]["relations"],
            [
                dict(
                    edge=dict(
                        subject="a", object="b", predicate="uses_concept", role="object"
                    )
                )
            ],
        )
        self.assertEqual(result["source"]["claims"][0]["node"]["term"], "a")
        self.assertEqual(
            result["source"]["claims"][0]["support"],
            [dict(evidence_id="k", pdf_page=2)],
        )

    def test_grid(self):
        cell = dict(
            text="A & B",
            column_header=True,
            row_header=False,
            row_span=1,
            col_span=2,
            start_row_offset_idx=0,
            start_col_offset_idx=0,
        )
        chunks, _ = passages(
            {"t": dict(text="", refs=["table::0"], heading="Cost", page=3)},
            {"table": {"cells": [cell]}},
        )
        text = chunks["t"]["content"]
        self.assertIn('colspan="2"', text)
        self.assertIn("A &amp; B", text)
        self.assertTrue(grid(text))

    def test_admission(self):
        self.assertEqual(profile("B"), PROFILE)
        self.assertEqual(len({tuple(profile(a).items()) for a in "BCDEFGH"}), 7)
        with self.assertRaises(ValueError):
            profile("")

    def test_control_order(self):
        from .verify import require_parent

        summary = dict(count=113, writer_calls=0, arm="A")
        require_parent(summary, "B")
        for arm in "CDEFGH":
            with self.assertRaises(ValueError):
                require_parent(summary, arm)
            require_parent(summary | dict(arm="B"), arm)

    def test_colliding_terms(self):
        from rules_precision.srd_dependency_index import DependencyIndex

        def links(count):
            claims = [
                dict(
                    node=dict(
                        id=str(i),
                        term="Foo-Bar" if i % 2 else "Foo Bar",
                        claim="target",
                    ),
                    support=[],
                )
                for i in range(count)
            ]
            claims.append(dict(node=dict(id="start", claim="See Foo Bar"), support=[]))
            return DependencyIndex(dict(claims=claims, relations=[]), {}).edges["start"]

        self.assertEqual(len(links(6)), 6)
        self.assertFalse(links(7))
