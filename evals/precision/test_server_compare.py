from unittest import TestCase

from .server_compare import compare, physical, resolve, totals


class Comparison(TestCase):
    def test_page_identity(self):
        unit = dict(id="x", pages=[1, 2], section="S", content="words")
        _, index = physical({"x": unit})
        hit = dict(page="1, 2", section="S", text="words")
        self.assertEqual(resolve([hit], index, []), ["x"])
        with self.assertRaises(ValueError):
            resolve([dict(hit, page="1")], index, [])
        _, index = physical({"x": unit, "y": dict(unit, id="y")})
        rejected = []
        self.assertEqual(resolve([dict(hit, id="digest")], index, rejected), [])
        self.assertEqual(rejected, ["digest"])

    def test_flags_and_intake(self):
        q = dict(id="q", question="Q?")
        grade = {"q": dict(question="Q?", groups=[[["a", "b"], ["c"]], [["d"]]])}
        ref = dict(id="q", ids=["c"])
        rows = compare([q], grade, [ref], [["a", "d"]])
        result = totals(list(rows.values()))
        self.assertEqual((result["server_only"], result["reviewed_only"]), (1, 1))
        self.assertFalse(rows["q"]["blocked"])
        self.assertTrue(compare([q], grade, [ref], [None])["q"]["blocked"])
        with self.assertRaises(ValueError):
            compare([q], grade, [dict(ref, id="other")], [[]])
