"""Private B03 readback. No model calls, historical answers or oracle access."""

from hashlib import sha256

from evals.buddy_benchmark.context_capture import validate_context_packet
from evals.buddy_benchmark.retrieval_oracle import _writer_evidence
from .retrieval_inputs import HEAD
from .retrieval_routes import WORLD


def _authority(value):
    if (
        value.managed_world_id,
        value.native_world_id,
        value.revision_id,
        value.acquisition_epoch,
    ) != (WORLD, WORLD, HEAD, 1441):
        raise ValueError("B03 authority drift")


def _span(artifact, revision, body, start, end, text):
    raw = text.encode()
    if not (0 <= start < end and end - start == len(raw)):
        raise ValueError("Invalid B03 byte span")
    return dict(
        artifact=artifact,
        revision=revision,
        body_sha256=body,
        start=start,
        end=end,
        excerpt_sha256=sha256(raw).hexdigest(),
    )


def passage(row, support, body):
    source = support.catalog.source.revision
    raw = body.encode()
    excerpt = support.read.excerpt
    outer = excerpt.section
    section, text = support.passage()
    start, end = section.byte_start, section.byte_end
    if (
        support.handle != row["excerpt_handle"]
        or text != row["text"]
        or sha256(raw).hexdigest() != source.content_sha256
        or not 0 <= outer.byte_start <= start < end <= outer.byte_end <= len(raw)
        or raw[outer.byte_start : outer.byte_end] != excerpt.text.encode()
        or raw[start:end] != text.encode()
    ):
        raise ValueError("B03 passage differs from the exact selected bytes")
    proof = _span(
        source.source_artifact_id,
        source.source_revision_id,
        source.content_sha256,
        start,
        end,
        text,
    )
    return dict(
        kind="passage",
        handle=support.handle,
        event=str(support.read.event_id),
        proofs=[proof],
        whole=start == 0 and end == len(raw),
    )


def assertion(handle, observed, read, reopened):
    from application_state.agent_conversation.native_plan_assertions import (
        NativePlanAssertionReadV2,
        compact_assertion_read,
    )

    retained = (
        compact_assertion_read(reopened)
        if type(read) is NativePlanAssertionReadV2
        else reopened
    )
    if retained != read or not reopened.spans:
        raise ValueError("B03 assertion support changed")
    proofs = []
    for s in reopened.spans:
        if not hasattr(s, "text"):
            raise ValueError("B03 requires text-backed assertions")
        proof = _span(
            s.source_artifact_id,
            s.source_revision_id,
            s.body_sha256,
            s.start_byte,
            s.end_byte,
            s.text,
        )
        if proof["excerpt_sha256"] != s.span_sha256:
            raise ValueError("B03 assertion bytes changed")
        proofs.append(proof)
    return dict(
        kind="native_assertions",
        handle=handle,
        event=str(observed.event_id),
        proofs=proofs,
    )


def _assertions(turn, prefix, items, principal):
    from application_state.agent_conversation.native_execution import (
        effective_native_query,
    )
    from apps.live_control_server.services.native_graph_reads import (
        reopen_context,
        read_selected,
    )

    if not items:
        return
    query = effective_native_query(turn.graph_context_receipt, prefix)
    _authority(query.authority)
    context = reopen_context(query, principal)
    grants = {e.event_id: e for e in prefix.events}
    groups = {}
    for handle, observed, read in items:
        groups.setdefault(observed.authorization_event_id, []).append(
            (handle, observed, read)
        )
    for key, group in groups.items():
        grant = grants[key]
        ids = tuple(r.assertion.assertion_id for _, _, r in group)
        if len(set(ids)) != len(ids) or not set(ids) <= set(grant.assertion_ids):
            raise ValueError("Unbound B03 assertion")
        # Limit the original grant to the writer's subset. Never extend it.
        selected = grant.model_copy(update={"assertion_ids": ids})
        fresh, unavailable = read_selected(
            context, selected, principal, historical_view=True
        )
        if unavailable:
            raise ValueError("Unavailable B03 assertion")
        for item, opened in zip(group, fresh, strict=True):
            yield assertion(*item, opened)


def _evidence(packet, prefix):
    # Older saved Plan prose predates relationship labels. Use the product's
    # version discriminator and still require the exact authorization hash.
    from application_state.agent_conversation.native_evidence_view import (
        PLAN_EVIDENCE_HEADING,
        plan_frame_for_prose,
    )
    from application_state.agent_conversation.native_writer import (
        model_frame,
        read_evidence_records,
    )
    from application_state.agent_conversation.types import canonical_sha256

    turn = packet["turn"]
    if turn.graph_context_receipt.work_context.surface_id != "plan":
        frame, _, records = _writer_evidence(packet)
        return frame, records
    (content,) = [
        m["content"]
        for m in packet["payload"]["input"]
        if isinstance(m.get("content"), str)
        and m["content"].startswith(PLAN_EVIDENCE_HEADING)
    ]
    host = model_frame(turn.graph_context_receipt, prefix, passages_only=True)
    frame = plan_frame_for_prose(host, content)
    if canonical_sha256(frame) != packet["authorization"].frame_sha256:
        raise ValueError("B03 Plan evidence frame mismatch")
    return frame, read_evidence_records(prefix, frame, passages_only=True)


