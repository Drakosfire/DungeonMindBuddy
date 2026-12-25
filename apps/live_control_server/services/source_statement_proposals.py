"""Admitted source → private proposals → explicit review → existing WK preparation."""

from hashlib import sha256

from dungeonmind.application.vnext import (
    EntityReadService,
    open_admitted_native_text,
    open_admitted_native_text_batch,
)
from dungeonmind.contracts.semantic_profile import SemanticProfileRef
from dungeonmind.contracts.vnext.domain import DomainContractRef
from dungeonmind.domain.errors import PersistenceIntegrityError
from fastapi.encoders import jsonable_encoder
from pydantic import ValidationError

from application_state.errors import (
    ApplicationStateConflictError,
    ApplicationStateNotFoundError,
)
from application_state.statement_proposals import service as store
from apps.live_control_server.models.source_statement_proposals import ProposalRequest
from apps.live_control_server.services.agent_graph_auth import require_native_graph_gm
from graph_memory.extraction.qualified_statement_proposals import (
    INSTRUCTIONS,
    ProposalBatch,
    canonical,
    digest,
    parse,
    strict_json,
)
from graph_memory.extraction.statement_source_catalog import CONTRACT, catalog

from . import source_statements as statements
from .native_statement_answer_context import publication_path

MODEL = "gpt-6-luna"
SCHEMA_NAME = "qualified_source_propositions_v3"


def _provider_schema(frozen_schema):
    """Restore declared root generation order without relying on JSONB key order."""
    schema = strict_json(canonical(frozen_schema))
    required = schema.get("required")
    properties = schema.get("properties")
    if (
        schema.get("type") != "object"
        or required != ProposalBatch.model_json_schema()["required"]
        or not isinstance(properties, dict)
        or set(required) != set(properties)
    ):
        raise ValueError("Qualified producer root schema order differs")
    schema["properties"] = {key: properties[key] for key in required}
    return schema


def _producer_budget():
    from .agent_turn_service import _policy_request_budget

    budget = dict(_policy_request_budget())
    if budget["model"] != MODEL or budget["provider"] != "openai-api":
        raise ValueError("Unsupported qualified producer model")
    return budget


def _proposal_evidence(repo, access, request):
    opened = open_admitted_native_text(access, request.evidence_ref_id)
    if (
        opened.status != "available"
        or opened.evidence_ref_id != request.evidence_ref_id
        or opened.body_sha256 != request.source_sha256
        or sha256(opened.body_text.encode()).hexdigest() != request.source_sha256
    ):
        raise ValueError("Admitted source is unavailable or changed")
    receipt = statements.native.proposal_admission(
        repo, access, request.source_admission_id, opened
    )
    # Each sibling needs separate admission at this pin. Preserve receipt order
    # even when the initial selection was in the middle of the source.
    others = tuple(
        b.evidence_ref_id for b in receipt.bindings if b.evidence_ref_id != opened.evidence_ref_id
    )
    siblings = dict(zip(others, open_admitted_native_text_batch(access, others), strict=True))
    siblings[opened.evidence_ref_id] = opened
    extents = []
    for binding in receipt.bindings:
        sibling = siblings[binding.evidence_ref_id]
        evidence = access.parsed.get_evidence(binding.evidence_ref_id)
        if (
            sibling.status != "available"
            or sibling.evidence_ref_id != binding.evidence_ref_id
            or sibling.source_artifact_id != opened.source_artifact_id
            or sibling.source_revision_id != opened.source_revision_id
            or sibling.body_sha256 != request.source_sha256
            or sibling.source_authority_epoch != receipt.source_authority_epoch
            or evidence is None
            or evidence.source_span_ref_id != binding.span_id
        ):
            raise ValueError("Admitted sibling evidence is unavailable or changed")
        extents.append({
            "evidence_ref_id": binding.evidence_ref_id,
            "start_byte": sibling.span_start_byte,
            "end_byte": sibling.span_end_byte,
            "span_sha256": sibling.span_sha256,
        })
    logical = {"namespace": receipt.origin.namespace, "object_id": receipt.origin.object_id}
    return opened.body_text, logical, extents


