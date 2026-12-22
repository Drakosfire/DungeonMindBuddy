"""Execute the registered Adventure evaluation in a disposable local lab."""

import argparse
import asyncio
from contextlib import ExitStack
import json
import os
import socket
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

from evals.buddy_benchmark import workflow
from evals.buddy_benchmark.artifacts import immutable_save, row_inventory
from evals.buddy_benchmark.browser_capture import verified_bundle
from evals.buddy_benchmark.cohort_capture import APP_DSN, CORE_DSN, readonly
from evals.buddy_benchmark.disposable_database import disposable_benchmark_database
from . import admission, fixture, native
from .mount import browser
from .turns import record_group
from .journal import install
from .paired import FIRST_UNUSED, UNREACHED, run_pair


async def clients():
    from apps.live_control_server.services import pi_world_loop
    from apps.live_control_server.services.plan_jev_dispatch import decision_client
    from apps.live_control_server.services.plan_jev_writer import PlanWriterProvider
    from generationengine import GenerationClient
    from generationengine.text_dispatch import TextDispatchGate

    def reject(*args):
        raise RuntimeError("Construction cannot dispatch")

    if not all(
        os.environ.get(key, "").strip()
        for key in ("OPENAI_API_KEY", "TYPESAFE_JEV_API_KEY")
    ):
        raise ValueError("Missing ordinary client credentials")

    async def acknowledge():
        return "checked"

    if (
        await pi_world_loop.run_loop(
            dialogue=[],
            question="Probe only",
            rounds=None,
            write=acknowledge,
            trace=None,
        )
        != "checked"
    ):
        raise ValueError("Scheduler probe failed")
    controller = decision_client(authorize=reject, record=reject)
    try:
        writer = GenerationClient(
            text_providers={
                "openai": PlanWriterProvider(
                    dispatch_gate=TextDispatchGate(reject, reject)
                )
            }
        )
        await writer.aclose()
    finally:
        await controller.aclose()
    return dict(controller_ready=1, writer_ready=1, scheduler_roundtrip=1)


