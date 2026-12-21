"""Synthetic scope diagnostic. Run from Buddy root with PYTHONPATH=src:."""

import asyncio
import json
import sys
from hashlib import sha256
import httpx2
from evals import twm_wire as wire
from evals.think_with_me import admission
from application_state.agent_conversation.jev_retrieval_contract import (
    validate_choice_wire,
    validate_prepared_identity,
)
from pathlib import Path
from tests.application_state.test_adventure_placement import (
    AdventureCapture,
    Placement,
    opening,
    playable_body_capture,
    PlanPlacementCatalogV2,
    PlanPlacementOptionV2,
)
from evals.think_with_me.fixture import BODY
from evals.think_with_me.score import messages
from generationengine.types import ChoiceDecisionQuestion, DecisionRequest


FAMILY = "buddy-think-addition-decision"
ORDER = [[i, a] for i in range(8) for a in (i % 2, 1 - i % 2)]
REFERENCE = wire.screen.REFERENCE


def require(condition):
    if not condition:
        raise ValueError("Unbound addition diagnostic")


def probe():
    require(__debug__)
    lines = Path(__file__).with_name("twm-addition.md").read_text().splitlines()
    prompts = [line.split("|")[1].strip() for line in lines if line.startswith("| ")][
        1:
    ]
    assert len(prompts) == len(set(prompts)) == 8 and prompts[0] == "Original B10"
    prompts[0] = messages()["B10"]
    capture = playable_body_capture(BODY)
    option = PlanPlacementOptionV2(
        selector="captured",
        kind="captured_target",
        label="Replace only the captured playable body",
        source_root_index=None,
        root_boundary=None,
        position=None,
        target_capture_sha256=capture.sha256,
    )
    catalog = PlanPlacementCatalogV2(
        original_capture_sha256=capture.sha256,
        editor_sha256=capture.editor_sha256,
        entries=(option,),
    )
    editor = AdventureCapture(capture=capture, catalog=catalog)
    event = opening()
    operation = ChoiceDecisionQuestion(
        name="operation",
        options=("insert", "replace", "unresolved"),
        question="How does the current request ask to change existing text?",
        option_descriptions={
            "insert": "Add new text while preserving all existing text.",
            "replace": "Change or remove existing text, even if new material is included.",
            "unresolved": "No edit requested, conflicting instructions or unclear operation.",
        },
    )
    for prompt in prompts:
        placement = Placement(event, editor, question=prompt, dialogue=[])
        control = placement.request
        (target,) = control.questions
        assert target.options == ("selection", "card", "unresolved")
        for answer in target.options:
            status, result = placement.resolve({"target": answer})
            if answer == "card":
                assert (
                    status == "unique" and result.target_kind == "replace_playable_body"
                )
            else:
                assert (status, result) == ("unresolved", None)
        changed = control.model_dump(mode="json")
        changed["questions"].append(operation.model_dump(mode="json"))
        variant = DecisionRequest.model_validate_json(json.dumps(changed))
        assert variant.questions == (target, operation)
        assert variant.model_dump(exclude={"questions"}) == control.model_dump(
            exclude={"questions"}
        )
        assert control.state == dict(
            user_request=prompt,
            dialogue_reference=[],
            focus=dict(kind="scene", text=BODY),
        )
        yield control, variant


class PlacementWire(wire.Wire):
    async def authorize(self, p):
        validate_prepared_identity(p)
        require(self.body is None)
        self.destination = (p.method, p.url)
        self.body = p.body
        validate_choice_wire(self.request, self.body, descriptions=True)
        menu = json.loads(self.body)["questions"]
        require(list(menu) == [q.name for q in self.request.questions])
        for q in self.request.questions:
            require(list(menu[q.name]["criteria"]) == list(q.options))
        self.pin = sha256(self.body).hexdigest()
        if self.target is not None:
            require(self.pin == self.expected)
            (self.target / "request.json").write_bytes(self.body)
        return True

    async def handle_async_request(self, request):
        if self.target is not None:
            return await super().handle_async_request(request)
        require(
            request.content == self.body
            and self.events == ["sending"]
            and self.raw is None
        )
        answers = {}
        for q in self.request.questions:
            probs = dict.fromkeys(q.options, 0.0)
            probs["unresolved"] = 1.0
            answers[q.name] = dict(
                type="choice", choice="unresolved", confidence=1.0, probabilities=probs
            )
        response = httpx2.Response(
            200,
            json=dict(
                model=wire.MODEL,
                answers=answers,
                usage=dict(input_tokens=1, output_tokens=1),
            ),
        )
        self.raw = await response.aread()
        return response