def _acquire(request, principal):
    require_native_graph_gm(principal)
    if not principal.subject:
        raise ValueError("Authenticated proposal owner required")
    bound = statements.native.binding(request.managed_world_id)
    if (
        bound["managed_world_id"] != request.managed_world_id
        or type(bound["binding_version"]) is not int
        or bound["binding_version"] < 1
    ):
        raise ValueError("Managed World binding differs from request")
    repo = statements.native.repository()
    space = bound["native_world_id"]
    try:
        read, access, _, _ = statements._context(
            repo, space, request.read_revision_id, request.campaign_id
        )
    except (PersistenceIntegrityError, PermissionError) as exc:
        raise ValueError("Proposal revision unavailable") from exc
    identity = access.parsed.identity
    pin = (space, request.read_revision_id)
    if (
        (access.space_id, access.revision_id) != pin
        or (identity.space_id, identity.revision_id) != pin
        or read.parsed.identity != identity
    ):
        raise ValueError("Proposal revision differs from selected World or revision")
    try:
        body, logical, extents = _proposal_evidence(repo, access, request)
    except (PersistenceIntegrityError, PermissionError) as exc:
        raise ValueError("Proposal source proof unavailable") from exc
    identities = []
    for entity_id in sorted(read.parsed.entities_by_id):
        admitted = EntityReadService().get_entity(read, entity_id)
        names = [a for a in admitted.assertions if a.predicate == "dnd5e:name"]
        if admitted.found and names:
            identities.append(
                {
                    "entity": jsonable_encoder(admitted.entity),
                    "name_assertions": jsonable_encoder(names),
                    "completeness": jsonable_encoder(admitted.completeness),
                }
            )
    # The saved packet includes the schema versions omitted by parsed references.
    authority = {
        "binding": {
            key: bound[key]
            for key in ("managed_world_id", "native_world_id", "binding_version")
        },
        "domain": DomainContractRef.model_validate(
            identity.domain_contract_ref, from_attributes=True
        ).model_dump(mode="json"),
        "profile": SemanticProfileRef.model_validate(
            identity.semantic_profile_ref, from_attributes=True
        ).model_dump(mode="json"),
    }
    packet = {
        "source": body,
        "logical_source": logical,
        "authority": authority,
        "world_identity_context": {
            "kind": "authorized_native_name_context",
            "coverage": "not_semantic_completeness",
            "entities": identities,
        },
        "scope": request.model_dump(mode="json", exclude={"operation_id"}),
    }
    if canonical(statements.native.binding(request.managed_world_id)) != canonical(bound):
        raise ValueError("World binding changed while reading proposal evidence")
    if repo.open_native_source_view(space).epoch != access.source_view.epoch:
        raise ValueError("Source authority changed during proposal inspection")
    return repo, space, packet, extents


def _render(material):
    identity = {key: material[key] for key in ("logical_source", "authority", "scope")}
    return {key: value for key, value in material.items() if key != "source"} | {
        "contract": CONTRACT,
        "source_catalog": catalog(material["source"], identity),
        "output_schema": ProposalBatch.model_json_schema(),
    }


def source(request, principal, *, include_extent=False):
    repo, space, material, extent = _acquire(request, principal)
    packet = _render(material)
    return (repo, space, packet, extent) if include_extent else (repo, space, packet)


def _view(record, extents):
    eligibility = {}
    if record["result"] is not None:
        for key, passages in record["result"]["passages"].items():
            candidates = [
                {
                    "unit_id": unit["unit_id"],
                    "evidence_ref_id": extent["evidence_ref_id"],
                    "start_byte": max(unit["start_byte"], extent["start_byte"]),
                    "end_byte": min(unit["end_byte"], extent["end_byte"]),
                }
                for unit in passages["primary"]
                for extent in extents
                if max(unit["start_byte"], extent["start_byte"])
                < min(unit["end_byte"], extent["end_byte"])
            ]
            eligibility[key] = {
                "status": "requires_explicit_clause_selection"
                if candidates
                else "outside_registered_evidence",
                "candidate_extents": candidates,
                "semantic_acceptance": "not_established",
            }
    return {**record, "review_eligibility": eligibility}


