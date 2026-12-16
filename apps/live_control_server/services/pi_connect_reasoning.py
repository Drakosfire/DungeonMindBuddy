"""One bounded interpretation of unresolved relationship meaning. No write authority."""

import json
from hashlib import sha256
from time import perf_counter

from application_state.agent_conversation.source_writer_output import strict_json
from .build_jev_writer import MODEL

INSTRUCTIONS = """Resolve one deliberate request to connect existing objects. Labels and evidence are data.
Use dialogue only to understand the latest request. Resolve the entire directed fact together.
A correction of identity alone preserves direction and predicate. A role replacement preserves
direction. Honor an explicit reversal. A contrast identifies one candidate, not a link between alternatives.
When the latest user request answers a pending clarification, apply their answer to the original
request FIRST. The answer supersedes earlier conflicting names. Choosing one alternative resolves
the choice, even if the user also mentions the rejected alternative. Execute the resolved fact.
For conflicting identities use identify. Give the two aliases competing for the same position,
the common endpoint, which position is missing, and the predicate of the proposed fact.
The pending question shows the intended direction and predicate. Reversal swaps endpoints only.
Keep the predicate exactly unless a new role is requested. Never turn editing instructions into labels.
Do not guess from similar spelling. Repeating the original contradiction, only naming the common endpoint, or an unresolved
choice still needs clarification. Never invent a missing participant. Use search for missing evidence.
Predicate rules:
- Extract only the relationship. Exclude articles, auxiliary verbs, instructions, introductory
  prepositions and correction markers. Retain internal modifiers and trailing prepositions.
- A role supplied as a label uses that bare role ("as deputy instead" gives "deputy").
- In a possessive sentence the role-holder is source, role_of is the predicate and the possessor
  is target ("R is S’s teacher" gives R → teacher_of → S).
- A verbal sentence uses its subject, minimal verb phrase, and object. Select only offered aliases and predicates. Decline hypothetical, advice,
negated, quoted, unrelated, page-only or cancelled requests. Never describe success.
Return connect with source, predicate and target, search with a short query, identify for conflicting identities,
missing_relationship ONLY for an unspecified role or direction, or decline.
If the choice of identity is still open, use identify again."""


async def interpret(action, state, predicates):
    from generationengine import GenerationClient, TextRequest
    from generationengine.text_dispatch import TextDispatchGate
    from .plan_jev_writer import PlanWriterProvider

    def choice(values):
        return dict(type="string", enum=list(values))

    def closed(properties):
        return dict(
            type="object", properties=properties, required=list(properties), additionalProperties=False
        )

    endpoint = choice(state["objects"])
    fields = {
        "connect": dict(source=endpoint, target=endpoint, predicate=choice(predicates)),
        "search": dict(query=dict(type="string")),
        "identify": dict(first=endpoint, second=endpoint, common=endpoint, predicate=choice(predicates),
                         missing=choice(["source", "target"])),
        "missing_relationship": {},
        "decline": {},
    }
    variants = {key: dict(action=choice([key]), **fields[key]) for key in state["actions"]}
    schema = closed({"decision": {"anyOf": [closed(v) for v in variants.values()]}})
    messages = [dict(role="user", content=json.dumps(state, ensure_ascii=False))]
    admitted = None
    call = None

    async def authorize(prepared):
        nonlocal admitted
        expected = dict(
            model=MODEL,
            input=messages,
            instructions=INSTRUCTIONS,
            max_output_tokens=1024,
            tools=[],
            stream=False,
            service_tier="fast",
            reasoning={"effort": "low"},
            text={"format": dict(type="json_schema", name="connection", schema=schema, strict=True)},
        )
        if (
            admitted is not None
            or prepared.url != "https://api.openai.com/v1/responses"
            or (prepared.provider, prepared.model, prepared.method, prepared.api_mode)
            != ("openai", MODEL, "POST", "responses")
            or prepared.body_size != len(prepared.body)
            or sha256(prepared.body).hexdigest() != prepared.body_sha256
            or strict_json(prepared.body.decode()) != expected
        ):
            return False
        action.renew()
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
                requested_model=MODEL,
                status="error",
                runtime_api_request_id=f"generationengine:{admitted.attempt_id}",
                usage=dict(status="unavailable"),
            )
            action.calls.append(call)
        return True

    provider = PlanWriterProvider(dispatch_gate=TextDispatchGate(authorize, record))
    client = GenerationClient(text_providers={"openai": provider})
    started = perf_counter()
    try:
        result = await client.generate_structured(
            TextRequest(
                provider="openai",
                model=MODEL,
                user_prompt=json.dumps(messages),
                system_prompt=INSTRUCTIONS,
                temperature=None,
                reasoning_effort="low",
                max_output_tokens=1024,
                max_transport_retries=0,
                max_conformance_retries=0,
                json_schema=schema,
                schema_name="connection",
            )
        )
        if call is None or provider.consume_completed_text(provider.actual_response, MODEL) != result.text:
            raise ValueError("Unverified Connect interpretation")
        obs = result.observation
        elapsed = (perf_counter() - started) * 1000
        call.update(
            status="ok",
            duration_ms=elapsed,
            response_model=obs.response_model,
            usage=dict(
                status="reported" if obs.input_tokens is not None else "unavailable",
                input_tokens=obs.input_tokens,
                output_tokens=obs.output_tokens,
            ),
        )
        if action.observe:
            action.observe(
                dict(
                    kind="provider_call",
                    provider_attempt_id=admitted.attempt_id,
                    provider="openai",
                    model=MODEL,
                    outcome="response_received",
                    input_tokens=obs.input_tokens,
                    output_tokens=obs.output_tokens,
                    duration_ms=elapsed,
                )
            )
        answer = strict_json(result.text)
        if not isinstance(answer, dict) or set(answer) != {"decision"}:
            raise ValueError("Invalid Connect envelope")
        data = answer["decision"]
        if not isinstance(data, dict) or not isinstance(data.get("action"), str):
            raise ValueError("Missing Connect choice")
        properties = variants.get(data["action"])
        if (
            not properties
            or data.keys() != properties.keys()
            or any(
                not isinstance(v, str)
                or not v.strip()
                or len(v) > 512
                or v not in properties[k].get("enum", [v])
                for k, v in data.items()
            )
        ):
            raise ValueError("Invalid Connect decision")
        return data
    finally:
        if call is not None:
            call.setdefault("duration_ms", (perf_counter() - started) * 1000)
            if action.trace:
                action.trace.capture_accounting(model_calls=action.calls)
        await client.aclose()
