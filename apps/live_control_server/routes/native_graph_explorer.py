"""Authenticated selected-managed-World native graph explorer routes."""

from collections import OrderedDict
from dataclasses import dataclass, replace
from functools import partial
from gzip import compress
from threading import Lock
from hashlib import sha256
from itertools import count
import re
from time import perf_counter, time_ns
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic_core import to_json
from starlette.background import BackgroundTask

from application_state.world_catalog.service import reuse_world_read_connection

from apps.live_control_server.integrations.dungeonmind.native_registry_source import GraphProvenanceProof
from apps.live_control_server.models.native_graph_explorer import (
    NativeGraphExplorerFindRequest,
    NativeGraphPathsRequest,
    NativeGraphExplorerGraphRequest,
    NativeGraphExplorerMentionSearch,
    NativeGraphExplorerLookupRequest,
    NativeGraphExplorerOperationRequest,
    NativeGraphExplorerPrepareRequest,
    NativeGraphExplorerWorldRequest,
)
from apps.live_control_server.services.agent_graph_auth import (
    NativeGraphPrincipal,
)
from apps.live_control_server.services import native_graph_display as display
from apps.live_control_server.services import native_graph_explorer as service
from apps.live_control_server.services import retained_graph_display
from apps.live_control_server.services.hosted_native_graph_access import (
    HostedGuestGraphPrincipal,
    HostedOwnerGraphPrincipal,
    native_graph_explorer_dependency,
)


router = APIRouter(
    prefix="/api/live/native-graph-explorer",
    tags=["native-graph-explorer"],
)


@router.post("/mentions/search")
def search_mentions(
    body: NativeGraphExplorerMentionSearch,
    principal: Annotated[NativeGraphPrincipal, Depends(native_graph_explorer_dependency)],
):
    from application_state.ingest.document_publication import search_unresolved_document_mentions

    if principal.role != "gm" or isinstance(principal, HostedGuestGraphPrincipal):
        raise HTTPException(status_code=403, detail="Document mentions require World owner access")
    query = body.query.strip()
    return _call(lambda payload, _: {
        "managed_world_id": payload.managed_world_id,
        "matches": search_unresolved_document_mentions(payload.managed_world_id, query) if len(query) >= 2 else [],
    }, body, principal)


def _call(operation, body, principal, *, service_guards_read=False):
    try:
        with reuse_world_read_connection():
            if service_guards_read:
                return operation(body, principal)
            with service.hosted_response_binding(principal, body.managed_world_id):
                return operation(body, principal)
    except HTTPException:
        raise
    except service.NativeGraphExplorerError as exc:
        raise HTTPException(
            status_code=exc.status,
            detail={"code": exc.code, "message": str(exc), "error": str(exc)},
        ) from None
    except Exception:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "native_graph_explorer_unavailable",
                "message": "The native Graph explorer could not verify the selected World or operation. The outcome is uncertain; keep the same operation ID and check its status before retrying.",
                "error": "The native Graph explorer could not verify the selected World or operation. The outcome is uncertain; keep the same operation ID and check its status before retrying.",
            },
        ) from None


@dataclass(frozen=True, slots=True)
class _RetainedProjection:
    read_order: int
    validator: str
    revalidation: str
    body: bytes
    display_base: display.DisplayBase | None
    source_proof: GraphProvenanceProof | None
    previous_revalidations: tuple[str, ...] = ()