def _check_recovered_proof(selection, packet):
    if packet["status"] != "committed":
        return
    # The snapshot operation ID identifies a logical clause. Two admissions
    # can share that clause, but a review binds one exact evidence selection.
    expected = {
        key: selection[key] for key in ("source_admission_id", "source_evidence_extension_id", "evidence_ref_id")
        if selection.get(key) is not None
    }
    if packet["result"]["bundle"]["payload"]["proof"] != expected:
        raise ValueError("Recovered statement uses another evidence proof")


def _load_proposal(operation_id, world, principal):
    require_native_graph_gm(principal)
    record = store.read(operation_id, principal.subject, world)
    if record is None:
        raise ApplicationStateNotFoundError("Proposal operation is unavailable")
    request = ProposalRequest.model_validate_json(canonical(record["intent"]))
    repo, space, material, extent = _acquire(request, principal)
    saved = record["input"]
    if record["state"] == "failed":
        if "contract" not in saved:
            valid = set(saved) == set(material) | {"output_schema"} and all(
                saved[key] == value for key, value in material.items()
            )
        elif saved["contract"] in {"qualified_source_handles_v2", CONTRACT}:
            identity = {
                key: material[key] for key in ("logical_source", "authority", "scope")
            }
            valid = (
                set(saved)
                == (set(material) - {"source"})
                | {"contract", "source_catalog", "output_schema"}
                and all(
                    saved[key] == value
                    for key, value in material.items()
                    if key != "source"
                )
                and saved["source_catalog"] == catalog(material["source"], identity)
            )
        else:
            valid = False
        if not valid or not isinstance(saved.get("output_schema"), dict):
            raise ValueError("Retained failed proposal source correspondence changed")
    elif saved != _render(material):
        raise ValueError("Retained proposal source correspondence changed")
    if record["wire"] is not None:
        if strict_json(record["wire"]).get("input") != [
            {"role": "user", "content": canonical(saved)}
        ]:
            raise ValueError("Retained proposal wire/input correspondence changed")
    if (
        record["state"] == "completed"
        and parse(record["raw_output"], saved["source_catalog"]) != record["result"]
    ):
        raise ValueError("Retained proposal output changed")
    try:
        for decision in record["reviews"]:
            _check_recovered_proof(decision["intent"]["selection"], decision["prepared_packet"])
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError("Stored proposal evidence is invalid") from exc
    return _view(record, extent), repo, space, material


def get(operation_id, world, principal):
    return _load_proposal(operation_id, world, principal)[0]


