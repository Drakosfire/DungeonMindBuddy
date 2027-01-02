"""One scoped, metered structured call for arguments after an action is selected."""
import json
from hashlib import sha256
from time import perf_counter

from application_state.agent_conversation.source_writer_output import strict_json
from .build_jev_writer import MODEL


async def resolve_arguments(action, state, *, instructions, schema, name, effort, validate,
                            evidence=None, turn=None, document_writer=None,
                            describe=None):
    from generationengine import GenerationClient, TextRequest
    from generationengine.text_dispatch import TextDispatchGate
    from .plan_jev_writer import PlanWriterProvider

    # World action calls belong to the writer admitted for this turn.
    # Do not re-read mutable settings between the decision and its effect.
    model = MODEL
    if name in ("create_document", "create_adventure", "edit_document", "undo_document", "search_loose_ends", "suggest_loose_ends", "search_corpus_catalog"):
        from application_state.agent_conversation.types import GraphProviderRoleTargetV1

        writer = GraphProviderRoleTargetV1.model_validate(document_writer)
        if writer.provider != "openai" or writer.api_mode != "responses":
            raise ValueError("World action arguments require the admitted OpenAI writer")
        model = writer.model
    elif document_writer is not None:
        raise ValueError("World writer outside its registered action")
    # Large anchor maps can add thousands of spaces around JSON separators.
    # Preserve whitespace inside the Markdown and every anchor value.
    anchored_edit = name == "edit_document" and "anchors" in state.get("document", {})
    content = json.dumps(state, ensure_ascii=False, separators=(",", ":") if anchored_edit else None)
    messages = [dict(role="user", content=content)]
    if (evidence is None) != (turn is None):
        raise ValueError("Native evidence dispatch requires a registered turn")
    admitted = None
    call = None

    async def authorize(prepared):
        nonlocal admitted
        expected = dict(
            model=model,
            input=messages,
            instructions=instructions,
            tools=[],
            stream=False,
            service_tier="fast",
            reasoning={"effort": effort},
            text={"format": dict(type="json_schema", name=name, schema=schema, strict=True)},
        )
        if turn is not None:
            from .world_experiment import review_prompt, review_limits
            limits = review_limits(evidence.trace)
            expected.update(max_output_tokens=limits.output_tokens, reasoning={"effort": limits.effort})
            expected["instructions"], read = review_prompt(evidence.trace)
            frames = [m.model_dump() for m in turn.messages]
            for exchange in turn.history:
                frames.extend([dict(type="function_call", **exchange.call.model_dump()),
                    dict(type="function_call_output", call_id=exchange.call.call_id, output=exchange.output)])
            expected.update(input=frames, tools=[dict(type="function", strict=True, **read)],
                            store=False, parallel_tool_calls=False)
        if (
            admitted is not None
            or prepared.url != "https://api.openai.com/v1/responses"
            or (prepared.provider, prepared.model, prepared.method, prepared.api_mode)
            != ("openai", model, "POST", "responses")
            or prepared.body_size != len(prepared.body)
            or sha256(prepared.body).hexdigest() != prepared.body_sha256
            or strict_json(prepared.body.decode()) != expected
        ):
            return False
        action.renew()
        if evidence is not None:
            evidence.admit(prepared)
        admitted = prepared
        return True

    async def record(event):
        nonlocal call
        if admitted is None or event.request != admitted:
            return False
        if event.outcome == "sending":
            if call is not None:
                return False
            call = dict(
                provider="openai",
                requested_model=model,
                request_summary={"reasoning_effort": effort},
                status="error",
                runtime_api_request_id=f"generationengine:{admitted.attempt_id}",
                usage=dict(status="unavailable"),
            )
            action.calls.append(call)
        if evidence is not None:
            evidence.record(event)
        return True

    gate = TextDispatchGate(authorize, record)
    client = None
    started = perf_counter()
    result = None
    try:
        if turn is not None:
            from generationengine.tool_turn import ToolCall, generate_tool_turn
            result = await generate_tool_turn(turn, gate=gate, **evidence.options)
            if call is None:
                raise ValueError("Unbound native call")
            if isinstance(result.output, ToolCall):
                evidence.native_call = result.output
                raw = result.output.model_dump_json()
            else:
                raw = result.output
        else:
            provider = PlanWriterProvider(dispatch_gate=gate)
            client = GenerationClient(text_providers={"openai": provider})
            result = await client.generate_structured(
                TextRequest(
                    provider="openai",
                    model=model,
                    user_prompt=json.dumps(messages),
                    system_prompt=instructions,
                    temperature=None,
                    reasoning_effort=effort,
                    max_transport_retries=0,
                    max_conformance_retries=0,
                    json_schema=schema,
                    schema_name=name,
                )
            )
            if call is None:
                raise ValueError("Unverified action interpretation")
            raw = result.text
        obs = result.observation
        elapsed = (perf_counter() - started) * 1000
        call.update(
            duration_ms=elapsed,
            response_model=obs.response_model,
            usage=dict(
                status="reported" if obs.input_tokens is not None else "unavailable",
                input_tokens=obs.input_tokens,
                output_tokens=obs.output_tokens,
            ),
        )
        # Preserve reported usage even when the provider answered with the
        # wrong model. The attempt remains failed until its identity checks pass.
        if turn is None and provider.consume_completed_text(provider.actual_response, model) != result.text:
            raise ValueError("Unverified action interpretation")
        call["status"] = "ok"
        answer = strict_json(raw)
        if evidence is not None:
            return evidence.accept(admitted, raw, answer, call)
        from .provider_transcript import application_step
        try:
            data, fields = validate(answer)
        except Exception:
            application_step(admitted.attempt_id, name, "Argument validation failed")
            raise
        outcome = "No arguments accepted" if data is None else "Arguments accepted"
        if describe is not None:
            try:
                outcome = describe(data)
            except Exception:
                outcome = "Interpretation label unavailable"
        application_step(admitted.attempt_id, name, outcome)
        if action.observe:
            action.observe(
                dict(
                    kind="provider_call",
                    provider_attempt_id=admitted.attempt_id,
                    provider="openai", **fields,
                    model=model,
                    outcome="response_received",
                    input_tokens=obs.input_tokens,
                    output_tokens=obs.output_tokens,
                    duration_ms=elapsed,
                )
            )
        return data
    except BaseException as exc:
        if evidence is not None:
            if call is not None:
                call.setdefault("duration_ms", (perf_counter() - started) * 1000)
            evidence.rejected(call, result.observation if result is not None else getattr(exc, "observation", None))
        raise
    finally:
        if call is not None:
            call.setdefault("duration_ms", (perf_counter() - started) * 1000)
            if action.trace:
                action.trace.capture_accounting(model_calls=action.calls)
        if client is not None:
            await client.aclose()


