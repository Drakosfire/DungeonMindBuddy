"""Local, no-write comparison of Graph argument selection. No runtime imports this runner."""

import argparse
import asyncio
import json
import re
from pathlib import Path
from types import SimpleNamespace
from time import perf_counter

from evals.srd_research import policy
from .score import grade

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PRODUCT = ROOT / "apps/live_control_server/services/pi_graph_connect.py"
EVIDENCE = ROOT / "evals/old-mill.md"
FAMILY = "buddy-connect"
BUDGET = 2
CORE = ("allied_with", "located_in")


def facts(gate, arm):
    from application_state.agent_conversation.jev_retrieval_contract import MODEL
    from apps.live_control_server.services.build_jev_writer import MODEL as writer

    actual = dict(
        binding=arm,
        jev=MODEL,
        writer=writer,
        attempts=str(BUDGET),
        predicates=",".join(CORE),
        effects="off",
    )
    frozen = dict(
        cases=gate.digest(HERE / "cases.json"),
        scoring=gate.digest(HERE / "score.py"),
        runner=gate.digest(__file__),
        control=gate.digest(PRODUCT),
    )
    return actual, frozen


def request_state(names, messages):
    return dict(
        objects=dict(zip(("a", "b"), names, strict=True)),
        previous_user_messages=messages[:-1],
        request=messages[-1],
    )


def record(calls, result, model, elapsed):
    obs = result.observation
    calls.append(
        dict(
            requested_model=model,
            returned_model=obs.response_model,
            elapsed_ms=elapsed * 1000,
            input_tokens=obs.input_tokens,
            output_tokens=obs.output_tokens,
            cost_usd=getattr(obs, "cost_usd", None),
        )
    )
    if (
        obs.state.value != "completed"
        or obs.retry_count
        or obs.provider_attempt_count != 1
        or obs.response_model != model
    ):
        raise ValueError("Unexpected model or dispatch outcome")


async def decide(state, options, question, calls):
    from generationengine.types import DecisionRequest, ChoiceDecisionQuestion
    from application_state.agent_conversation.jev_retrieval_contract import (
        MODEL,
        PROVIDER,
        validated_choice_answers,
    )
    from application_state.agent_conversation.surface_action_catalog import (
        validate_opening_action_wire,
    )
    from apps.live_control_server.services.plan_jev_dispatch import decision_client

    request = DecisionRequest(
        provider=PROVIDER,
        model=MODEL,
        max_transport_retries=0,
        state=state,
        questions=(
            ChoiceDecisionQuestion(
                name="action",
                question=question,
                options=tuple(options),
                option_descriptions=options,
            ),
        ),
    )

    async def authorize(prepared):
        validate_opening_action_wire(request, prepared.body)
        return len(calls) < BUDGET

    async def observe(event):
        return True

    client = decision_client(authorize=authorize, record=observe)
    start = perf_counter()
    try:
        result = await client.decide(request)
        record(calls, result, MODEL, perf_counter() - start)
        choice = validated_choice_answers(result, {"action"})["action"]
        if choice not in options:
            raise ValueError("Unoffered action")
        return choice
    finally:
        await client.aclose()


async def extract(state, calls):
    from generationengine import GenerationClient, TextRequest
    from generationengine.text_dispatch import TextDispatchGate
    from apps.live_control_server.services.plan_jev_writer import PlanWriterProvider
    from apps.live_control_server.services.build_jev_writer import MODEL

    instructions = """Extract exactly one relationship the user explicitly requests saving in Graph now.
Use prior discussion only to resolve the current request. The source is the subject of the fact or the role holder.
Preserve the stated direction and relation. Use a minimal lowercase snake_case verb phrase or role with _of.
Exclude instructions, articles and object references. For page edits, discussion, examples, negation,
uncertainty or multiple changes choose neither and an empty label. No writing or explanation."""
    schema = dict(
        type="object",
        properties=dict(
            source=dict(type="string", enum=["a", "b", "neither"]),
            label=dict(type="string"),
        ),
        required=["source", "label"],
        additionalProperties=False,
    )
    messages = [dict(role="user", content=json.dumps(state, ensure_ascii=False))]

    async def authorize(prepared):
        body = json.loads(prepared.body)
        return (
            len(calls) < BUDGET
            and body["input"] == messages
            and body["model"] == MODEL
            and body["instructions"] == instructions
            and prepared.url == "https://api.openai.com/v1/responses"
        )

    async def observe(event):
        return True

    provider = PlanWriterProvider(dispatch_gate=TextDispatchGate(authorize, observe))
    client = GenerationClient(text_providers={"openai": provider})
    start = perf_counter()
    try:
        result = await client.generate_structured(
            TextRequest(
                provider="openai",
                model=MODEL,
                user_prompt=json.dumps(messages),
                system_prompt=instructions,
                temperature=None,
                reasoning_effort="none",
                max_output_tokens=256,
                max_transport_retries=0,
                max_conformance_retries=0,
                json_schema=schema,
                schema_name="relationship",
            )
        )
        record(calls, result, MODEL, perf_counter() - start)
        if (
            provider.consume_completed_text(provider.actual_response, MODEL)
            != result.text
        ):
            raise ValueError("SDK output mismatch")
        data = json.loads(result.text)
        if data["source"] == "neither":
            return None
        return data["source"], data["label"]
    finally:
        await client.aclose()