class _ConditionalGraph:
    _proofs = OrderedDict()
    _projection_orders = count()
    _retained_projections: OrderedDict[tuple[str, ...], _RetainedProjection] = OrderedDict()
    _lock = Lock()

    def __init__(self, principal, world, validator, *, current_display=False):
        self.current_display = current_display
        self.world = world
        self.owner = principal.dms_subject if isinstance(principal, HostedOwnerGraphPrincipal) else None
        self.started_ns = time_ns()
        self.scope = (principal.subject, principal.auth_method, principal.role, world)
        if current_display:
            self.scope = (*self.scope, "current")
        self.validator = validator
        self.retain_projection = isinstance(principal, HostedOwnerGraphPrincipal)
        self.previous_projection: _RetainedProjection | None = None
        self.read_order = -1
        if self.retain_projection:
            with self._lock:
                self.read_order = next(self._projection_orders)
                self.previous_projection = self._retained_projections.get(self.scope)
        self.retained: _RetainedProjection | None = None
        self.proof = None
        self.matched = False
        self.provenance_checked = False
        self.display_requested = False
        self.revalidation = None
        self.admitted_support = None
        self.display_base = None
        self.display_token = None

    def finish_display(self, support):
        self.display_token = display.finish(self.display_base, support)

    def revalidation_matches(self, base):
        self.display_base = base
        if base is None:
            return False
        proof = display.projection_proof(base, self.validator, current=self.current_display)
        if proof == self.revalidation:
            return True
        retained = self.matching_retained_projection()
        return retained is not None and proof == retained.revalidation

    def matching_retained_projection(self) -> _RetainedProjection | None:
        retained = self.previous_projection
        if retained is None or self.validator != retained.validator:
            return None
        if self.revalidation == retained.revalidation or self.revalidation in retained.previous_revalidations:
            return retained
        return None

    def retained_source_proof(self, base: display.DisplayBase | None) -> GraphProvenanceProof | None:
        retained = self.matching_retained_projection()
        previous = retained.display_base if retained is not None else None
        if retained is None or previous is None or base is None or previous.epoch >= base.epoch:
            return None
        if replace(previous, epoch=base.epoch) != base:
            return None
        return retained.source_proof

    def display_headers(self, digest):
        if self.display_token is None:
            return {}
        return {
            "x-buddy-graph-display": self.display_token,
            "x-buddy-graph-revalidation": display.projection_proof(self.display_base, digest, current=self.current_display),
        }

    def offer_retained_projection(self):
        if not self.retain_projection or self.validator != "1" or not self.display_requested:
            return
        retained = self.previous_projection
        if retained is not None:
            self.retained = retained
            self.validator = retained.validator
            self.revalidation = retained.revalidation

    @property
    def can_restore_projection(self) -> bool:
        return (
            self.owner is not None and self.current_display and self.display_requested
            and self.validator == "1" and self.previous_projection is None
        )

    def offer_persisted_projection(self, base) -> bool:
        if not self.can_restore_projection or base is None:
            return False
        token = display.finish(base, self.admitted_support)
        if token is None:
            return False
        stored = retained_graph_display.load(self.scope, self.world, self.owner, token)
        if stored is None:
            return False
        self.previous_projection = _RetainedProjection(
            -1, stored.validator, stored.revalidation, stored.body, None, None,
        )
        self.offer_retained_projection()
        return True

    def persist_projection(self, digest, revalidation, body) -> BackgroundTask | None:
        if (
            self.owner is None or not self.current_display or self.display_token is None
            or not revalidation or not 0 < len(body) <= service.MAX_GRAPH_RESPONSE_BYTES
        ):
            return None
        return BackgroundTask(
            retained_graph_display.save, self.scope, self.world, self.owner, self.display_token, self.started_ns,
            retained_graph_display.StoredDisplay(digest, revalidation, body),
        )

    def remember_projection(self, digest, revalidation, body):
        if not self.retain_projection or not revalidation or len(body) > service.MAX_GRAPH_RESPONSE_BYTES:
            return
        with self._lock:
            projections = self._retained_projections
            current = projections.get(self.scope)
            if self.matched:
                if current is not None and current is self.matching_retained_projection():
                    if current.revalidation != revalidation:
                        projections[self.scope] = replace(
                            current, read_order=self.read_order, revalidation=revalidation,
                            display_base=self.display_base,
                            previous_revalidations=(current.revalidation, *current.previous_revalidations[:3]),
                        )
                    projections.move_to_end(self.scope)
                if current is not None or self.retained is None or self.retained.read_order != -1:
                    return
                # Hydrate the process cache only after the live head revalidated the bytes.
            if current is not None and current.read_order > self.read_order:
                return
            projections[self.scope] = _RetainedProjection(
                self.read_order, digest, revalidation, body, self.display_base,
                self.proof[1] if self.proof is not None else None,
            )
            projections.move_to_end(self.scope)
            while len(projections) > 2 or sum(len(entry.body) for entry in projections.values()) > service.MAX_GRAPH_RESPONSE_BYTES:
                projections.popitem(last=False)

    def matches(self, basis, reader):
        # Returning retained bytes is decided at the current-head boundary.
        # A client validator can also match a fully reconstructed listing.
        if self.retained is not None:
            return False
        with self._lock:
            previous = self._proofs.get((self.scope, self.validator))
        self.provenance_checked = previous is not None and previous[0] == basis
        self.matched = self.provenance_checked and reader.matches_graph_proof(previous[1])
        return self.matched

    def capture(self, basis, provenance):
        if provenance is not None:
            self.proof = (basis, provenance)

    def remember(self, digest):
        if self.proof is None:
            return
        with self._lock:
            key = (self.scope, digest)
            self._proofs[key] = self.proof
            self._proofs.move_to_end(key)
            if len(self._proofs) > 16:
                self._proofs.popitem(last=False)


