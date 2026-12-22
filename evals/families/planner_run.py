"""External B07 launcher. Run from the clean product checkout, with no write tools."""

import argparse
from dataclasses import asdict
from hashlib import sha256
import json
import logging
from contextlib import contextmanager
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns
from unittest.mock import patch

import httpx
import openai
import evals.families
from evals import srd_research
from evals.buddy_benchmark.artifacts import immutable_save as save
from evals.planner_slice import live_eval as live
from src.agent import planner

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    evals.families.__path__ = [str(HERE)]
from evals.families.inventory import HISTORY, require  # noqa: E402
from evals.families.planner_wire import PlannerWire, MODEL, URL, LIMIT  # noqa: E402

FAMILY = "buddy-gm-planner-674202b"
PRODUCT = "674202bd304d548134841920d44e0b625ca7c412"
CORPUS = Path("corpus/eldyrwild-markdown").resolve()
FIXTURES = Path("evals/planner_slice/live_fixtures")
EVIDENCE = FIXTURES.parent / "EVAL_DEFINITION.md"
METRICS = dict(fixtures=4, tools=6, corpus=442, model=1)


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def digest(s):
    return sha256(s.encode()).hexdigest()


def construct():
    require(
        git("rev-parse", "HEAD") == PRODUCT
        and not git("status", "--porcelain", "--untracked-files=all")
        and sys.version_info[:3] == (3, 13, 12)
        and sys.dont_write_bytecode
        and Path(planner.__file__).resolve() == Path.cwd() / "src/agent/planner.py"
        and Path(live.__file__).resolve()
        == Path.cwd() / "evals/planner_slice/live_eval.py",
        "B07 checkout",
    )
    require(
        planner._resolve_planner_model(None) == MODEL
        and live.min_pass_rate_from_env() == 1.0
        and planner._MAX_TOOL_ROUNDS_PER_USER_TURN == 25
        and planner.planner_turn_output_schema_enabled()
        and not os.getenv(planner._STATBLOCK_URL_ENV)
        and not os.getenv("DUNGEONMIND_PLANNER_ALLOW_WRITES"),
        "B07 policy",
    )
    require(
        not any(x.is_symlink() for x in CORPUS.rglob("*"))
        and len(list(CORPUS.rglob("*.md"))) == 442
        and not git("ls-files", "--others", "--", "corpus/eldyrwild-markdown"),
        "B07 corpus",
    )
    tools = planner._planner_tools_responses()
    require(
        [x["name"] for x in tools]
        == [
            "read_corpus_file",
            "load_context_markdown",
            "generate_statblock",
            "recall_npc_context",
            "list_npc_hubs",
            "list_pc_hubs",
        ],
        "B07 tools",
    )
    with TemporaryDirectory() as tmp:
        instructions, _ = live.load_or_build_planner_instructions(
            CORPUS, cache_root=Path(tmp)
        )
    cases = []
    for file in live.discover_live_fixtures(FIXTURES):
        scenario = live.load_live_fixture(file)
        prompt, errors = live.resolve_planner_user_message(scenario, CORPUS)
        require(
            prompt and not errors and file.stem == live.fixture_scenario_id(scenario),
            "B07 input",
        )
        cases.append((file, scenario, prompt))
    require(len(cases) == 4, "B07 fixtures")
    return instructions, tools, cases


def registration(gate):
    instructions, tools, cases = construct()
    sections = (
        "src/agent/planner.py",
        "evals/planner_slice",
        "corpus/eldyrwild-markdown",
        "MODEL_POLICY.json",
    )
    pins = {p: git("rev-parse", PRODUCT + ":" + p) for p in sections}
    require(
        all(git("rev-parse", HISTORY + ":" + p) == h for p, h in pins.items()),
        "B07 historical parity",
    )
    actual = dict(
        suite="live_eval",
        source="eldyrwild-markdown",
        model=MODEL,
        dispatch="read-only-plus-statblock",
    )
    frozen = dict(
        shipment=PRODUCT,
        sections=pins,
        lock=gate.digest("uv.lock"),
        python=gate.digest(sys.executable),
        sdk=openai.__version__,
        httpx=httpx.__version__,
        files={
            p: gate.digest(HERE / p)
            for p in ("planner_run.py", "planner_wire.py", "inventory.py")
        },
        prompts=[
            dict(id=file.stem, sha256=digest(prompt)) for file, _, prompt in cases
        ],
        instructions=digest(instructions),
        tools=digest(json.dumps(tools, sort_keys=True)),
        endpoint=URL,
        attempts=1,
        retries=0,
        calls_per_case=LIMIT,
        statblocks_per_case=2,
        threshold=1.0,
        rounds=25,
    )
    common = dict(
        baseline=HISTORY, evidence_sha256=gate.digest(EVIDENCE), freeze=frozen
    )
    entry = dict(
        common,
        capabilities=actual,
        known=[],
        construction={
            k: {v: [m]}
            for (k, v), m in zip(
                actual.items(), ("fixtures", "corpus", "model", "tools"), strict=True
            )
        },
    )
    plan = dict(
        common,
        mode="reproduction",
        inherit=list(actual),
        changes={},
        question="Can the shipped corpus planner ground four playable GM preparations and make the required tool choices?",
        prior_work="The pre-Pi planner defines four live fixtures. No retained same-shipment scored transcripts were located.",
        repeat_reason="Measure the same four cases once against the pinned shipment for the independent nine-family baseline.",
        success="Preserve each step, final and tool-round predicate and require all four live fixtures to pass.",
        decision="Separate grounding, tool use and final answer misses. No World workflow or release credit.",
    )
    return actual, frozen, entry, plan


