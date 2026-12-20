from unittest import TestCase
from .binding_audit import Context, join, inspect_ledger


class BindingAudit(TestCase):
    def setUp(self):
        self.data = dict(
            owners={"p": ["a"], "q": ["b"], "r": ["c"]},
            supports={"a": ["p"], "b": ["q"], "c": ["r"]},
            source=dict(claims=[dict(node=dict(id=k, claim="text")) for k in "abc"]),
        )
        self.records = {
            k: dict(
                subject="same",
                scope=s,
                binding=True,
                rejection=None,
                timing="",
                exceptions="",
                conditions="",
                references="",
                object="",
            )
            for k, s in zip("abc", ("here", "HERE", "there"))
        }
        self.row = dict(
            case="example", group="1", missing="q r", automatic_boundary="outside both"
        )

    def test_all_units_must_have_support_and_same_scope(self):
        ctx = Context(self.data, self.records)
        self.assertEqual(ctx.probe(), 1)
        self.assertIn("subject_same", ctx.inspect({"a"}, "q"))
        self.assertIn("subject_different", ctx.inspect({"a"}, "r"))
        stats = inspect_ledger(ctx, {"example": {"p"}}, [self.row])["all"]
        self.assertEqual(stats["bound"], 1)
        self.assertEqual(stats["subject_same"], 0)
        self.records["c"]["scope"] = ""
        self.assertIn("subject_unknown", ctx.inspect({"a"}, "r"))
        self.assertEqual(ctx.probe(), 0)
        self.assertEqual(ctx.inspect({"a"}, "other"), {"unbound"})

    def test_no_self_link_or_rejected_proposal(self):
        self.assertNotIn(
            "subject_same", Context(self.data, self.records).inspect({"a"}, "p")
        )
        self.records["a"]["rejection"] = "unbound"
        with self.assertRaises(ValueError):
            Context(self.data, self.records)

    def test_invalid_archive_join(self):
        def check(rows):
            return join(
                {"k": dict(id="example", groups=[[]])},
                [dict(id="k", ids=["p"])],
                rows,
                dict(p={}, q={}, r={}),
            )

        self.assertEqual(check([self.row]), {"example": {"p"}})
        for rows in (
            [],
            [self.row] * 2,
            [dict(self.row, missing="p")],
            [dict(self.row, missing="z")],
        ):
            with self.assertRaises(ValueError):
                check(rows)

    def test_scope_probe_requires_distinct_matching_pair(self):
        self.records["b"]["scope"] = "elsewhere"
        self.assertEqual(Context(self.data, self.records).probe(), 0)

    def test_empty_subject_preserves_field_availability(self):
        self.records["b"].update(subject="", conditions="wet")
        flags = Context(self.data, self.records).inspect({"a", "b"}, "q")
        self.assertTrue(
            {"already_supported", "explicit_scope", "has_conditions"} <= flags
        )
        self.assertNotIn("subject_same", flags)

    def test_each_owner_must_support_unit(self):
        self.data["owners"]["p"].append("b")
        with self.assertRaisesRegex(ValueError, "Mismatched owner"):
            Context(self.data, self.records)


class SupportAudit(TestCase):
    def test_trace_is_reciprocal_and_one_hop(self):
        from .support_audit import complete

        owners = {"a": ["x"], "b": ["x", "y"], "c": ["y"]}
        supports = {"x": ["a", "b"], "y": ["b", "c"]}
        self.assertEqual(complete(["a"], owners, supports), {"b": ("a", "x")})
        with self.assertRaises(ValueError):
            complete(["a", "a"], owners, supports)
        owners["b"] = ["y"]
        with self.assertRaises(ValueError):
            complete(["a"], owners, supports)

    def test_full_alternatives_only(self):
        from .support_audit import score

        groups = [[["x"], ["y"]]]
        units = {"x": {"a", "b"}, "y": {"c", "d"}}
        self.assertEqual(score(groups, units, {"a", "c"}), [False])
        self.assertEqual(score(groups, units, {"c", "d"}), [True])

    def test_no_duplicate_anchor_or_missing_claim(self):
        from .support_audit import physical_units, validate_supports

        with self.assertRaisesRegex(ValueError, "Duplicate"):
            physical_units({"a": {"refs": ["x"]}, "b": {"refs": ["x"]}})
        data = dict(
            chunks={"a": {}, "b": {}},
            owners={"a": ["x"], "b": ["x"]},
            supports={"x": ["a", "b"]},
            source=dict(claims=[]),
        )
        with self.assertRaisesRegex(ValueError, "owner"):
            validate_supports(data)
        data["source"]["claims"].append(
            dict(node=dict(id="x"), support=[dict(evidence_id=k) for k in "ab"])
        )
        validate_supports(data)
        del data["chunks"]["a"]
        with self.assertRaisesRegex(ValueError, "claim"):
            validate_supports(data)