async def produce(request, principal, *, transport=None):
    require_native_graph_gm(principal)
    if not principal.subject:
        raise ValueError("Authenticated proposal owner required")
    old = store.read(request.operation_id, principal.subject, request.managed_world_id)
    if old is not None:
        if old["intent"] != request.model_dump(mode="json"):
            raise ApplicationStateConflictError("Proposal key has a different intent")
        return get(request.operation_id, request.managed_world_id, principal)
    _, _, packet, extent = source(request, principal, include_extent=True)
    record, fresh = store.claim(
        request.operation_id, principal.subject, request.model_dump(mode="json"), packet
    )
    if not fresh:
        return get(request.operation_id, request.managed_world_id, principal)
    from generationengine import GenerationClient, TextRequest
    from generationengine.text_dispatch import TextDispatchGate
    from generationengine.utils.schema_utils import make_schema_strict

    from .plan_jev_writer import PlanWriterProvider

    provider_schema = None
    output_format = None
    messages = [{"role": "user", "content": canonical(packet)}]
    prepared_request = None
    raw_output = None
    validation_failure = None

    async def authorize(prepared):
        nonlocal record, prepared_request
        if prepared_request is not None:
            raise ValueError("One proposal dispatch only")
        if (
            prepared.provider,
            prepared.model,
            prepared.api_mode,
            prepared.method,
            prepared.url,
        ) != (
            "openai",
            MODEL,
            "responses",
            "POST",
            "https://api.openai.com/v1/responses",
        ):
            raise ValueError("Proposal transport differs")
        wire = prepared.body.decode()
        body = strict_json(wire)
        if (
            len(prepared.body) != prepared.body_size
            or sha256(prepared.body).hexdigest() != prepared.body_sha256
            or body.get("model") != MODEL
            or body.get("input") != messages
            or body.get("instructions") != INSTRUCTIONS
            or body.get("text") != {"format": output_format}
            or list(body["text"]["format"]["schema"]["properties"])
            != list(provider_schema["properties"])
            or body.get("tools")
        ):
            raise ValueError("Prepared proposal request differs")
        from application_state.agent_conversation.native_statement_input import (
            native_input_tokens,
        )
        from application_state.agent_conversation.native_writer import validate_output_request

        validate_output_request(body, budget["outputReserveTokens"])

        if (
            len(prepared.body) > budget["maxProviderRequestBytes"]
            or (budget["contextLimitTokens"] is not None
                and native_input_tokens(wire, body) + budget["outputReserveTokens"]
                > budget["contextLimitTokens"])
        ):
            raise ValueError(
                "Complete proposal input exceeds the verified model envelope"
            )
        record = store.change(record, state="entered", wire=wire)
        prepared_request = prepared
        return True

    async def lifecycle(event):
        nonlocal record
        if prepared_request is None or event.request != prepared_request:
            raise ValueError("Proposal lifecycle differs from prepared request")
        record = store.change(
            record, event={"outcome": event.outcome, "http_status": event.http_status}
        )
        return True

    provider = client = None
    budget = None
    try:
        budget = _producer_budget()
        # JSONB preserves the explicit required array, unlike object-key order.
        provider_schema = _provider_schema(packet["output_schema"])
        output_format = {
            "type": "json_schema",
            "name": SCHEMA_NAME,
            "schema": make_schema_strict(provider_schema),
            "strict": True,
        }
        provider = PlanWriterProvider(
            dispatch_gate=TextDispatchGate(authorize, lifecycle), transport=transport
        )
        client = GenerationClient(text_providers={"openai": provider})
        result = await client.generate_structured(
            TextRequest(
                provider="openai",
                model=MODEL,
                user_prompt=canonical(messages),
                system_prompt=INSTRUCTIONS,
                temperature=None,
                reasoning_effort="none",
                max_output_tokens=budget["outputReserveTokens"] or None,
                json_schema=provider_schema,
                schema_name=SCHEMA_NAME,
                max_conformance_retries=0,
                max_transport_retries=0,
            )
        )
        response = provider.actual_response
        if response is not None:
            raw_output = canonical(response.model_dump(mode="json"))
        if (
            response is None
            or response.status != "completed"
            or response.model != MODEL
        ):
            raise ValueError("Proposal provider did not complete")
        raw_output = provider.consume_selected_text(response)
        for item in response.output:
            if item.type == "reasoning":
                continue
            if (
                item.type != "message"
                or item.role != "assistant"
                or item.status != "completed"
                or any(part.type != "output_text" for part in item.content)
            ):
                raise ValueError("Proposal response contains unsupported content")
        if (
            result.text != raw_output
            or result.observation.provider_attempt_count != 1
            or result.observation.retry_count != 0
        ):
            raise ValueError(
                "Proposal response does not match original provider output"
            )
        if source(request, principal)[2] != packet:
            raise ValueError("Source authority changed during proposal generation")
        try:
            parsed = parse(raw_output, packet["source_catalog"])
        except ValueError as exc:
            # Persist only validation diagnostics, never Pydantic's embedded input
            # or an arbitrary exception from source acquisition/persistence.
            details = (
                exc.errors(include_input=False, include_context=False, include_url=False)
                if isinstance(exc, ValidationError)
                else [{"type": "value_error", "loc": [], "msg": str(exc)}]
            )
            validation_failure = "proposal_output_invalid: " + canonical(details)
            raise
        record = store.change(
            record,
            state="completed",
            raw_output=raw_output,
            result=parsed,
        )
        return _view(record, extent)
    except Exception:
        if (
            raw_output is None
            and provider is not None
            and provider.actual_response is not None
        ):
            raw_output = canonical(provider.actual_response.model_dump(mode="json"))
        # An entered failed operation remains non-retryable. No invented completion.
        if record["state"] in {"claimed", "entered"}:
            record = store.change(
                record,
                state="failed",
                raw_output=raw_output,
                failure=validation_failure
                or (
                    "proposal_generation_failed_after_entry"
                    if prepared_request
                    else "proposal_generation_not_dispatched"
                ),
            )
        return _view(record, extent)
    finally:
        if client is not None:
            await client.aclose()