@contextmanager
def quiet():
    previous = logging.root.manager.disable
    logging.disable(logging.CRITICAL)
    try:
        yield
    finally:
        logging.disable(previous)


def one(folder, inputs, case, *, online):
    instructions, tools = inputs
    path, scenario, prompt = case
    wire = PlannerWire(
        folder,
        prompt,
        instructions,
        tools,
        live=httpx.HTTPTransport(retries=0, trust_env=False) if online else None,
    )
    trace = []
    original = live.evaluate_scenario_detail

    def observe(scenario, detail, **kw):
        trace.append(
            dict(
                tool_trace=detail.tool_trace,
                steps=[asdict(s) for s in detail.steps],
                final=detail.final_text,
                limit=detail.hit_tool_round_limit,
            )
        )
        return original(scenario, detail, **kw)

    with (
        quiet(),
        TemporaryDirectory() as tmp,
        openai.OpenAI(
            api_key=os.environ["OPENAI_API_KEY"] if online else "offline",
            base_url=URL.removesuffix("responses"),
            max_retries=0,
            http_client=httpx.Client(
                transport=wire, follow_redirects=False, timeout=180
            ),
        ) as client,
        patch.object(live, "evaluate_scenario_detail", observe),
    ):
        result = live.evaluate_live_scenario(
            scenario,
            corpus_dir=CORPUS,
            client=client,
            model_id=MODEL,
            cache_root=Path(tmp),
            fixture_path=path,
        )
    (record,) = trace
    require(
        not wire.blocked
        and wire.calls
        and result.scenario_id == path.stem
        and [s["response_id"] for s in record["steps"]]
        == [r["id"] for r in wire.calls if not r["stat"]]
        and len(list(folder.glob("call-*.json"))) == 2 * len(wire.calls),
        "B07 receipts",
    )
    return dict(
        id=result.scenario_id,
        passed=result.passed,
        violations=result.violations,
        calls=wire.calls,
        **record,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["prepare", "check", "run", "replay"])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--inventory-sha256")
    args = parser.parse_args()
    folder = args.folder.resolve()
    require(not folder.is_relative_to(Path.cwd()), "B07 external private folder")
    gate = srd_research.policy()
    actual, frozen, entry, plan = registration(gate)
    gate.validate(entry, plan, actual, frozen)
    if args.mode == "prepare":
        folder.mkdir(mode=0o700)
        save(folder, "entry", entry)
        save(folder, "plan", plan)
        return
    require(
        gate.load(folder / "entry.json")
        == entry
        == gate.load(gate.ROOT / "catalog.json")[FAMILY]
        and gate.load(folder / "plan.json") == plan,
        "B07 registration",
    )
    history = gate.ROOT / "receipts" / gate.fingerprint(FAMILY, actual, frozen)
    out = folder / "observed"
    metadata = dict(
        family=FAMILY, actual=actual, frozen=frozen, plan=plan, measurements=METRICS
    )

    def inventory():
        return {
            str(p.relative_to(out)): gate.digest(p)
            for p in out.rglob("*")
            if p.is_file() and p != out / "inventory.json"
        }

    def assess(online):
        instructions, tools, cases = construct()
        seen = set()
        for file, scenario, prompt in cases:
            target = out / file.stem
            if online:
                target.mkdir(mode=0o700)
                save(target, "begin", monotonic_ns())
            result = one(
                target, (instructions, tools), (file, scenario, prompt), online=online
            )
            ids = {r["id"] for r in result["calls"]}
            require(not ids & seen, "B07 duplicated response")
            seen.update(ids)
            if online:
                save(target, "end", monotonic_ns())
                save(target, "grade", result)
            require(
                result == gate.load(target / "grade.json")
                and gate.load(target / "begin.json")
                <= result["calls"][0]["start"]
                < result["calls"][-1]["end"]
                <= gate.load(target / "end.json"),
                "B07 grade or timing drift",
            )

    if args.mode == "replay":
        (receipt,) = history.glob("*.json")
        require(
            gate.digest(out / "inventory.json") == args.inventory_sha256
            and gate.load(out / "inventory.json") == inventory()
            and receipt.stem == gate.load(out / "receipt.json")
            and gate.load(receipt) == dict(metadata, status="completed"),
            "B07 replay",
        )
        assess(False)
        print(receipt.stem, "verified")
        return
    require(not out.exists() and not list(history.glob("*.json")), "B07 spent")
    params = (FAMILY, folder / "plan.json", EVIDENCE, actual, frozen)
    with gate.experiment(*params, check=True):
        pass
    if args.mode == "check":
        return
    require(os.environ.get("OPENAI_API_KEY"), "B07 missing credential")

    def measure():
        require(
            len(list(history.glob("*.json"))) == 1
            and registration(gate) == (actual, frozen, entry, plan),
            "B07 admission",
        )
        return METRICS.copy()

    with gate.experiment(*params, construct=measure) as receipt:
        require(
            gate.load(receipt) == dict(metadata, status="verified"), "B07 unverified"
        )
        save(out, "receipt", receipt.stem)
        assess(True)
        assess(False)
        save(out, "inventory", inventory())
    print(receipt.stem, gate.digest(out / "inventory.json"))


if __name__ == "__main__":
    with patch.dict(
        os.environ,
        {
            k: os.environ[k]
            for k in (
                "PATH",
                "HOME",
                "DUNGEON_RESEARCH_ROOT",
                "OPENAI_API_KEY",
                "PYTHONDONTWRITEBYTECODE",
            )
            if k in os.environ
        },
        clear=True,
    ):
        main()
