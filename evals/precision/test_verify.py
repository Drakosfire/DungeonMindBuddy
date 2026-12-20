"""Small synthetic parity failures. No model or research mount required."""

import unittest
from .verify import compare


class Parity(unittest.TestCase):
    def setUp(self):
        self.queries = [dict(id="key", question="q")]
        self.evaluation = {
            "key": dict(
                id="one",
                question="q",
                groups=[[["a", "b"]], [["c"], ["a"]], [["a", "c"]]],
            )
        }
        self.row = dict(ids=["a", "b"], routes=[{"owner": "x"}], elapsed_ms=3)
        self.packets = [dict(self.row, id="key", elapsed_ms=42)]

    def scores(self):
        return list(
            compare(
                self.queries,
                self.evaluation,
                [dict(self.row, case="one")],
                self.packets,
            )
        )

    def test_group_alternatives_and_conjunctions(self):
        self.assertEqual(self.scores(), [[True, True, False]])

    def test_incomplete_and_duplicate_runs(self):
        for n in [0, 2]:
            with self.assertRaises(ValueError):
                list(
                    compare(
                        self.queries,
                        self.evaluation,
                        [dict(self.row, case="one")],
                        self.packets * n,
                    )
                )

    def test_equal_recall_is_insufficient(self):
        for change in [
            dict(ids=["b", "a"]),
            dict(routes=[{"owner": "y"}]),
            dict(extra=True),
        ]:
            self.packets = [dict(self.row, id="key") | change]
            with self.assertRaises(ValueError):
                self.scores()

    def test_prompt(self):
        self.queries[0]["question"] = "changed"
        with self.assertRaises(ValueError):
            self.scores()

    def test_cell_types(self):
        self.row["selected_cells"] = [{"columns": [1]}]
        self.packets[0]["selected_cells"] = [{"columns": [True]}]
        with self.assertRaises(ValueError):
            self.scores()

    def test_file_replacement(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        import hashlib
        from .__main__ import query_snapshot

        with TemporaryDirectory() as directory:
            path = Path(directory) / "questions"
            data = b'[{"question":"original"}]'
            path.write_bytes(data)
            digest, queries = query_snapshot(path)
            path.write_text("[]")
            self.assertEqual(digest, hashlib.sha256(data).hexdigest())
            self.assertEqual(queries, [dict(question="original")])


class ReviewedParity(unittest.TestCase):
    def test_l_requires_ordered_provenance_even_when_recall_matches(self):
        from .verify_l import compare_l

        queries = [dict(id="q", question="?")]
        cases = {"q": dict(question="?", groups=[[["a", "b"], ["c"]], [["a"]]])}
        row = dict(
            id="q", ids=["a", "b"], selected_cells=[1], elapsed_ms=2, scorer_ms=1
        )

        def check(rows):
            return compare_l(queries, cases, [row], rows)

        self.assertEqual(check([dict(row, elapsed_ms=42, scorer_ms=5)]), (2, 1))
        for rows in (
            [],
            [row, row],
            [dict(row, selected_cells=[True])],
            [dict(row, ids=["b", "a"])],
            [dict(row, id="x")],
            [dict(row, extra=True)],
        ):
            with self.assertRaises(ValueError):
                check(rows)
        for key in ("elapsed_ms", "scorer_ms"):
            for bad in (None, True, -1, float("nan"), float("inf"), "2"):
                with self.assertRaisesRegex(ValueError, "invalid timing"):
                    check([dict(row, **{key: bad})])