def reopen(ready, prepared, terminal):
    """Reopen one authorized packet against the caller's audited, read-only lab."""
    import os
    from evals.buddy_benchmark.cohort_capture import (
        CORE_DSN,
        APP_DSN,
        require_read_only_core,
        readonly,
    )
    from .retrieval_capture import loopback
    from apps.live_control_server.services.agent_graph_auth import NativeGraphPrincipal
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import (
        prepare_native_source_context,
        read_native_corpus_member,
    )

    loopback(os.environ[APP_DSN])
    loopback(os.environ[CORE_DSN])
    require_read_only_core(os.environ[CORE_DSN])
    from .retrieval_inputs import graph

    with readonly(os.environ[CORE_DSN]) as conn:
        graph(conn)
    packet = validate_context_packet(ready, prepared, terminal, writer_transport=True)
    turn = packet["turn"]
    if turn.world_id != WORLD:
        raise ValueError("Unexpected B03 World")
    execution = turn.graph_context_execution
    prefix = execution.model_copy(
        update={"events": execution.events[: packet["authorization"].sequence]}
    )
    frame, records = _evidence(packet, prefix)
    if records["native_statements"]:
        raise ValueError("B03 statement readback unsupported")
    principal = NativeGraphPrincipal("local_operator", "gm", "local_session")
    context = None
    rows = []
    for row, support in zip(
        frame["native_body_evidence"]["excerpts"], records["body_excerpts"], strict=True
    ):
        authority = support.catalog.authority
        _authority(authority)
        if context is None:
            context = prepare_native_source_context(
                managed_world_id=WORLD, principal=principal, revision_id=HEAD
            )
        body = read_native_corpus_member(
            authority=authority,
            member=support.catalog.source,
            principal=principal,
            prepared=context,
        )
        if body is None:
            raise ValueError("Unavailable B03 source")
        rows.append(passage(row, support, body))
    rows.extend(_assertions(turn, prefix, records["native_assertions"], principal))
    if len({(r["kind"], r["handle"]) for r in rows}) != len(rows):
        raise ValueError("Duplicate B03 evidence handle")
    return dict(
        turn_id=str(turn.turn_id),
        frame=packet["authorization"].frame_sha256,
        body=prepared["body_sha256"],
        rows=rows,
    )


# Historical regression only. These receipts cannot qualify new requests.
ARCHIVES = {
    "saved-build": "c34d07736850fbf87fb3aca8ce91aa565e127f7309eb4f7965ca4fd83a34324b",
    "world-build": "4fefe0c7de570c6935648bca64fb508c83e1594b28e3ad6d7de05beca0636159",
    "world-plan": "0b8612a45a5aa887cecadfdc8a9368ca9983e2456f0eedd1fd99ea996f0c10f7",
    "saved-plan": "5e27496389901ba699ffc9e3540652a0112da9b93d9c210c8262890710ec5b5f",
}


def _index(rows):
    by_key = {}
    for row in rows:
        key = row["kind"], row["handle"]
        if key in by_key or not row["proofs"]:
            raise ValueError("Duplicate or empty readback")
        by_key[key] = [
            tuple(
                span[k]
                for k in (
                    "artifact",
                    "revision",
                    "body_sha256",
                    "start",
                    "end",
                    "excerpt_sha256",
                )
            )
            for span in row["proofs"]
        ]
    return by_key


def _archive_origin(route, work):
    from .retrieval_inputs import DOCUMENTS

    saved = route.startswith("saved-")
    surface = route.split("-")[1]
    if work["surface_id"] != (surface if saved else "world") or (
        not saved and work["origin_surface_id"] != surface
    ):
        raise ValueError("Historical route mismatch")
    if saved:
        plan = surface == "plan"
        obj, _, revision, n, content = DOCUMENTS[0 if plan else 1]
        basis = work["plan_basis" if plan else "source_basis"]
        if (
            basis["world_id"] != WORLD
            or basis["document_id"] != obj
            or basis["content_sha256"] != content
            or basis["object_revision" if plan else "registry_revision"] != revision
            or (plan and basis["revision_n"] != n)
        ):
            raise ValueError("Historical saved work mismatch")


def historical(route, folder, cases):
    """Compare every offered handle and its ordered spans to one historical ledger."""
    import json
    from .retrieval_inputs import CASES, digest

    raw = (folder / "fresh-citation-readback.jsonl").read_bytes()
    if sha256(raw).hexdigest() != ARCHIVES[route] or digest(cases) != CASES:
        raise ValueError("Unexpected historical B03 inputs")
    archived = {c["id"]: [] for c in cases}
    for line in raw.splitlines():
        row = json.loads(line)
        archived[row["question"]].append(row)
    packets = {}
    for case in cases:
        key = case["id"]
        d = folder / key / key
        ready, request, terminal = [
            json.loads((d / (name + ".json")).read_bytes())
            for name in ("context-ready", "context-request", "context-stop")
        ]
        _archive_origin(
            route, terminal["turn"]["graph_context_receipt"]["work_context"]
        )
        if terminal["turn"]["user_text"] != case["question"]:
            raise ValueError("Historical question mismatch")
        result = reopen(ready, request, terminal)
        if not archived[key] or _index(result["rows"]) != _index(archived[key]):
            raise ValueError(f"Changed historical B03 support on {key}")
        packets[key] = result
    return packets
