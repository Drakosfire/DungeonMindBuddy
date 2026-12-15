from unittest import TestCase
from .comparison import profile
from .fields import field_routes, indexed_probe
from .srd_dependency_index import DependencyIndex


class FieldTests(TestCase):
    def test_profiles_change_only_declared_dependencies(self):
        for arm, prior in [("I", "E"), ("J", "H"), ("K", "H")]:
            before, after = profile(prior), profile(arm)
            self.assertEqual(
                [k for k in before if before[k] != after[k]], ["dependencies"]
            )

    def test_source_only_direction_and_abstention(self):
        def edge(a, b, role):
            return dict(
                edge=dict(predicate="uses_concept", subject=a, object=b, role=role)
            )

        source = dict(
            relations=[
                edge("a", "b", "object"),
                edge("b", "c", "references"),
                edge("c", "a", "object"),
                edge("c", "b", "object"),
                edge("a", "d", "references"),
                edge("b", "a", "other"),
            ]
        )
        routes = field_routes(source, dict(a=["p"], b=["q"], c=["r"], d=["p"]))
        self.assertEqual(routes, {"a": {"b": "object"}, "b": {"c": "references"}})
        source["claims"] = [
            dict(node=dict(id=i, claim=i), support=[dict(evidence_id=k)])
            for i, k in zip("abc", "pqr")
        ]
        index = DependencyIndex(
            source, {k: dict(section="", unit_type="") for k in "pqr"}
        )
        self.assertEqual(indexed_probe(index, routes), 0)
        index.index_fields(routes)
        self.assertEqual(indexed_probe(index, routes), 1)
        packet, trace = index.follow("anything", {"p"})
        self.assertEqual(packet, set("pqr"))
        self.assertEqual([t["depth"] for t in trace], [1, 2])
        self.assertEqual(index.follow("anything", {"r"}), ({"r"}, []))