@router.post("/recent-connections")
def recent_connections(
    body: NativeGraphExplorerWorldRequest,
    principal: Annotated[NativeGraphPrincipal, Depends(native_graph_explorer_dependency)],
    response: Response,
):
    result = _call(service.recent_connections, body, principal, service_guards_read=True)
    if result is None:
        return Response(status_code=204)
    response.headers["Cache-Control"] = "private, no-store"
    return result


@router.post("/find")
def find_objects(
    body: NativeGraphExplorerFindRequest,
    principal: Annotated[NativeGraphPrincipal, Depends(native_graph_explorer_dependency)],
):
    return _call(service.find_objects, body, principal, service_guards_read=True)


@router.post("/create-context")
def create_context(
    body: NativeGraphExplorerWorldRequest,
    principal: Annotated[NativeGraphPrincipal, Depends(native_graph_explorer_dependency)],
):
    return _call(service.create_context, body, principal, service_guards_read=True)


_GRAPH_VIEW_GZIP_MIN_BYTES = 16 * 1024
_GRAPH_VIEW_ENCODING = re.compile(
    r"(gzip|identity|\*)\s*(?:;\s*q\s*=\s*(0(?:\.[0-9]{0,3})?|1(?:\.0{0,3})?))?",
    re.IGNORECASE,
)


def _graph_view_response(result, request: Request) -> Response:
    response = JSONResponse(
        jsonable_encoder(result),
        headers={"Cache-Control": "private, no-store", "Vary": "Accept-Encoding"},
    )
    weights: dict[str, float] = {}
    for header in request.headers.getlist("accept-encoding"):
        for value in header.split(","):
            encoding = _GRAPH_VIEW_ENCODING.fullmatch(value.strip())
            if encoding:
                coding, qvalue = encoding.groups()
                coding = coding.lower()
                weights[coding] = min(weights.get(coding, 1.0), float(qvalue or "1"))
    gzip_weight = weights.get("gzip", weights.get("*", 0.0))
    identity_weight = weights.get("identity")
    identity_refused = identity_weight == 0 or (
        identity_weight is None and weights.get("*") == 0
    )
    if (
        gzip_weight > 0
        and (identity_weight is None or gzip_weight >= identity_weight)
        and (len(response.body) >= _GRAPH_VIEW_GZIP_MIN_BYTES or identity_refused)
    ):
        response.body = compress(response.body, compresslevel=1, mtime=0)
        response.headers["Content-Encoding"] = "gzip"
        response.headers["Content-Length"] = str(len(response.body))
    return response


@router.post("/paths")
def graph_paths(
    body: NativeGraphPathsRequest,
    principal: Annotated[NativeGraphPrincipal, Depends(native_graph_explorer_dependency)],
    request: Request,
):
    from ..services.native_graph_paths import read_paths

    result = _call(read_paths, body, principal, service_guards_read=True)
    return _graph_view_response(result, request)


_SESSIONS_VIEW_HEADER = "X-Buddy-Sessions-View"


@router.post("/sessions")
def graph_sessions(
    body: NativeGraphExplorerWorldRequest,
    principal: Annotated[NativeGraphPrincipal, Depends(native_graph_explorer_dependency)],
    request: Request,
):
    from ..services.native_graph_paths import read_sessions

    validators = request.headers.getlist(_SESSIONS_VIEW_HEADER)
    validator = validators[0] if len(validators) == 1 and re.fullmatch(r"[0-9a-f]{32}", validators[0]) else None
    read = partial(
        read_sessions, allow_preview=request.headers.getlist("x-buddy-connections-preview") == ["1"],
        validator=validator,
    )
    result = _call(read, body, principal, service_guards_read=True)
    response = (
        Response(status_code=204, headers={"Cache-Control": "private, no-store"})
        if result.body is None
        else _graph_view_response(result.body, request)
    )
    if result.validator is not None:
        response.headers[_SESSIONS_VIEW_HEADER] = result.validator
    response.headers.add_vary_header("X-Buddy-Connections-Preview")
    response.headers.add_vary_header(_SESSIONS_VIEW_HEADER)
    return response