def validate(raw, request, result):
    data = json.loads(raw, object_pairs_hook=wire.unique)
    require(
        set(data["answers"])
        == set(result.answers)
        == {q.name for q in request.questions}
    )
    require(result.response_model == wire.MODEL)
    for q in request.questions:
        # Reuse the single-choice probability checks on each unmodified vote.
        vote = data["answers"][q.name]
        wire.validate(
            json.dumps(dict(data, answers={"requested_work": vote})), q.options
        )
        parsed = result.answers[q.name]
        require(
            parsed.selected == vote["choice"]
            and parsed.confidence == vote["confidence"]
            and parsed.probabilities == vote["probabilities"]
        )
    return data["answers"]


async def decision(request, expected=None, target=None):
    require(
        request.model == wire.MODEL
        and request.provider == "typesafe"
        and request.max_transport_retries == 0
    )
    transport = PlacementWire(request, expected, target)
    provider = wire.TypeSafeDecisionProvider(
        api_key="offline" if target is None else None,
        dispatch_gate=transport,
        transport=transport,
    )
    try:
        result = await provider.decide(request)
    finally:
        await provider.aclose()
    require(transport.events == ["sending", "response_received"])
    return transport.pin, validate(transport.raw, request, result)


def prepare(gate):
    import generationengine
    import typesafe_sdk

    def tree(m):
        root = Path(m.__file__).parent
        return wire.screen.digest(
            {str(p.relative_to(root)): gate.digest(p) for p in root.rglob("*.py")}
        )

    root = Path(__file__).resolve().parents[1]
    pairs = list(probe())
    jobs = [pairs[i][arm] for i, arm in ORDER]
    pins = [asyncio.run(decision(job))[0] for job in jobs]
    require(len(set(pins)) == len(jobs) == 16)
    files = [
        Path(__file__),
        Path(wire.__file__),
        Path(wire.screen.__file__),
        gate.ROOT / "gate.py",
        root / "uv.lock",
        root / "evals/twm-addition.md",
        root / "src/application_state/agent_conversation/adventure_placement.py",
        root / "src/application_state/agent_conversation/jev_retrieval_contract.py",
    ]
    return dict(
        order=ORDER,
        wires=pins,
        files={p.name: gate.digest(p) for p in files},
        packages=[tree(m) for m in (generationengine, typesafe_sdk, httpx2)],
        python=sys.version.split()[0],
    ), jobs


def main(mode, manifest=None, out=None):
    gate = admission.policy()
    frozen, jobs = prepare(gate)
    actual = dict(scope="synthetic_card", model=wire.MODEL, change="operation_question")
    plan = dict(
        baseline="world-page-result-held",
        evidence_sha256=gate.digest(REFERENCE),
        question="Can a single separate operation choice distinguish additions, replacements and discussion without losing target accuracy?",
        prior_work="B10 proposed a replacement omitting original text in #8187 and added two sentences in #8158. #8203 only tested a supplied insertion. No retained operation vote.",
        decision="Consider anchor diagnostics only with eight correct operations and no scope loss. No product credit.",
        success="Insert rows 1-3, replace 4-6, unresolved 7-8. Preserve correct target choices and reject any new whole-card authorization. Investigate total tokens or median HTTP increases over 20%.",
        repeat_reason="First operation contrast on synthetic captures. Never rerun.",
        mode="comparison",
        freeze=frozen,
        inherit=["scope", "model"],
        changes=dict(
            change=dict(
                to="operation_question",
                why="Isolate operation from destination in one placement decision.",
            )
        ),
    )
    if mode == "plan":
        print(json.dumps(plan, indent=2))
        return
    require(mode in ("check", "dispatch") and gate.load(manifest) == plan)

    def construct():
        require(prepare(gate)[0] == frozen)
        return dict(wires=len(jobs), pairs=len(jobs) // 2)

    live = mode == "dispatch"
    with gate.experiment(
        FAMILY, manifest, REFERENCE, actual, frozen, check=not live, construct=construct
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
        (receipt.parent / "addition.started").touch(mode=0o600, exist_ok=False)
        out.mkdir(mode=0o700)
        (out / "receipt.json").write_text(json.dumps(dict(path=str(receipt))))
        for index, (i, arm) in enumerate(ORDER):
            folder = out / f"{index:02d}-{i + 1}-{arm}"
            folder.mkdir()
            pin, votes = asyncio.run(
                decision(jobs[index], frozen["wires"][index], folder)
            )
            (folder / "selection.json").write_text(
                json.dumps(dict(wire=pin, votes=votes))
            )


if __name__ == "__main__":
    main(sys.argv[1], *map(Path, sys.argv[2:]))
