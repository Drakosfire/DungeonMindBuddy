"""One review-bound Jev opening diagnostic. No conversation execution."""

import asyncio
import json
import subprocess
import sys
import time
from hashlib import sha256
from pathlib import Path
import httpx2
from generationengine.providers.typesafe_decision import TypeSafeDecisionProvider
from generationengine.types import DecisionRequest

if __package__:
    from . import twm_screen as screen
else:
    import twm_screen as screen
require = screen.require

FAMILY = "buddy-think-screen-decisions"
MODEL = "jev-1.14.0"
ORDER = [(i, arm) for i in range(9) for arm in (i % 2, 1 - i % 2)]


def unique(pairs):
    require(len(dict(pairs)) == len(pairs))
    return dict(pairs)


def validate(raw, labels):
    response = json.loads(raw, object_pairs_hook=unique)
    require(
        response["model"] == MODEL and set(response["answers"]) == {"requested_work"}
    )
    vote = response["answers"]["requested_work"]
    probs = vote["probabilities"]
    require(vote["type"] == "choice" and set(probs) == set(labels))
    require(
        all(
            type(v) in (int, float) and 0 <= v <= 1
            for v in [*probs.values(), vote["confidence"]]
        )
    )
    require(
        vote["choice"] in labels
        and probs[vote["choice"]] == max(probs.values())
        and abs(sum(probs.values()) - 1) < 0.001
    )
    for k in ("input_tokens", "output_tokens"):
        v = response["usage"][k]
        require(type(v) is int and v >= 0)
    return vote


class Wire:
    select_context = None

    def __init__(self, request, expected=None, target=None):
        self.request = request
        self.expected = expected
        self.target = target
        self.body = None
        self.events = []
        self.raw = None

    async def authorize(self, p):
        from application_state.agent_conversation.jev_retrieval_contract import (
            validate_prepared_identity,
        )

        validate_prepared_identity(p)
        self.destination = (p.method, p.url)
        require(self.body is None and p.model == MODEL)
        self.body = p.body
        (q,) = self.request.questions
        actual = json.loads(p.body, object_pairs_hook=unique)
        require(
            actual
            == dict(
                state=self.request.state,
                model=MODEL,
                questions=dict(
                    requested_work=dict(
                        type="choice",
                        instructions=q.question,
                        criteria=q.option_descriptions,
                    )
                ),
            )
        )
        require(
            list(actual["questions"]["requested_work"]["criteria"]) == list(q.options)
        )
        self.pin = sha256(p.body).hexdigest()
        if self.target is not None:
            require(self.pin == self.expected)
            (self.target / "request.json").write_bytes(p.body)
        return True

    async def record(self, event):
        self.events.append(event.outcome)
        if self.target is not None:
            (self.target / "events.json").write_text(json.dumps(self.events))
        return True

    async def handle_async_request(self, request):
        require(
            (request.method, str(request.url)) == self.destination
            and request.content == self.body
            and self.raw is None
            and self.events == ["sending"]
        )
        if self.target is None:
            labels = self.request.questions[0].options
            choice = (
                "revise_passage"
                if "revise_passage" in labels
                else "propose_adventure_edit"
            )
            probs = dict.fromkeys(labels, 0.0)
            probs.update({choice: 0.45, "discuss": 0.35, "read_source": 0.2})
            vote = dict(
                type="choice", choice=choice, confidence=0.45, probabilities=probs
            )
            response = httpx2.Response(
                200,
                json=dict(
                    model=MODEL,
                    answers=dict(requested_work=vote),
                    usage=dict(input_tokens=1, output_tokens=1),
                ),
            )
        else:
            self.raw = b""
            async with httpx2.AsyncHTTPTransport(retries=0) as transport:
                start = time.monotonic()
                response = await transport.handle_async_request(request)
                data = await response.aread()
                elapsed = time.monotonic() - start
                (self.target / "response.raw").write_bytes(data)
                (self.target / "http.json").write_text(
                    json.dumps(dict(status=response.status_code, seconds=elapsed))
                )
                require(response.status_code == 200)
        self.raw = await response.aread()
        return response

    async def aclose(self):
        pass


async def decision(packet, expected=None, target=None):
    d = DecisionRequest.model_validate_json(json.dumps(packet))
    require(
        d.max_transport_retries == 0 and d.provider == "typesafe" and d.model == MODEL
    )
    w = Wire(d, expected, target)
    provider = TypeSafeDecisionProvider(
        api_key="offline" if target is None else None, dispatch_gate=w, transport=w
    )
    try:
        result = await provider.decide(d)
    finally:
        await provider.aclose()
    require(w.events == ["sending", "response_received"])
    vote = validate(w.raw, d.questions[0].options)
    parsed = result.answers["requested_work"]
    require(
        result.response_model == MODEL
        and parsed.selected == vote["choice"]
        and parsed.probabilities == vote["probabilities"]
        and parsed.confidence == vote["confidence"]
    )
    return w.pin, vote


def check_root(root, arm):
    require(
        subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=root, text=True
        ).strip()
        == screen.PINS[arm]
        and not subprocess.check_output(["git", "status", "--porcelain"], cwd=root)
    )


