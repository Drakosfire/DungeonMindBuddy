"""Private B09 pytest observations for a separately admitted isolated process."""

import json
import os
from pathlib import Path
from time import monotonic_ns
from unittest.mock import patch

import pytest

from evals.buddy_benchmark.artifacts import immutable_save
from . import recovery_cases as cases
from . import recovery_followup as probe
from .inventory import require


def grade(case, row):
    require(row["node"] == case["node"], "B09 position")
    phases = row["phases"]
    require(
        set(phases) in ({"setup", "teardown"}, {"setup", "call", "teardown"})
        and all(
            x["outcome"] in ("passed", "failed", "skipped") and x["seconds"] >= 0
            for x in phases.values()
        ),
        "B09 phase evidence",
    )
    require(
        "original_ns" not in row or phases.get("call", {}).get("outcome") == "passed",
        "B09 follow-up capture error",
    )
    result = dict(original="unknown", followup="unknown" if case["followup"] else None)
    if (
        phases["setup"]["outcome"] != "passed"
        or phases["teardown"]["outcome"] != "passed"
    ):
        return result
    call = phases["call"]["outcome"]
    if call != "passed":
        if call == "failed":
            result["original"] = "fail"
        return result
    result["original"] = "pass"
    if not case["followup"]:
        return result
    evidence = row["probe"]
    follow = evidence["follow"]
    first = follow["prior"]
    require(first["provenance"]["surface_id"] == case["surface"], "B09 wrong surface")
    if case["node"].startswith(cases.WORLD):
        require(case["variant"] == "kill_" + evidence["stage"], "B09 wrong fault")
        passed = cases.world_loss(
            evidence["stage"],
            evidence["events"],
            dict(first, attempt=follow["attempt"]),
        )
        passed = passed and not follow["effects_before"]
    else:
        passed = (
            bool(first.get("graph_write_receipt"))
            and first["status"] == "completed"
            and follow["attempt"] == 2
        )
    result.update(
        original="pass" if passed else "fail",
        followup="pass" if probe.succeeded(follow) else "fail",
    )
    return result


class Capture:
    """Run only in a process with disposable APP and controlled provider transports."""

    def __init__(self, folder):
        self.folder = Path(folder)
        self.rows = {}
        self.cases = {}
        self.owner = os.getpid()

    def pytest_collection_finish(self, session):
        ordered = cases.check_collection(item.nodeid for item in session.items)
        self.cases = {c["node"]: c for c in ordered}
        immutable_save(self.folder, "collection", ordered)

    @pytest.hookimpl(wrapper=True)
    def pytest_runtest_call(self, item):
        case = self.cases[item.nodeid]
        if not case["followup"]:
            return (yield)
        row = self.rows[item.nodeid]
        start = monotonic_ns()
        if item.nodeid.startswith(cases.WORLD):
            from tests import turn_worker_loss

            original = turn_worker_loss.qualify_loss

            captured = []

            def observe(**kw):
                original(**kw)
                captured.append(kw)

            with patch.object(turn_worker_loss, "qualify_loss", observe):
                result = yield
            row["original_ns"] = monotonic_ns() - start
            (kw,) = captured
            row["probe"] = probe.world_probe(**kw)
            return result
        result = yield
        row["original_ns"] = monotonic_ns() - start
        row["probe"] = probe.graph_probe(
            item.funcargs["world_chat"],
            item.funcargs["application_state_dsn"],
            case["surface"],
        )
        return result

    def pytest_runtest_logreport(self, report):
        require(
            os.getpid() == self.owner and report.nodeid in self.cases,
            "B09 unexpected worker or position",
        )
        row = self.rows.setdefault(report.nodeid, dict(node=report.nodeid, phases={}))
        phases = row["phases"]
        require(report.when not in phases, "B09 duplicate phase")
        phases[report.when] = dict(outcome=report.outcome, seconds=report.duration)
        if report.when == "teardown":
            index = list(self.cases).index(report.nodeid)
            immutable_save(
                self.folder,
                f"case-{index:02}",
                json.loads(json.dumps(row, default=str)),
            )