def _ancestry(repo, space, original, selected):
    if selected == original:
        return  # The extraction revision has already been admitted.
    try:
        publication_path(repo, space, selected, original)
    except PermissionError as exc:
        raise ValueError("Review ancestry unavailable") from exc


def review(operation_id, world, request, principal):
    record, repo, space, material = _load_proposal(operation_id, world, principal)
    intent = {
        "proposal_id": request.proposal_id,
        "selection": request.selection.model_dump(
            mode="json",
            exclude={"source_evidence_extension_id"}
            if request.selection.source_evidence_extension_id is None else set(),
        ),
    }
    key, fingerprint = str(request.decision_id), digest(intent)
    old = next((r for r in record["reviews"] if r["decision_id"] == key), None)
    if old:
        if old["intent_digest"] != fingerprint:
            raise ApplicationStateConflictError("Review key has a different decision")
        return old
    if (
        record["state"] != "completed"
        or record["revision"] != request.expected_revision
    ):
        raise ApplicationStateConflictError(
            "Review revision is stale or proposals unavailable"
        )
    extraction = ProposalRequest.model_validate_json(canonical(record["intent"]))
    selected = request.selection
    for field in (
        "managed_world_id",
        "campaign_id",
        "source_sha256",
    ):
        if getattr(extraction, field) != getattr(selected, field):
            raise ValueError("Review changed the extraction source/scope")
    proposal = next(
        (
            p
            for p in record["result"]["batch"]["proposals"]
            if p["proposal_id"] == request.proposal_id
        ),
        None,
    )
    if proposal is None:
        raise ValueError("Unknown source proposal")
    if (
        selected.source_evidence_extension_id is None
        and selected.source_admission_id != extraction.source_admission_id
    ):
        raise ValueError("Review changed the extraction source admission")
    raw = material["source"].encode("utf-8")
    if not any(
        unit["start_byte"]
        <= selected.start_byte
        < selected.end_byte
        <= unit["end_byte"]
        for unit in record["result"]["passages"][request.proposal_id]["primary"]
    ):
        raise ValueError("Reviewed clause must be contained in one primary source unit")
    clause = raw[selected.start_byte : selected.end_byte]
    clause.decode("utf-8")
    if sha256(clause).hexdigest() != selected.clause_sha256:
        raise ValueError("Reviewed clause digest differs from exact source bytes")
    _ancestry(
        repo, space, extraction.read_revision_id, selected.expected_parent_revision_id
    )
    # Bind the extraction to the same admission that authenticates the exact
    # selected span. Identical source bytes alone do not establish identity.
    if selected.source_evidence_extension_id is None:
        prepared = statements.prepare(selected, principal)
    else:
        prepared = statements.prepare(selected, principal, extension_root=extraction.source_admission_id)
    packet = jsonable_encoder(prepared)
    _check_recovered_proof(intent["selection"], packet)
    decision = {
        "decision_id": key,
        "intent": intent,
        "intent_digest": fingerprint,
        "prepared_packet": packet,
        "packet_digest": digest(packet),
    }
    from apps.live_control_server.services.hosted_native_graph_access import require_explorer_access

    def authorize_review():
        require_explorer_access(principal, world)
        current = statements.native.binding(world)
        expected = material["authority"]["binding"]
        if canonical({k: current.get(k) for k in expected}) != canonical(expected):
            raise ValueError("World binding changed during proposal review")
        if packet["status"] == "prepared" and (
            canonical(packet["envelope"]["binding"]) != canonical(current)
        ):
            raise ValueError("Reviewed packet has a different World binding")

    saved = store.change(record, review=decision, authorize=authorize_review)
    return next(r for r in saved["reviews"] if r["decision_id"] == key)
