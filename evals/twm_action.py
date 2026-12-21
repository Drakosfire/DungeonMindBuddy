"""Reuse nine historical decisions only on exact byte and selector equivalence."""

import asyncio
import json
import sys
import subprocess
from pathlib import Path
from types import SimpleNamespace

if __package__:
    from . import twm_screen as screen
else:
    import twm_screen as screen

PINS = [
    "07b3cfe4b7d84b3f21341fac18f3f8d02615e141",
    "de4b1b598d80f3473c6de0d02d873e9e0bb750e8",
]
FAMILY = "buddy-think-action-check"
RESULTS = ["develop_in_chat", "answer_in_chat", "use_action"]


def require(value):
    if not value:
        raise ValueError("Unbound action diagnostic")


def selectors(parent, d, votes):
    from application_state.agent_conversation import jev_retrieval_contract as c
    from application_state.agent_conversation.surface_action_catalog import (
        preview_capability,
    )

    require(set(votes) == {q.name for q in d.questions})
    answers = {}
    for q in d.questions:
        v = votes[q.name]
        require(v["choice"] in q.options and set(v["probabilities"]) == set(q.options))
        answers[q.name] = c.ChoiceDecisionAnswer(
            selected=v["choice"],
            confidence=v["confidence"],
            probabilities=v["probabilities"],
        )
    result = c.DecisionResult.model_construct(
        answers=answers,
        observation=SimpleNamespace(
            state=SimpleNamespace(value="completed"),
            retry_count=0,
            provider_attempt_count=1,
            provider=d.provider,
            resolved_model=d.model,
            response_model=d.model,
        ),
    )
    effective = c.world_work(parent, result)
    return [
        c.decode_selection(parent, result).operation,
        c.selected_screen(parent, result),
        c.selected_saved_origin(parent, result),
        c.selected_draft_origin(parent, result),
        c.selected_world_action(parent, result),
        preview_capability(effective, None),
    ], effective


def simulated(q, label, prob):
    labels = q.options
    probs = dict.fromkeys(labels, 0.0)
    others = [k for k in labels if k != label]
    probs[label] = prob
    probs[others[0]] = min(prob, 1 - prob)
    probs[others[1]] = 1 - prob - probs[others[0]]
    return dict(choice=label, confidence=prob, probabilities=probs)


def guards(parent, d):
    w, r = d.questions

    def project(choice, p, result, k):
        return selectors(
            parent,
            d,
            {w.name: simulated(w, choice, p), r.name: simulated(r, result, k)},
        )

    action = "prepare_combat" if "prepare_combat" in w.options else "revise_passage"
    labels = [action, "preview_" + action]
    if "prepare_combat" in w.options:
        labels.extend(["propose_adventure_edit", "propose_adventure_edit_with_source"])
    for label in labels:
        for p, k in ((0.5, 1.0), (0.45, 1.0), (1.0, 0.5), (1.0, 0.45)):
            fields, work = project(label, p, "use_action", k)
            require(
                work == "discuss"
                and fields == ["finish_retrieval", None, None, None, None, None]
            )
        for result in RESULTS[:2]:
            fields, work = project(label, 1.0, result, 1.0)
            require(
                work == "discuss"
                and fields == ["finish_retrieval", None, None, None, None, None]
            )
        fields, work = project(label, 1.0, "use_action", 1.0)
        require(
            work == label
            and fields[4:]
            == ([None, action] if label == "preview_" + action else [label, None])
            and (fields[0] == "discover_more")
            == (label == "propose_adventure_edit_with_source")
        )
    for label in ("read_source", "describe_screen", "discuss"):
        fields, work = project(label, 1.0, "use_action", 1.0)
        require(work == label and fields[4:] == [None, None])
        require((fields[0] == "discover_more") == (label == "read_source"))
        require(
            fields[1] == (parent.screen_key if label == "describe_screen" else None)
        )
    if "read_saved_work" in w.options:
        require(project("read_saved_work", 1.0, "answer_in_chat", 1.0)[0][2] == "plan")


def worker(items, active):
    for job, votes in items:
        parent, d = next(screen.worker([job], expose=True))
        require(
            [q.name for q in d.questions]
            == ["requested_work", "requested_result"][: 1 + active]
        )
        if active:
            require(list(d.questions[1].options) == RESULTS)
            guards(parent, d)
        yield dict(
            screen=parent.screen_key,
            request=d.model_dump(mode="json"),
            projection=selectors(parent, d, votes) if votes else None,
        )