@router.post("/graph")
def graph(
    body: NativeGraphExplorerGraphRequest,
    principal: Annotated[
        NativeGraphPrincipal, Depends(native_graph_explorer_dependency)
    ],
    request: Request,
    response: Response,
):
    validator = request.headers.get("x-buddy-graph-projection") if body.compact else None
    current_display = (
        isinstance(principal, HostedOwnerGraphPrincipal)
        and request.headers.get("x-buddy-graph-display") == "1"
        and request.headers.get("x-buddy-graph-current") == "1"
    )
    if body.retained_only and (
        not current_display or re.fullmatch(r"(?:1|[a-f0-9]{64})", validator or "") is None
    ):
        raise HTTPException(
            status_code=400,
            detail={
                "code": "graph_recovery_unavailable",
                "message": "Retained Graph recovery requires the current hosted overview.",
            },
        )
    conditional = (
        _ConditionalGraph(principal, body.managed_world_id, validator, current_display=current_display)
        if validator else None
    )
    if conditional is not None:
        conditional.display_requested = request.headers.get("x-buddy-graph-display") == "1"
        offered_proof = request.headers.get("x-buddy-graph-revalidation", "")
        if (
            conditional.display_requested
            and re.fullmatch(r"[a-f0-9]{64}", validator)
            and re.fullmatch(r"[a-f0-9]{64}", offered_proof)
        ):
            conditional.revalidation = offered_proof
        else:
            conditional.offer_retained_projection()
    options = {"conditional": conditional} if conditional else {}
    if request.headers.get("x-buddy-graph-timing") != "1":
        result = _call(lambda payload, owner: service.graph(payload, owner, **options), body, principal, service_guards_read=True)
        return _conditional_projection(
            result, validator, response, conditional, retained_only=body.retained_only,
        )

    start = previous = perf_counter()
    metrics: list[str] = []
    core_metrics: dict[str, float] = {}

    def mark(stage: str) -> None:
        nonlocal previous
        now = perf_counter()
        metrics.append(f"{stage};dur={(now - previous) * 1000:.2f}")
        previous = now

    def measure(stage: str, seconds: float) -> None:
        core_metrics[stage] = core_metrics.get(stage, 0) + seconds

    result = _call(
        lambda payload, owner: service.graph(payload, owner, mark=mark, measure=measure, **options),
        body, principal, service_guards_read=True,
    )
    mark("response_guard")
    projection_response = _conditional_projection(
        result, validator, response, conditional, retained_only=body.retained_only,
    )
    if validator is not None:
        mark("conditional_encoding")
    metrics.append(f"route_total;dur={(previous - start) * 1000:.2f}")
    metrics.extend(f"{stage};dur={seconds * 1000:.2f}" for stage, seconds in core_metrics.items())
    timing_response = projection_response if isinstance(projection_response, Response) else response
    timing_response.headers.append("Server-Timing", ", ".join(metrics))
    return projection_response


def _conditional_projection(
    result, validator: str | None, response: Response, conditional=None, *, retained_only=False,
):
    if retained_only and (conditional is None or not conditional.matched):
        return Response(status_code=202, headers={"cache-control": "private, no-store"})
    if conditional is not None and conditional.matched:
        digest = conditional.validator
        headers = {
            **conditional.display_headers(digest),
            "x-buddy-graph-projection": digest,
            "cache-control": "private, no-store",
        }
        retained = conditional.matching_retained_projection()
        background = None
        if retained is not None:
            proof = headers.get("x-buddy-graph-revalidation")
            conditional.remember_projection(digest, proof, retained.body)
            if proof != retained.revalidation:
                background = conditional.persist_projection(digest, proof, retained.body)
        if conditional.retained is not None:
            retained_headers = {
                key: value for key, value in response.headers.items()
                if key not in {"content-length", "content-type"}
            }
            return Response(
                conditional.retained.body, media_type="application/json", headers={**retained_headers, **headers},
                background=background,
            )
        return Response(status_code=204, headers=headers, background=background)
    if validator is None:
        return result
    representation = Response(to_json(result), media_type="application/json")
    digest = sha256(representation.body).hexdigest()
    if conditional is not None:
        conditional.remember(digest)
        display_headers = conditional.display_headers(digest)
        proof = display_headers.get("x-buddy-graph-revalidation")
        conditional.remember_projection(digest, proof, representation.body)
        representation.background = conditional.persist_projection(digest, proof, representation.body)
        representation.headers.update(display_headers)
    for key, value in response.headers.items():
        representation.headers[key] = value
    representation.headers["x-buddy-graph-projection"] = digest
    representation.headers["cache-control"] = "private, no-store"
    if validator == digest:
        headers = {key: value for key, value in representation.headers.items()
                   if key not in {"content-length", "content-type"}}
        return Response(status_code=204, headers=headers, background=representation.background)
    return representation


