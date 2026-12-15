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