def run(root, arm, rows):
    def check():
        require(
            subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=root, text=True
            ).strip()
            == PINS[arm]
            and not subprocess.check_output(["git", "status", "--porcelain"], cwd=root)
        )

    check()
    raw = subprocess.check_output(
        [sys.executable, "-B", str(Path(__file__).resolve()), "worker", str(arm)],
        cwd=root,
        input=json.dumps(rows),
        text=True,
        env={"PYTHONPATH": "src:.", "LANG": "C.UTF-8"},
    )
    check()
    data = json.loads(raw)
    require(len(data) == len(rows))
    return data


def compare(old, control, candidate):
    require(old["screen"] == control["screen"] == candidate["screen"])
    a, b = control["request"], candidate["request"]
    require(
        old["request"] == a and len(a["questions"]) == 1 and len(b["questions"]) == 2
    )
    require(a == dict(b, questions=b["questions"][:1]))
    require(
        b["questions"][1]["name"] == "requested_result"
        and b["questions"][1]["options"] == RESULTS
    )


def retained(gate, prior, folder, index, row):
    from evals import twm_wire as wire

    root = folder / f"{index:02d}-{row + 1}-1"
    choice = gate.load(root / "selection.json")
    pin = prior["wires"][index]
    require(
        prior["order"][index] == [row, 1]
        and gate.digest(root / "request.json") == choice["wire"] == pin
    )
    require(
        gate.load(root / "events.json") == ["sending", "response_received"]
        and gate.load(root / "http.json")["status"] == 200
    )
    packet = gate.load(root / "request.json")
    raw = (root / "response.raw").read_bytes()
    vote = wire.validate(raw, packet["questions"]["requested_work"]["criteria"])
    require(vote == choice["raw_vote"])
    return choice, {
        k: gate.digest(root / k)
        for k in (
            "request.json",
            "response.raw",
            "selection.json",
            "events.json",
            "http.json",
        )
    }


def prepare(gate, paths):
    import generationengine
    import typesafe_sdk
    import httpx2
    from evals import twm_addition as addition, twm_wire as wire
    from generationengine.types import DecisionRequest

    off, on, folder, *original = paths
    rec = Path(gate.load(folder / "receipt.json")["path"]).resolve()
    require(
        rec.is_relative_to((gate.ROOT / "receipts").resolve())
        and rec.stem == "1c0491516d40d2fe203ce341"
    )
    receipt = gate.load(rec)
    prior = receipt["frozen"]
    registry = gate.load(gate.ROOT / "catalog.json")[wire.FAMILY]
    require(
        receipt["family"] == wire.FAMILY
        and receipt["status"] == "completed"
        and prior == registry["freeze"]
    )
    jobs, arms, base = screen.execute("reconstruct", *original)
    require(
        dict(base, adapter=prior["base"]["adapter"]) == prior["base"] and len(jobs) == 9
    )

    def tree(m):
        root = Path(m.__file__).parent
        return screen.digest(
            {str(p.relative_to(root)): gate.digest(p) for p in root.rglob("*.py")}
        )

    require(
        [tree(m) for m in (generationengine, typesafe_sdk, httpx2)] == prior["packages"]
    )
    old = []
    evidence = []
    for i in range(9):
        choice, hashes = retained(gate, prior, folder, prior["order"].index([i, 1]), i)
        old.append(choice)
        evidence.append(hashes)
    control = run(
        off,
        0,
        [
            (item, {"requested_work": v["raw_vote"]})
            for item, v in zip(jobs, old, strict=True)
        ],
    )
    candidate = run(on, 1, [(item, None) for item in jobs])
    wires = []
    requests = []
    for orig, a, b, v in zip(arms[1], control, candidate, old, strict=True):
        compare(orig, a, b)
        pin, _ = asyncio.run(wire.decision(a["request"]))
        require(pin == v["wire"] and a["projection"][0] == v["selectors"])
        request = DecisionRequest.model_validate_json(json.dumps(b["request"]))
        pin = asyncio.run(probe(request, addition, wire))
        wires.append(pin)
        requests.append(request)
    require(len(set(wires)) == 9 and not set(wires).intersection(prior["wires"]))
    frozen = dict(
        receipt=gate.digest(rec),
        prior=evidence,
        products=PINS,
        order=list(range(1, 10)),
        wires=wires,
        menus=screen.digest(candidate),
        files={
            Path(m).name: gate.digest(Path(m))
            for m in (
                __file__,
                screen.__file__,
                wire.__file__,
                addition.__file__,
                gate.ROOT / "gate.py",
                Path(__file__).with_suffix(".md"),
            )
        },
        locks=[gate.digest(p / "uv.lock") for p in (off, on)],
    )
    return frozen, jobs, candidate, requests