async def decide_arguments(action, request, project):
    """One Jev decision over an offered argument set with scoped dispatch accounting."""
    from application_state.agent_conversation.jev_retrieval_contract import MODEL, PROVIDER, validated_choice_answers
    from application_state.agent_conversation.surface_action_catalog import validate_opening_action_wire

    from .plan_jev_dispatch import decision_client
    admitted = None
    prior_calls = len(action.calls)

    async def authorize(prepared):
        nonlocal admitted
        if admitted is not None:
            return False
        validate_opening_action_wire(request, prepared.body)
        action.renew()
        admitted = prepared
        return True

    async def record(event):
        if admitted is None or event.request != admitted:
            return False
        if event.outcome == "sending":
            action.calls.append(dict(provider=PROVIDER, requested_model=MODEL, status="error",
                runtime_api_request_id=f"generationengine:{admitted.attempt_id}", usage=dict(status="unavailable")))
        return True

    client = decision_client(authorize=authorize, record=record, transport=action.transport, trace=action.trace,
                             api_key=getattr(action, "api_key", None))
    start = perf_counter()
    try:
        result = await client.decide(request)
        duration_ms = (perf_counter() - start) * 1000
        observation = result.observation
        action.calls[-1].update(status="ok", duration_ms=duration_ms, response_model=observation.response_model,
            usage=dict(status="reported" if observation.input_tokens is not None else "unavailable",
                       input_tokens=observation.input_tokens, output_tokens=observation.output_tokens))
        answers = validated_choice_answers(result, {q.name for q in request.questions})
        if any(answers[q.name] not in q.options for q in request.questions):
            raise ValueError("Unoffered argument decision")
        evidence = project(answers, result)
        if action.observe:
            action.observe(dict(kind="provider_call", **evidence, provider_attempt_id=admitted.attempt_id,
                              provider=PROVIDER, model=observation.response_model or MODEL,
                              outcome="response_received", input_tokens=observation.input_tokens,
                              output_tokens=observation.output_tokens, duration_ms=duration_ms))
        return answers
    finally:
        if len(action.calls) > prior_calls:
            action.calls[-1].setdefault("duration_ms", (perf_counter() - start) * 1000)
            if action.trace:
                action.trace.capture_accounting(model_calls=action.calls)
        await client.aclose()
