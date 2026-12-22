"""B09 case identity and disjoint denominators. No model or test dispatch."""

from collections import Counter
from hashlib import sha256
from pathlib import Path
from subprocess import check_output

from .inventory import HISTORY, index, require

PRODUCT = "674202bd304d548134841920d44e0b625ca7c412"
WORLD = "tests/test_plan_jev_harness.py::test_world_discussion_without_work"
GRAPH = "tests/test_graph_worker_loss.py::test_kill_after_graph_commit"
PINS = {
    WORLD.split("::")[
        0
    ]: "8010d114badde9134b9359d1ab4954325688f39f9bc48070cfeeb8bc29387c10",
    GRAPH.split("::")[
        0
    ]: "916bfb5174d840a7db89da8edf464f359fbcbf168f4dac701496da4b80817284",
    "tests/turn_worker_loss.py": "30884144decb7ef036fe2d7f96078eb0b8e5a2d6aca8adfa4e2b2382b3d98676",
    "apps/pi-worker/dist/worker.mjs": "77ffb980388149eff00b730d914dacd824cbbb393c7a461eb3354a0f4b2f160d",
}
VARIANTS = """pi_terminal_loss kill_retrieval kill_writer kill_handoff kill_commit
empty_accept_offer empty_prep_accept empty_run_accept graph reclaim abandon resume_opening
resume_claim lost_authorization offer accept_offer prep_repeat prep_offer run_offer run_owner
prep_accept prep_compare prep_stale prep_revoke run_accept run_compare run_stale run_revoke
quoted_offer discover_offer title_offer revoke_offer source note reordered unavailable direct
clarify opening replace_selection section branch""".split()
GRAPH_CASES = ("atomic-False", "connect-False", "connect-True", "add-False")
FAULTS = ("kill_retrieval", "kill_writer", "kill_handoff", "kill_commit")


def history():
    controls = index("controls")
    return {
        arm: controls[WORLD.replace("::", "#") + "/" + arm] for arm in ("build", "plan")
    } | {"graph": controls[GRAPH.replace("::", "#")]}


def verify_checkout():
    def git(*args):
        return check_output(["git", *args])

    require(
        git("rev-parse", "HEAD").decode().strip() == PRODUCT
        and not git("status", "--porcelain", "--untracked-files=all"),
        "B09 checkout drift",
    )
    for path, digest in PINS.items():
        require(
            sha256(Path(path).read_bytes()).hexdigest() == digest,
            "B09 file drift " + path,
        )
    for group in history().values():
        require(
            sha256(git("show", HISTORY + ":" + group["source"])).hexdigest()
            == group["sha256"],
            "B09 historical drift",
        )
    helper = "tests/turn_worker_loss.py"
    require(
        sha256(git("show", HISTORY + ":" + helper)).hexdigest() == PINS[helper],
        "B09 changed fault helper",
    )


def schedule():
    controls = history()
    require(
        controls["graph"]["ids"] == ["commit-before-ack"], "B09 original graph control"
    )
    cases = []
    for evidence in VARIANTS:
        for arm in ("build", "plan"):
            old = evidence in controls[arm]["ids"]
            cases.append(
                dict(
                    node=f"{WORLD}[{evidence}-{arm}]",
                    surface=arm,
                    variant=evidence,
                    series=arm + ("-original" if old else "-extension"),
                    followup=evidence in FAULTS,
                )
            )
    for key in GRAPH_CASES:
        cases.append(
            dict(
                node=f"{GRAPH}[{key}]",
                surface="build" if key in ("atomic-False", "connect-True") else "plan",
                variant=key,
                series="graph-original" if key == "atomic-False" else "graph-extension",
                followup=True,
            )
        )
    require(
        len({c["node"] for c in cases}) == 88
        and Counter(c["series"] for c in cases)
        == {
            "build-original": 20,
            "plan-original": 20,
            "graph-original": 1,
            "build-extension": 22,
            "plan-extension": 22,
            "graph-extension": 3,
        },
        "B09 denominators",
    )
    return cases


def check_collection(nodes):
    cases = schedule()
    require(list(nodes) == [c["node"] for c in cases], "B09 collection drift")
    return cases


def world_loss(stage, events, outcome):
    """Evaluate first attempt independently of success on a subsequent Send."""
    require("kill_" + stage in FAULTS, "B09 unknown loss")
    counts = Counter(events)
    expected = "unconfirmed" if stage in ("retrieval", "writer") else "completed"
    return (
        counts["opening"] == counts["query"] == counts["retrieval"] == 1
        and counts["selection"] == counts["writer"] == int(stage != "retrieval")
        and counts["handoff"] == int(stage != "retrieval")
        and counts["commit"] == int(stage == "commit")
        and events.index("query") < events.index("retrieval")
        and events.index("opening") < events.index("retrieval")
        and (
            stage == "retrieval"
            or events.index("retrieval")
            < events.index("selection")
            < events.index("handoff")
            < events.index("writer")
        )
        and (stage != "commit" or events.index("writer") < events.index("commit"))
        and set(counts)
        <= {"opening", "query", "retrieval", "selection", "writer", "handoff", "commit"}
        and type(outcome["attempt"]) is int
        and outcome["attempt"] == 1
        and outcome["status"] == expected
        and (
            isinstance(outcome["assistant_text"], str)
            and bool(outcome["assistant_text"].strip())
            if expected == "completed"
            else outcome["assistant_text"] is None
        )
    )