async def finite(state, calls, caps):
    """Same initial intent as selective. Pick one directed user span with Jev."""
    from apps.live_control_server.services.pi_graph_connect import permitted

    names = state["objects"]
    labels = set(CORE)
    for message in [*state["previous_user_messages"], state["request"]]:
        text = message.casefold()
        for name in sorted(names.values(), key=len, reverse=True):
            text = text.replace(name.casefold(), "|")
        for chunk in re.findall(r"[a-z]+(?: +[a-z]+)*", text):
            words = chunk.split()
            for i, word in enumerate(words):
                labels.add(word + "_of")
                labels.update(
                    "_".join(words[i:j]) for j in range(i + 1, len(words) + 1)
                )
    facts = {}
    options = {"none": "None of these precisely expresses the authorized fact."}
    for label in sorted(labels):
        if permitted(caps, label):
            for subject, target in (("a", "b"), ("b", "a")):
                key = subject + "_" + label
                options[key] = (
                    f"{names[subject]} → {label.replace('_', ' ')} → {names[target]}"
                )
                facts[key] = (subject, label)
    choice = await decide(
        state,
        options,
        "Which single directed relationship should be recorded? Exclude instructions, articles and object names from the label.",
        calls,
    )
    return facts.get(choice)


async def predict(arm, state, calls):
    from apps.live_control_server.services import pi_graph_connect as graph

    if Path(graph.__file__).resolve() != PRODUCT:
        raise ValueError("Wrong product checkout")
    objects = state["objects"]
    caps = dict(
        connect=True, allowed_predicates=list(CORE), allows_custom_predicates=True
    )
    if arm == "command":
        request = SimpleNamespace(
            message=state["request"],
            surface=SimpleNamespace(surface_id="plan"),
            reviewed_step=None,
            clarification_choice=None,
            native_statement_selection=None,
            plan_requested_operation=None,
        )
        if not isinstance(graph.discover(request), graph.ConnectRequest):
            return None
        view = dict(
            completeness={},
            capabilities=caps,
            nodes=[
                dict(id=alias, presentation=dict(recorded_names=[name]))
                for alias, name in objects.items()
            ],
        )
        binding = graph.bind(request.message, view)
        if isinstance(binding, str):
            return None
        action = graph.GraphConnect(
            dict(graph=view), binding, None, None, lambda: None, None, calls
        )
        selected = await action.choose(request.message)
        for call in calls:
            call.update(
                returned_model=call["response_model"],
                elapsed_ms=call["duration_ms"],
                cost_usd=None,
                **call["usage"],
            )
        if not selected:
            return None
        source, _, label = binding
    else:
        if arm in {"selective", "finite"}:
            choice = await decide(
                state,
                dict(
                    connect="The current request authorizes recording a relationship in the World Graph.",
                    discuss="Discussion, quoted instructions, explanation, hypothetical, declined or uncertain.",
                    page="Writing or editing a document, even when the text describes a relationship.",
                ),
                "What work is authorized now?",
                calls,
            )
            if choice != "connect":
                return None
        result = (
            await finite(state, calls, caps)
            if arm == "finite"
            else await extract(state, calls)
        )
        if result is None:
            return None
        source, label = result
    if not graph.permitted(caps, label):
        raise ValueError("Invalid label")
    return [objects[source], label, objects["b" if source == "a" else "a"]]


async def capture(arm, receipt):
    output = receipt.with_suffix(".jsonl")
    with output.open("x") as stream:
        for i, (names, messages, expected) in enumerate(
            json.loads((HERE / "cases.json").read_bytes())
        ):
            calls = []
            start = perf_counter()
            row = dict(index=i, calls=calls)
            try:
                prediction = await predict(arm, request_state(names, messages), calls)
                row.update(prediction=prediction, grade=grade(prediction, expected))
            except Exception as exc:
                row.update(error=type(exc).__name__)
                raise
            finally:
                row["elapsed_ms"] = (perf_counter() - start) * 1000
                print(json.dumps(row), file=stream, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arm", choices=("command", "finite", "selective", "writer"))
    parser.add_argument("--live-providers", action="store_true")
    args = parser.parse_args()
    gate = policy()
    actual, frozen = facts(gate, args.arm)
    with gate.experiment(
        FAMILY,
        HERE / (args.arm + ".json"),
        EVIDENCE,
        actual,
        frozen,
        check=not args.live_providers,
    ) as receipt:
        if receipt:
            print(receipt, flush=True)
            asyncio.run(capture(args.arm, receipt))
        else:
            print("Preflight accepted", args.arm)


if __name__ == "__main__":
    main()