def bind(row, expected, vote):
    require(
        row["request"] == expected["request"] and row["screen"] == expected["screen"]
    )
    return row["operations"][vote["choice"]]


def project(root, arm, items):
    check_root(root, arm)
    raw = subprocess.check_output(
        [sys.executable, "-B", str(Path(__file__).resolve()), "project"],
        cwd=root,
        input=json.dumps([(job, vote) for job, vote, _ in items]),
        text=True,
        env={"PYTHONPATH": "src:.", "LANG": "C.UTF-8"},
    )
    check_root(root, arm)
    return [
        bind(row, expected, vote)
        for row, (_, vote, expected) in zip(json.loads(raw), items, strict=True)
    ]


def prepare(gate, paths):
    jobs, arms, base = screen.execute("reconstruct", *paths)
    prior = gate.load(gate.ROOT / "catalog.json")[screen.FAMILY]["freeze"]
    require(dict(base, adapter=prior["adapter"]) == prior)
    pins = []
    probes = [[], []]
    for i, arm in ORDER:
        pin, vote = asyncio.run(decision(arms[arm][i]["request"]))
        pins.append(pin)
        probes[arm].append((jobs[i], vote, arms[arm][i]))
    for arm, rows in enumerate(probes):
        values = project(paths[arm], arm, rows)
        require(
            len(values) == 9
            and all(
                v == ["finish_retrieval", None, None, None, None, None] for v in values
            )
        )
        for i, key in ((0, "revise_passage"), (2, "prepare_combat")):
            label = "preview_" + key
            probs = dict.fromkeys(arms[arm][i]["operations"], 0.0)
            require(label in probs)
            probs[label] = 1.0
            vote = dict(choice=label, probabilities=probs, confidence=1.0)
            # Reuse the projection batch for both preview guards below.
            rows.append((jobs[i], vote, arms[arm][i]))
        previews = project(paths[arm], arm, rows[-2:])
        require(
            [v[-1] for v in previews] == ["revise_passage", "prepare_combat"]
            and all(v[-2] is None for v in previews)
        )
    import generationengine
    import typesafe_sdk

    def tree(m):
        root = Path(m.__file__).parent
        return screen.digest(
            {str(p.relative_to(root)): gate.digest(p) for p in root.rglob("*.py")}
        )

    frozen = dict(
        base=base,
        launcher=gate.digest(Path(__file__)),
        order=[list(row) for row in ORDER],
        wires=pins,
        packages=[tree(m) for m in (generationengine, typesafe_sdk, httpx2)],
    )
    return frozen, jobs, arms


def main(mode, paths, manifest=None, out=None):
    from evals.think_with_me import admission

    gate = admission.policy()
    frozen, jobs, arms = prepare(gate, paths)
    actual = dict(scope="opening_only", model=MODEL, change="screen_offer")
    plan = dict(
        baseline="world-page-result-held",
        evidence_sha256=gate.digest(screen.REFERENCE),
        question="Does an orientation offer resolve screen questions without diverting other openings?",
        prior_work="Held #8187 lacks orientation positives. Offline menu comparison verified separately.",
        decision="Report development observations only. No release credit.",
        success="Resolve Graph and Players only on candidate. Preserve discussion, reads, edits and uncertainty on the seven contrasts.",
        repeat_reason="First matched decision-only screen check, no repeats.",
        mode="comparison",
        freeze=frozen,
        inherit=["scope", "model"],
        changes=dict(
            change=dict(
                to="screen_offer", why="Add only the reviewed orientation offer."
            )
        ),
    )
    if mode == "plan":
        print(json.dumps(plan, indent=2))
        return
    require(mode in ("check", "dispatch") and gate.load(manifest) == plan)

    def construct():
        require(prepare(gate, paths)[0] == frozen and len(ORDER) == 18)
        return dict(wires=18, split_votes=18)

    live = mode == "dispatch"
    with gate.experiment(
        FAMILY,
        manifest,
        screen.REFERENCE,
        actual,
        frozen,
        check=not live,
        construct=construct,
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
        (receipt.parent / "screen.started").touch(mode=0o600, exist_ok=False)
        out.mkdir(mode=0o700)
        (out / "receipt.json").write_text(json.dumps(dict(path=str(receipt))))
        for index, (i, arm) in enumerate(ORDER):
            check_root(paths[arm], arm)
            folder = out / f"{index:02d}-{i + 1}-{arm}"
            folder.mkdir()
            pin, vote = asyncio.run(
                decision(arms[arm][i]["request"], frozen["wires"][index], folder)
            )
            (effective,) = project(paths[arm], arm, [(jobs[i], vote, arms[arm][i])])
            (folder / "selection.json").write_text(
                json.dumps(dict(wire=pin, raw_vote=vote, selectors=effective))
            )


if __name__ == "__main__":
    if sys.argv[1] == "project":
        print(
            json.dumps(
                [
                    next(screen.worker([item], vote))
                    for item, vote in json.load(sys.stdin)
                ]
            )
        )
    else:
        main(sys.argv[1], list(map(Path, sys.argv[2:7])), *map(Path, sys.argv[7:]))