class Worker:
    family = admission.FAMILY
    arm = None
    both_world = False

    def __init__(self, plan, recipe, output, stack, channel=None):
        self.channel = channel
        self.plan = plan
        self.recipe = recipe
        self.output = output
        self.stack = stack

    def construct(self):
        from apps.live_control_server.services.agent_graph_auth import (
            NativeGraphPrincipal,
        )

        gate = admission.policy()
        self.output.mkdir(parents=True, mode=0o700, exist_ok=False)
        self.spec = gate.load(self.recipe)
        if ("pair" in self.spec) != (self.channel is not None):
            raise ValueError("Paired recipe and channel must be supplied together")
        self.principal = NativeGraphPrincipal("operator", "gm", "local_operator")
        self.base = self.recipe.parent
        expected = {
            "DMB_DEPLOYMENT_ENVIRONMENT": "local",
            "DMB_AUTH_MODE": "local_operator",
            "DMB_AGENT_GRAPH_AUTH_MODE": "local_operator",
            "DMB_AGENT_GRAPH_AUTH_ENVIRONMENT": "local",
        }
        workflow.verify_capture_environment(expected)
        if admission.git("status", "--porcelain", "--untracked-files=all"):
            raise ValueError("Capture requires a clean checkout")
        self.spec["pins_check"] = self.current_pins(gate)
        if self.spec["pins"] != self.spec["pins_check"]:
            raise ValueError("Unpinned runner or research checkout")
        immutable_save(self.output, "recipe", self.spec)
        runtime = self.spec["runtime"]
        workflow.verify_runtime(runtime, self.base)

        def count(pin):
            return len(json.loads(workflow.read_pin(pin, self.base)))

        self.bundle = self.check_bundle()
        self.seed = self.spec["app"]
        self.core = self.spec["core"]
        self.record = self.spec["record"]
        self.seed_url = urlsplit(fixture._database(self.seed))
        self.check_seed(os.environ[APP_DSN])
        self.access = native.verify(
            self.seed, self.core, self.record, self.spec["receipts"], self.principal
        )
        immutable_save(self.output, "native-access", self.access)
        self.inventory()
        counts = asyncio.run(clients())
        self.current = self.open_group(self.first_group())
        return dict(
            counts,
            runtime_files=count(runtime["source_tree"]),
            dependency_files=sum(
                count(pin) for pin in runtime["dependencies"].values()
            ),
            bundle_files=count(self.spec["browser_capture"]["bundle_inventory"]),
            app_clone=1,
            readonly_core=1,
            both_native_hits=1,
            both_passages_reopened=1,
            saved_card=1,
            browser_ready=1,
            empty_thread=1,
            monitored_tables=len(self.current[1][0].journal.tables),
        )

    def first_group(self):
        return FIRST_UNUSED[self.arm] if self.family == UNREACHED else 0

    def check_seed(self, dsn):
        actual = row_inventory(dsn, readonly=readonly, project_in_database=True)
        if actual != json.loads(workflow.read_pin(self.seed["inventory"], self.base)):
            raise ValueError("App seed drift before mount")

    def check_bundle(self):
        spec = self.spec["browser_capture"]
        if set(spec) != {"bundle", "bundle_inventory"}:
            raise ValueError("Unexpected browser setting")
        return verified_bundle(spec, self.base)

    def inventory(self):
        inventory = row_inventory(
            os.environ[CORE_DSN], readonly=readonly, project_in_database=True
        )
        if inventory != json.loads(
            workflow.read_pin(self.core["inventory"], self.base)
        ):
            raise ValueError("Core state changed")

    def open_group(self, index):
        directory = self.output / f"group-{index:02}"
        stack = self.stack.enter_context(ExitStack())
        clone = stack.enter_context(
            disposable_benchmark_database(
                self.seed_url._replace(path="/postgres").geturl(),
                self.seed,
                on_removed=lambda pin: immutable_save(directory, "removed", pin),
            )
        )
        dsn = self.seed_url._replace(path="/" + clone["database"]).geturl()
        stack.enter_context(patch.dict(os.environ, {APP_DSN: dsn}))
        if (
            native.verify(
                clone, self.core, self.record, self.spec["receipts"], self.principal
            )
            != self.access
        ):
            raise ValueError("Changed native read path")
        self.check_seed(dsn)
        session = stack.enter_context(
            browser(self.check_bundle(), self.record, directory, arm=self.arm, both_world=self.both_world, experiment=getattr(self,"experiment",None))
        )
        session[0].journal = install(clone)
        immutable_save(directory, "clone", clone)
        return stack, session, directory

    def current_pins(self, gate):
        import shutil

        if (
            Path(shutil.which("node") or "").resolve()
            != Path(os.environ["DMB_BENCHMARK_NODE"]).resolve()
        ):
            raise ValueError("Scheduler and browser require the pinned Node")
        return dict(
            revision=admission.git("rev-parse", "HEAD"),
            plan=gate.digest(self.plan),
            scheduler=gate.digest(admission.ROOT / "apps/pi-worker/dist/worker.mjs"),
            node=gate.digest(os.environ["DMB_BENCHMARK_NODE"]),
            chromium=gate.digest(os.environ["DMB_BENCHMARK_CHROMIUM"]),
            catalog=gate.digest(gate.ROOT / "catalog.json"),
            gate=gate.digest(gate.ROOT / "gate.py"),
        )

    def check_after_wait(self, gate, verified):
        if (
            self.current_pins(gate) != self.spec["pins"]
            or gate.digest(admission.EVIDENCE) != verified["plan"]["evidence_sha256"]
            or admission.inspect(gate) != (verified["actual"], verified["frozen"])
        ):
            raise ValueError("Paired worker inputs changed while waiting")

    def after_group(self, directory, turns):
        """Optional evidence after final drain, while the clone is still available."""

    def run(self, receipt, turns):
        verified = json.loads(receipt.read_bytes())
        gate = admission.policy()
        if (
            verified["status"] != "verified"
            or verified["family"] != self.family
            or not receipt.resolve().is_relative_to((gate.ROOT / "receipts").resolve())
            or turns != admission.schedule()
            or self.spec["pins"]["catalog"] != gate.digest(gate.ROOT / "catalog.json")
        ):
            raise ValueError("Expected verified Think with me worker")
        immutable_save(self.output, "verified", verified)
        immutable_save(self.output, "receipt", dict(path=str(receipt)))

        def run_group(i):
            if self.channel is not None:
                self.check_after_wait(gate, verified)
            if i < self.first_group():
                raise ValueError("Previously submitted diagnostic group")
            stack, session, directory = self.current if i == self.first_group() else self.open_group(i)
            try:
                record_group(session, turns[i], directory)
                self.after_group(directory, turns[i])
            finally:
                stack.close()
            self.inventory()

        if self.channel is not None:
            run_pair(
                self.channel,
                self.spec["pair"],
                self.spec["pins"],
                self.output,
                run_group,
                diagnostic=self.family == UNREACHED,
            )
        else:
            for i in range(len(turns)):
                run_group(i)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("plan", "recipe", "output"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--pair-fd", type=int)
    args = parser.parse_args()
    with ExitStack() as stack:
        channel = None
        if args.pair_fd is not None:
            channel = stack.enter_context(socket.socket(fileno=args.pair_fd))
            channel.set_inheritable(False)
        admission.execute(
            args.plan, Worker(args.plan, args.recipe, args.output, stack, channel)
        )


if __name__ == "__main__":
    main()