async def probe(request, addition, wire):
    import httpx2

    class Offline(addition.PlacementWire):
        async def handle_async_request(self, r):
            require(
                r.content == self.body
                and self.events == ["sending"]
                and self.raw is None
            )
            answers = {}
            for q, label in zip(
                request.questions, ("discuss", "answer_in_chat"), strict=True
            ):
                answers[q.name] = dict(type="choice", **simulated(q, label, 1.0))
            response = httpx2.Response(
                200,
                json=dict(
                    model=wire.MODEL,
                    usage=dict(input_tokens=1, output_tokens=1),
                    answers=answers,
                ),
            )
            self.raw = await response.aread()
            return response

    transport = Offline(request)
    provider = wire.TypeSafeDecisionProvider(
        api_key="offline", dispatch_gate=transport, transport=transport
    )
    try:
        result = await provider.decide(request)
    finally:
        await provider.aclose()
    require(transport.events == ["sending", "response_received"])
    addition.validate(transport.raw, request, result)
    return transport.pin


def main(mode, paths, manifest=None, out=None):
    from evals import twm_addition as addition, twm_wire as wire
    from evals.think_with_me import admission

    gate = admission.policy()
    frozen, jobs, candidate, requests = prepare(gate, paths)
    reference = Path(__file__).parent / "think_with_me/screen-result-2026-12-20.md"
    actual = dict(scope="historical_control", model=wire.MODEL, change="action_check")
    plan = dict(
        baseline="screen-orientation-held",
        evidence_sha256=gate.digest(reference),
        question="Does a same-call result veto preserve discussion and intentional edits?",
        prior_work="Held screen study selected an unsolicited edit on A06. The earlier bundled result vote had different writer and page changes.",
        decision="Descriptive development evidence only. No matched causal or promotion claim.",
        success="Veto A06 proposal, keep B10 proposal and preserve orientation, discussion, independent reads and combat uncertainty.",
        repeat_reason="Nine new candidate wires only. Reuse exact verified screen study controls.",
        mode="comparison",
        freeze=frozen,
        inherit=["scope", "model"],
        changes=dict(
            change=dict(
                to="action_check",
                why="Veto incompatible action results on the existing opening.",
            )
        ),
    )
    if mode == "plan":
        print(json.dumps(plan, indent=2))
        return
    require(mode in ("check", "dispatch") and gate.load(manifest) == plan)

    def construct():
        require(prepare(gate, paths)[0] == frozen)
        return dict(reused=len(frozen["prior"]), candidate=len(requests))

    live = mode == "dispatch"
    with gate.experiment(
        FAMILY, manifest, reference, actual, frozen, check=not live, construct=construct
    ) as receipt:
        if not live:
            counts = construct()
            gate.verify_measurements(
                gate.requirements(
                    gate.load(gate.ROOT / "catalog.json")[FAMILY], actual
                ),
                counts,
            )
            print(counts)
            return
        verified = gate.load(receipt)
        require(
            verified["status"] == "verified"
            and verified["family"] == FAMILY
            and verified["actual"] == actual
            and verified["plan"] == plan
            and verified["frozen"] == frozen
        )
        require(
            all(
                p == receipt or gate.load(p)["status"] == "blocked"
                for p in receipt.parent.glob("*.json")
            )
        )
        (receipt.parent / "action.started").touch(mode=0o600, exist_ok=False)
        out.mkdir(mode=0o700)
        (out / "receipt.json").write_text(json.dumps(dict(path=str(receipt))))
        for i, request in enumerate(requests):
            folder = out / f"{i + 1:02d}"
            folder.mkdir()
            require(run(paths[1], 1, [(jobs[i], None)]) == [candidate[i]])
            pin, votes = asyncio.run(
                addition.decision(request, frozen["wires"][i], folder)
            )
            (row,) = run(paths[1], 1, [(jobs[i], votes)])
            require(dict(row, projection=None) == candidate[i])
            (folder / "selection.json").write_text(
                json.dumps(dict(wire=pin, votes=votes, projection=row["projection"]))
            )


if __name__ == "__main__":
    if sys.argv[1] == "worker":
        print(json.dumps(list(worker(json.load(sys.stdin), int(sys.argv[2])))))
    else:
        main(sys.argv[1], list(map(Path, sys.argv[2:10])), *map(Path, sys.argv[10:]))
