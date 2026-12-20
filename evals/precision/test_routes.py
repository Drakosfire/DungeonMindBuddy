"""The ablation must keep reviewed walks and change only the specified routes."""

from types import SimpleNamespace
from unittest import TestCase

from rules_precision.probes import reviewed_counts
from .score_routes import paired


class ReviewedRoutes(TestCase):
    def test_constructed_worker(self):
        core = SimpleNamespace(bundle={}, named={}, classes=set())
        condition = SimpleNamespace(entails={1}, consequences={2}, follow=lambda: None)
        concepts = SimpleNamespace(rules={1}, aliases={2}, follow=lambda: None)
        families = SimpleNamespace(families={1}, follow=lambda: None)
        routes = dict(shared_concept=concepts.follow, rule_family=families.follow)

        def counts():
            return reviewed_counts(core, routes, condition, concepts, families)

        self.assertEqual(
            counts(), dict(reviewed_routes_retained=1, srd_routes_excluded=1)
        )
        core.classes.add("class")
        self.assertFalse(counts()["srd_routes_excluded"])
        core.classes.clear()
        core.named["record"] = ["id"]
        self.assertFalse(counts()["srd_routes_excluded"])
        core.named.clear()
        routes["glossary"] = lambda: None
        self.assertFalse(counts()["srd_routes_excluded"])
        del routes["glossary"]
        core.bundle["source_only"] = True
        self.assertFalse(counts()["reviewed_routes_retained"])
        core.bundle.clear()
        condition.entails.clear()
        self.assertFalse(counts()["reviewed_routes_retained"])

    def test_packet_alignment_and_upstream_boundary(self):
        query = dict(id="a", question="q")
        case = dict(question="q", groups=[[["x", "y"]], [["x"], ["z"]]])
        b = dict(id="a", ids=["x", "y"], shortlist=["z"], picked=["z"])
        arm = dict(
            b,
            ids=["z"],
            routes=[],
            structured_additions=dict(shared_concept={}, rule_family={}),
        )

        def grade(rows):
            return list(paired([query], {"a": case}, [b], rows))

        self.assertEqual(
            grade([arm]), [dict(id="a", before=[True, True], after=[False, True])]
        )
        for rows in (
            [],
            [arm, arm],
            [dict(arm, id="b")],
            [dict(arm, picked=[])],
            [dict(arm, shortlist=[])],
            [dict(arm, structured_additions={})],
            [dict(arm, routes=[dict(source="named rule lookup")])],
        ):
            with self.assertRaises(ValueError):
                grade(rows)