@router.post("/prepare")
def prepare(
    body: NativeGraphExplorerPrepareRequest,
    principal: Annotated[
        NativeGraphPrincipal, Depends(native_graph_explorer_dependency)
    ],
):
    return _call(service.prepare, body, principal)


def _operation_response(operation, body, principal, representation, display_token=None):
    def change(request, actor):
        result = operation(request, actor, record_receipt_only=True)
        # Snapshots keep the existing canvas. Nonterminal and rejected replies
        # carry the established recovery instructions for the same operation ID.
        if result["status"] != "committed" or "graph" in result:
            return result
        receipt = _change_receipt(result)
        update = display.advance(display_token, actor, receipt, result.get("admitted_revisions"))
        if update is not None:
            receipt["display"] = update
        return receipt

    if representation == "change-v1":
        return _call(change, body, principal)
    return _call(operation, body, principal)


def _change_receipt(result):
    # Do not serialize internal conversation receipts, names or journal data.
    receipt = {
        "schema": "dmb_native_graph_change_v1", "status": "committed",
        **{key: result[key] for key in (
            "managed_world_id", "native_world_id", "binding_version", "operation_id",
        )},
        "change": None,
    }
    pins = result.get("admitted_revisions")
    if pins is None:
        return receipt
    creation = result.get("creation")
    link = result.get("connection")
    connected = result.get("connected_creation")
    if isinstance(creation, service.AdmittedGraphCreation):
        ids = {"kind": "create_object", "created_node_id": creation.node_id}
    elif isinstance(link, service.AdmittedGraphConnection):
        ids = {"kind": "connect", "assertion_id": link.assertion_id}
    elif isinstance(connected, service.AdmittedGraphConnectedCreation):
        ids = {
            "kind": "create_and_connect", "created_node_id": connected.node_id,
            "assertion_id": connected.assertion_id,
        }
    else:
        raise ValueError("Missing admitted Graph change")
    receipt["change"] = {
        **ids, "expected_revision_id": pins.expected_revision_id,
        "committed_revision_id": pins.committed_revision_id,
        "verified_revision_id": pins.verified_revision_id,
    }
    return receipt


@router.post("/confirm")
def confirm(
    body: NativeGraphExplorerOperationRequest,
    principal: Annotated[
        NativeGraphPrincipal, Depends(native_graph_explorer_dependency)
    ],
    representation: Annotated[str | None, Header(alias="X-Buddy-Graph-Response")] = None,
    display_token: Annotated[str | None, Header(alias="X-Buddy-Graph-Display")] = None,
):
    return _operation_response(service.confirm, body, principal, representation, display_token)


@router.post("/operations/read")
def read_operation(
    body: NativeGraphExplorerLookupRequest,
    principal: Annotated[
        NativeGraphPrincipal, Depends(native_graph_explorer_dependency)
    ],
    representation: Annotated[str | None, Header(alias="X-Buddy-Graph-Response")] = None,
    display_token: Annotated[str | None, Header(alias="X-Buddy-Graph-Display")] = None,
):
    if isinstance(body, NativeGraphExplorerOperationRequest):
        return _operation_response(service.operation, body, principal, representation, display_token)

    # The journal comparison and receipt lookup share one lock. Never dispatch
    # a write from a status request, even if a matching review can be resumed.
    key = NativeGraphExplorerOperationRequest(
        managed_world_id=body.managed_world_id, operation_id=body.operation_id,
    )

    def check_draft(request, actor, **options):
        return service.operation(request, actor, resume=True, expected_request=body, **options)

    return _operation_response(check_draft, key, principal, representation, display_token)
