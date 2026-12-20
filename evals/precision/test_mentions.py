from unittest import TestCase

from .mentions import construct, extend


class Mentions(TestCase):
    def test_bound_literal_direction(self):
        source = dict(
            chunks={
                k: dict(section=v)
                for k, v in enumerate(
                    [
                        "Origin",
                        "Dark",
                        "Dark Vision",
                        "Air",
                        "air",
                        "Slow",
                        "Fly",
                        "Jump",
                    ]
                )
            },
            owners={0: ["a"]},
        )
        records = {
            "a": dict(
                rejection=False,
                binding=dict(citations=[dict(key="ref", physical=9)]),
                conditions="darkness or DARK Vision",
                exceptions="Air or slow",
                timing="Fly",
                scope="Jump",
            )
        }
        passages = {
            0: dict(text="Dark Vision, Slow, Air, Jumping", page=9, refs=["ref"])
        }
        links, probes = construct(source, records, passages)
        self.assertEqual(probes["condition_links"], 1)
        self.assertEqual(probes["exception_links"], 1)
        self.assertEqual(set(links[0]), {2, 5})
        self.assertEqual(extend([2], links), {})
        links[2] = {3: ("b", "scope", "air")}
        self.assertEqual(extend([0], links)[5], (0, "a", "exceptions", "slow"))
        self.assertNotIn(3, extend([0], links))
        self.assertNotIn(5, extend([0, 5], links))
        passages[0]["page"] = 8
        with self.assertRaises(ValueError):
            construct(source, records, passages)

    def test_bracketed_heading_blocks_shorter_prefix(self):
        chunks = {
            k: dict(section=s)
            for k, s in enumerate(["Origin", "Attack", "Attack [Action]"])
        }
        record = dict(
            rejection=False,
            binding=dict(citations=[dict(key="ref", physical=9)]),
            conditions="Attack [Action]",
            exceptions="",
            timing="",
            scope="",
        )
        source = dict(chunks=chunks, owners={0: ["a"]})
        passages = {0: dict(text="Attack [Action]", page=9, refs=["ref"])}
        links, _ = construct(source, {"a": record}, passages)
        self.assertEqual(set(links[0]), {2})
        chunks[3] = dict(section="Attack [Action]")
        links, _ = construct(source, {"a": record}, passages)
        self.assertFalse(links)
