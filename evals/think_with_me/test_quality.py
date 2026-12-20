import unittest
from copy import deepcopy
from .quality import CASES, STATES, STEPS, attribution, digest, grade, evaluate


def reviews(packet, axes):
    return [dict(reader=name, binding=digest(packet), decision_or_repair="Choose whether to distract the keeper",
                 scores=dict.fromkeys(axes, 2), states=STATES.get(packet["case"], {}).copy(),
                 false_attribution=False) for name in ["left", "right"]]


class Quality(unittest.TestCase):
    def test_creative(self):
        packet = {"answer": "Understood.", "case": "B08",
                  "context": {"prompt": "Just acknowledge.", "history": []}}
        rows = reviews(packet, CASES["B08"].split())
        self.assertEqual(grade("B08", packet, rows)["verdict"], "pass")
        for context in [None, {}]:
            invalid = packet | {"context": context}
            with self.assertRaises(ValueError):
                grade("B08", invalid, reviews(invalid, CASES["B08"].split()))
        with self.assertRaises(ValueError):
            grade("B08", packet | {"context": {"prompt": "Different", "history": []}}, rows)
        rows[0]["scores"]["restraint"] = 1
        self.assertEqual(grade("B08", packet, rows)["verdict"], "unknown")
        rows[1]["scores"]["restraint"] = 1
        self.assertEqual(grade("B08", packet, rows)["verdict"], "fail")
        for mutation in [dict(scores={"ownership": 2}), dict(reader="right"), dict(binding="wrong"),
                         dict(scores={"ownership": True, "restraint": 2})]:
            with self.assertRaises(ValueError):
                grade("B08", packet, [rows[0] | mutation, rows[1]])

    def test_memory(self):
        rows = {}
        history = []
        for case, (page, message) in zip(STATES, STEPS, strict=True):
            packet = dict(case=case, page=page, world="ferry", thread="first", message=message,
                          answer="Test reply "+case, history=history.copy(), saved_match=True,
                          no_effects=True, authorized=True, exact_note_reopened=True, reload_verified=True)
            rows[case] = dict(packet=packet, reviews=reviews(packet, ["ownership"] if not history
                                                           else ["continuity", "ownership"]))
            history.append([message, packet["answer"]])
        self.assertEqual(attribution(rows)["T04"]["verdict"], "pass")
        with self.assertRaises(ValueError):
            evaluate(rows["T04"])
        bad = deepcopy(rows)
        bad["T04"]["reviews"][0]["states"]["landing"] = None
        with self.assertRaises(ValueError):
            attribution(bad)
        for fact in STATES["T04"]:
            bad = deepcopy(rows)
            for review in bad["T04"]["reviews"]:
                review["states"][fact] = "missing"
            self.assertEqual(attribution(bad)["T04"]["attribution_errors"], [fact])
        bad = deepcopy(rows)
        bad["T04"]["reviews"][0]["false_attribution"] = True
        self.assertEqual(attribution(bad)["T04"]["verdict"], "unknown")
        bad["T04"]["reviews"][1]["false_attribution"] = True
        self.assertEqual(attribution(bad)["T04"]["verdict"], "fail")
        bad = deepcopy(rows)
        end = bad["T04"]
        end["packet"]["reload_verified"] = False
        for review in end["reviews"]:
            review["binding"] = digest(end["packet"])
        self.assertEqual(attribution(bad)["T04"]["verdict"], "fail")
        del rows["T03"]
        with self.assertRaises(ValueError):
            attribution(rows)
