from unittest import TestCase
from .native_grid_lookup import GridLookup


class Lookup(TestCase):
    def setUp(self):
        self.native = dict(tables={}, items={})
        self.passages = {}
        for i, name in enumerate(["River", "Sea", "Lake"]):
            key = str(i)
            self.native["items"][key] = dict(page=i + 1)
            cell = dict(
                text=name + " depth",
                start_row_offset_idx=0,
                end_row_offset_idx=1,
                start_col_offset_idx=0,
                end_col_offset_idx=2,
                row_span=1,
                col_span=2,
                column_header=True,
            )
            self.native["tables"][key] = dict(source=key, cells=[cell], issues=["held"])
            self.passages[name] = dict(page=i + 1, refs=[key + "::0"], heading="")

    def test_physical_cue_without_claim(self):
        lookup = GridLookup(self.native, self.passages)
        self.assertEqual(
            lookup.lookup("River depth"),
            {"River": dict(page=1, cells=["0::0"], title=[])},
        )
        self.assertEqual(lookup.cells["0::0"], ("River", 1, (0, 1, 0, 2), True))
        self.assertEqual(lookup.lookup("unknown"), {})
        self.assertEqual(len(lookup.lookup("River sea lake depth")), 2)

    def test_wrong_page_or_cell(self):
        for patch in (dict(page=3), dict(refs=["0::2"]), dict(refs=["0::0"] * 2)):
            with self.assertRaises(ValueError):
                GridLookup(
                    self.native,
                    dict(self.passages, River=self.passages["River"] | patch),
                )
        self.native["tables"]["0"]["cells"][0]["col_span"] = 1
        with self.assertRaises(ValueError):
            GridLookup(self.native, self.passages)

    def test_header_rank_abstains_on_body_and_repeated_title(self):
        self.passages["River"]["heading"] = "River"
        lookup = GridLookup(self.native, self.passages, header_first=True)
        self.assertFalse(lookup.lookup("River"))
        self.assertFalse(lookup.lookup("depth"))
        self.assertIn("River", lookup.lookup("River depth"))
        self.native["tables"]["0"]["cells"][0]["column_header"] = False
        self.assertFalse(
            GridLookup(self.native, self.passages, header_first=True).lookup(
                "River depth"
            )
        )
