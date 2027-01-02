"""Hosted owner-only boundary contracts with offline synthetic persistence.

The middleware, DmsPrincipalResolver, owner checks, managed binding resolution,
explorer routes and native Core/WorldKeeper operations are real. Only DMS HTTP
transport, APP catalog reads/journal storage, and Core repository storage are
synthetic. These tests do not prove PostgreSQL, real DMS cookies, or deployment.
"""

from __future__ import annotations

import asyncio
import copy
import json
from io import BytesIO
from pathlib import Path
from threading import get_ident
from types import SimpleNamespace
from uuid import uuid4

import httpx
from tests.test_native_recap_source_admission import record_core_dsn as record_core_dsn
from tests.test_native_manual_knowledge import manual_case as manual_case
import pytest
from pypdf import PdfWriter
from fastapi import FastAPI, Request

from application_state import pdf_statblock_review
from apps.live_control_server.routes.agent import (
    _pdf_review_creature_draft_id, get_pdf_statblock_publication, get_pdf_statblock_review,
    post_extract_pdf_statblock_review,
    get_published_pdf_statblock, post_accept_pdf_statblock_review, post_append_pdf_statblock_review,
    post_pdf_statblock_creature_draft, post_pdf_statblock_publication,
)
from application_state.errors import ApplicationStateError, ApplicationStateUnavailableError
from application_state.world_catalog import service as catalog
from application_state.world_catalog.service import StoredWorld, StoredWorldBinding
from application_state.world_catalog.types import (
    NativeGraphBindingRecord,
    WorldAccessGrant,
    WorldContainerRecord,
    WorldPermission,
)
from apps.live_control_server.routes.native_graph_explorer import (
    router as explorer_router,
)
from apps.live_control_server.routes import extract_promote, graph_preview, live, workspace_documents
from apps.live_control_server.routes.world_containers import router as worlds_router
from apps.live_control_server.routes.native_graph_inspection import (
    router as inspection_router,
)
from apps.live_control_server.services import (
    native_graph_inspection as inspection_service,
)
from apps.live_control_server.services import hosted_native_graph_access as access
from apps.live_control_server.services import native_graph_explorer as explorer_service
from apps.live_control_server.services.dms_principal import (
    DMS_CURRENT_USER_PATH,
    DMS_SESSION_COOKIE_NAME,
    DmsPrincipalResolver,
)
from apps.live_control_server.services.hosted_auth import (
    AUTH_MODE_ENV,
    DEPLOYMENT_ENVIRONMENT_ENV,
    HOSTED_WORLD_ACCESS_ENV,
    TRUSTED_FRONTEND_ORIGINS_ENV,
    install_hosted_request_boundary,
)
from tests.test_native_graph_explorer import InMemoryExplorerStore, _snapshot
from tests.test_native_recap_preparation import TOKEN, lane as recap_lane  # noqa: F401
from tests.test_combat_mechanics_adoption import adoption_case  # noqa: F401
from tests.test_combat_exact_world_mechanics import combat  # noqa: F401
from tests.test_statblock_saved_revisions import revision_case  # noqa: F401
from tests.test_world_mechanics_associations import prepared  # noqa: F401


FRONTEND_ORIGIN = "https://buddy.dungeonmind.net"
DMS_ORIGIN = "https://synthetic-dms.example.test"
OWNER = "synthetic-owner-alpha"
HOSTED_OWNER = f"hosted_dms:{OWNER}"
OTHER_OWNER = "synthetic-owner-beta"
OUTSIDER = "synthetic-outsider"
EXPLORER = "/api/live/native-graph-explorer"
COLLECTION = "/api/live/world-containers"
CATALOG = "/api/live/native-graph-inspection/catalog"
INSPECTION = "/api/live/native-graph-inspection/read"
PDF_REVIEW = access.BUILD_PDF_SOURCES_PATH + "/statblock-reviews/{review_id}"
OPERATIONS = ("graph", "prepare", "confirm", "operations/read")
# recap_lane substitutes binding for its own test scope; restore the actual
# function here so the real catalog-to-native binding validator is exercised.
_REAL_WORLD_OWNER = catalog.get_world_owner
_REAL_WORLD_BINDING = catalog.get_world_binding
_REAL_NATIVE_BINDING = explorer_service.native.binding
_REAL_NATIVE_READ_REPOSITORY = explorer_service.native.read_repository


class _OfflineClient:
    """One request-scoped real DMS resolver backed only by MockTransport."""

    def __init__(self, application):
        self.application = application
        self.dms_requests = []
        self.peer = "127.0.0.1"
        self.subjects = {
            "owner-session": OWNER,
            "other-session": OTHER_OWNER,
            "outsider-session": OUTSIDER,
            "all-session": "synthetic-grantee-all",
            **{
                f"{permission}-session": f"synthetic-grantee-{permission}"
                for permission in WorldPermission
            },
        }

    def request(
        self,
        method,
        path,
        *,
        session="owner-session",
        origin=FRONTEND_ORIGIN,
        headers=None,
        **kwargs,
    ):
        outgoing = dict(headers or {})
        if session is not None:
            outgoing["Cookie"] = f"{DMS_SESSION_COOKIE_NAME}={session}"
        if origin is not None:
            outgoing["Origin"] = origin
        return asyncio.run(self._request(method, path, headers=outgoing, **kwargs))

    async def _request(self, method, path, **kwargs):
        def introspect(request):
            self.dms_requests.append(request)
            cookie = request.headers.get("cookie", "")
            session = cookie.removeprefix(f"{DMS_SESSION_COOKIE_NAME}=")
            if session == "unavailable-session":
                return httpx.Response(503, json={"sub": OWNER})
            if session == "timeout-session":
                raise httpx.ReadTimeout("Synthetic DMS timeout", request=request)
            if session == "redirect-session":
                return httpx.Response(302, headers={"location": "https://foreign.test"})
            if session == "malformed-session":
                return httpx.Response(200, json={"sub": 7, "role": "gm"})
            subject = self.subjects.get(session)
            return (
                httpx.Response(200, json={"sub": subject})
                if subject
                else httpx.Response(401)
            )

        async with httpx.AsyncClient(transport=httpx.MockTransport(introspect)) as dms:
            self.application.state.dms_principal_resolver = DmsPrincipalResolver(
                api_origin=DMS_ORIGIN,
                http_client=dms,
            )
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(
                    app=self.application,
                    client=(self.peer, 50000),
                ),
                base_url="http://testserver",
            ) as client:
                return await client.request(method, path, **kwargs)

    def post(self, operation, **kwargs):
        return self.request("POST", f"{EXPLORER}/{operation}", **kwargs)


def _record(world_id, owner, native_world_id, *, name=None, grants=()):
    return WorldContainerRecord(
        world_id=world_id,
        name=name or f"Private {world_id}",
        source_root_relpath=f"corpus/{world_id}-markdown",
        created_at="2026-11-10T00:00:00Z",
        owner_subject=owner,
        access_grants=list(grants),
        native_graph_binding=NativeGraphBindingRecord(
            native_world_id=native_world_id,
            binding_version=3,
            status="active",
            validated_at="2026-11-10T00:00:00Z",
            validated_head_revision_id=f"private-head-{world_id}",
        ),
    )


@pytest.fixture
def hosted(monkeypatch, request):
    lane = request.getfixturevalue("recap_lane")
    records = {
        "managed": _record(
            "managed",
            OWNER,
            lane.bound["native_world_id"],
            name="Shared display name",
            grants=[
                WorldAccessGrant(
                    subject=f"synthetic-grantee-{permission}",
                    permissions=(permission,),
                    granted_by_subject=OWNER,
                )
                for permission in WorldPermission
            ]
            + [
                WorldAccessGrant(
                    subject="synthetic-grantee-all",
                    permissions=tuple(WorldPermission),
                    granted_by_subject=OWNER,
                )
            ],
        ),
        "foreign": _record(
            "foreign", OTHER_OWNER, "native-foreign", name="Shared display name"
        ),
        "unowned": _record("unowned", None, "native-unowned"),
        "not-allowlisted": _record("not-allowlisted", OWNER, "native-hidden"),
    }
    catalog_reads = []

    def get_world(world_id, *, required_owner_subject=None):
        catalog_reads.append(world_id)
        record = records.get(world_id)
        if record is None or (required_owner_subject is not None and record.owner_subject != required_owner_subject):
            return None
        return StoredWorld(copy.deepcopy(record), 1)

    def get_world_owner(world_id):
        catalog_reads.append(world_id)
        record = records.get(world_id)
        return record.owner_subject if record else None

    def get_world_binding(world_id, *, include_graph_support=False, required_owner_subject=None):
        catalog_reads.append(world_id)
        record = records.get(world_id)
        if required_owner_subject is not None and (record is None or record.owner_subject != required_owner_subject):
            raise ApplicationStateError("Current World ownership required.", status_code=403)
        if record is None:
            return None
        return StoredWorldBinding(
            record.world_id, record.source_root_relpath, copy.deepcopy(record.native_graph_binding)
        )

    def list_worlds():
        catalog_reads.append("*")
        return [StoredWorld(copy.deepcopy(record), 1) for record in records.values()]

    monkeypatch.setattr(catalog, "get_world", get_world)
    monkeypatch.setattr(catalog, "get_world_owner", get_world_owner)
    monkeypatch.setattr(catalog, "get_world_binding", get_world_binding)
    monkeypatch.setattr(catalog, "list_worlds", list_worlds)
    monkeypatch.setattr(catalog, "list_owned_worlds", lambda subject, ids: [
        stored for stored in list_worlds()
        if stored.record.owner_subject == subject and stored.record.world_id in ids
    ])
    monkeypatch.setattr(explorer_service.native, "binding", _REAL_NATIVE_BINDING)
    monkeypatch.setattr(explorer_service.native, "repository", lambda: lane.repo)
    monkeypatch.setattr(explorer_service.native, "read_repository", lambda **_: lane.repo)
    monkeypatch.setattr(
        explorer_service, "NativeGraphExplorerStore", InMemoryExplorerStore
    )
    InMemoryExplorerStore.rows.clear()
    InMemoryExplorerStore.locks.clear()
    monkeypatch.setenv(DEPLOYMENT_ENVIRONMENT_ENV, "production")
    monkeypatch.setenv(AUTH_MODE_ENV, "hosted_dms")
    monkeypatch.setenv(TRUSTED_FRONTEND_ORIGINS_ENV, FRONTEND_ORIGIN)
    subjects = [OWNER, OTHER_OWNER, OUTSIDER, "synthetic-grantee-all"] + [
        f"synthetic-grantee-{p}" for p in WorldPermission
    ]
    allowlist = {world_id: subjects for world_id in ("managed", "foreign", "unowned")}
    monkeypatch.setenv(HOSTED_WORLD_ACCESS_ENV, json.dumps(allowlist))

    from apps.live_control_server.routes.media_images import router as media_router

    app = FastAPI()
    app.include_router(media_router)
    app.include_router(explorer_router)
    app.include_router(worlds_router)
    app.include_router(inspection_router)

    from apps.live_control_server.routes.agent import get_build_pdf_sources, post_build_pdf_source, post_open_build_pdf_source

    app.add_api_route(access.BUILD_PDF_SOURCES_PATH, get_build_pdf_sources, methods=["GET"])
    app.add_api_route(f"{access.BUILD_PDF_SOURCES_PATH}/open", post_open_build_pdf_source, methods=["POST"])
    app.add_api_route(access.BUILD_PDF_SOURCES_PATH, post_build_pdf_source, methods=["POST"])

    from apps.live_control_server.routes import play_prepared_tables, play_runs

    from apps.live_control_server.routes import native_threat_creation, statblock_candidates, threat_drafts, world_mechanics_associations

    app.include_router(statblock_candidates.router)
    from apps.live_control_server.routes import combat_encounters

    from apps.live_control_server.routes import agent as agent_routes, conversation_library

    app.add_api_route("/api/live/agent/worlds/{world_id}/conversation", agent_routes.get_world_conversation_history, methods=["GET"])
    app.add_api_route("/api/live/agent/worlds/{world_id}/conversation/draft-reply", agent_routes.post_draft_reply, methods=["POST"])
    app.add_api_route("/api/live/agent/worlds/{world_id}/conversation/new", agent_routes.post_new_world_conversation, methods=["POST"])
    app.add_api_route("/api/live/agent/worlds/{world_id}/conversation/commands/{command_id}", agent_routes.get_new_world_conversation_status, methods=["GET"])
    app.add_api_route(
        "/api/live/agent/worlds/{world_id}/conversation/commands/{command_id}/resolve",
        agent_routes.post_world_command_resolution, methods=["POST"],
    )
    app.add_api_route(
        "/api/live/agent/worlds/{world_id}/conversation/commands/{command_id}/resolutions/{operation_id}",
        agent_routes.get_world_command_resolution, methods=["GET"],
    )
    app.add_api_route("/api/live/agent/readiness", agent_routes.get_agent_readiness, methods=["GET"])
    app.add_api_route("/api/live/agent/turn", agent_routes.post_agent_turn, methods=["POST"])
    app.add_api_route(
        "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/native-body-excerpts/{citation_index}",
        agent_routes.get_world_turn_native_body_excerpt, methods=["GET"],
    )
    app.add_api_route(
        "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/saved-passage",
        agent_routes.get_saved_passage, methods=["GET"],
    )
    app.add_api_route(
        "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/connected-page-origin",
        agent_routes.get_world_turn_connected_page_origin, methods=["GET"],
    )
    app.add_api_route(
        "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/context-trace",
        agent_routes.get_world_turn_context_trace, methods=["GET"],
    )
    app.add_api_route(
        "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/context-trace/{trace_id}/export",
        agent_routes.export_world_turn_trace, methods=["GET"],
    )
    app.add_api_route(
        "/api/live/agent/worlds/{world_id}/build-proposals",
        agent_routes.list_build_document_proposals, methods=["GET"],
    )
    from apps.live_control_server.routes.media_images import image_preparations

    app.add_api_route("/api/live/media/images/preparations/list", image_preparations, methods=["GET"])
    app.add_api_route(
        "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/rules-passages/{support_id}",
        agent_routes.get_world_historical_rules_passage, methods=["GET"],
    )
    app.add_api_route(
        "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/context-trace/{trace_id}/source-passages/{source_read_event_id}",
        agent_routes.get_world_historical_source_passage, methods=["GET"],
    )
    replay_path = "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/context-trace/{trace_id}"
    app.add_api_route(replay_path + "/identities", agent_routes.get_world_replay_identities, methods=["GET"])
    authored_path = "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}"
    app.add_api_route(authored_path + "/session-records/{segment_index}/{read_id}", agent_routes.get_world_session_quote, methods=["GET"])
    app.add_api_route(authored_path + "/related-pages/{read_id}", agent_routes.get_world_turn_related_page, methods=["GET"])
    from apps.live_control_server.routes import workspace_lifecycle

    app.include_router(workspace_lifecycle.router)
    from apps.live_control_server.routes import creative_direction
    app.include_router(creative_direction.router)
    from apps.live_control_server.routes import rules_lookup

    app.include_router(rules_lookup.router)
    app.add_api_route(
        "/api/live/agent/worlds/{world_id}/build-proposals/{action_id}/inserted",
        agent_routes.report_build_document_proposal_inserted, methods=["POST"],
    )
    app.add_api_route(
        "/api/live/agent/worlds/{world_id}/build-proposals/{action_id}",
        agent_routes.get_build_document_proposal, methods=["GET"],
    )
    app.add_api_route(
        "/api/live/agent/worlds/{world_id}/build-proposals/{action_id}/prompt",
        agent_routes.get_build_document_proposal_prompt, methods=["GET"],
    )
    app.include_router(conversation_library.router)
    app.add_api_route(
        "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/native-source-sections/{citation_index}",
        agent_routes.get_world_turn_native_source_section, methods=["GET"],
    )
    from apps.live_control_server.routes import players
    app.include_router(players.router)
    app.include_router(combat_encounters.router)
    app.include_router(threat_drafts.router)
    app.include_router(world_mechanics_associations.router)
    from apps.live_control_server.routes import threat_query_hydration

    app.include_router(threat_query_hydration.router)
    app.include_router(native_threat_creation.router)
    from apps.live_control_server.routes import combat_scene_templates

    app.include_router(combat_scene_templates.router)
    from apps.live_control_server.routes import combat_run_encounters

    app.include_router(combat_run_encounters.router)
    from apps.live_control_server.routes import world_graph_projection

    app.include_router(world_graph_projection.router)
    from apps.live_control_server.routes import source_statements

    app.include_router(source_statements.router)
    app.include_router(play_runs.router)
    app.include_router(play_prepared_tables.router)
    app.include_router(workspace_documents.router)
    app.include_router(extract_promote.router)
    from apps.live_control_server.routes import recap_ingest

    app.include_router(recap_ingest.router)
    from apps.live_control_server.routes import build_proposal_reviews

    app.include_router(build_proposal_reviews.router, prefix="/api/live/agent")
    from apps.live_control_server.routes import conversation_work_plans

    app.include_router(conversation_work_plans.router)
    from apps.live_control_server.routes.agent import get_saved_plan_action_graph_evidence, get_saved_turn_graph_evidence

    app.add_api_route("/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/graph-evidence", get_saved_turn_graph_evidence, methods=["GET"])
    from apps.live_control_server.routes import native_source_inspection

    app.include_router(native_source_inspection.router)
    app.add_api_route("/api/live/agent/worlds/{world_id}/plan-proposals/{action_id}/graph-evidence", get_saved_plan_action_graph_evidence, methods=["GET"])
    from apps.live_control_server.routes import graph_authoring

    app.include_router(graph_authoring.router)
    app.include_router(live.router)
    app.include_router(graph_preview.router)
    from apps.live_control_server.routes import document_receipts
    app.include_router(document_receipts.router, prefix="/api/live/graph-preview")
    from apps.live_control_server.routes import pdf_adventure_events

    app.include_router(pdf_adventure_events.router)

    from apps.live_control_server.routes.agent import withdraw_build_source

    app.add_api_route("/api/live/agent/worlds/{world_id}/build-source-withdrawals", withdraw_build_source, methods=["POST"], status_code=204)


    from apps.live_control_server.routes.agent import put_pdf_statblock_review

    app.add_api_route(PDF_REVIEW, get_pdf_statblock_review, methods=["GET"])
    app.add_api_route(f"{PDF_REVIEW}/from-regions", post_extract_pdf_statblock_review, methods=["POST"])
    app.add_api_route(PDF_REVIEW, put_pdf_statblock_review, methods=["PUT"])
    app.add_api_route(f"{PDF_REVIEW}/publication", get_pdf_statblock_publication, methods=["GET"])
    app.add_api_route(f"{PDF_REVIEW}/publication", post_pdf_statblock_publication, methods=["POST"])
    app.add_api_route(f"{PDF_REVIEW}/publication/statblock", get_published_pdf_statblock, methods=["GET"])
    app.add_api_route(f"{PDF_REVIEW}/creature-draft", post_pdf_statblock_creature_draft, methods=["POST"])
    app.add_api_route(f"{PDF_REVIEW}/accept/{{draft_id}}", post_accept_pdf_statblock_review, methods=["POST"])
    app.add_api_route(f"{PDF_REVIEW}/append/{{draft_id}}", post_append_pdf_statblock_review, methods=["POST"])
    from apps.live_control_server.main import HOSTED_WORLD_SCOPE_RESOLVERS

    install_hosted_request_boundary(
        app,
        world_scope_resolvers={
            **{key: resolver for key, resolver in HOSTED_WORLD_SCOPE_RESOLVERS.items()
               if resolver is access.resolve_hosted_workbench
               or "/creative-direction" in key[1]
               or key[1].endswith("/conversation/draft-reply")
               or key[1].startswith(players.hosted_auth.PLAYERS_PATH)
               or "/variant-reviews/{review_id}" in key[1]
               or key[1].endswith("/build-proposals/{action_id}/review")
               or key[1].endswith("/build-proposals/{action_id}/suggestion")
               or key[1].endswith("/plan-proposals/{action_id}/review")
               or "/work-plans/{source_turn_id}" in key[1]
               or key[1] == "/api/live/native-source-inspection/document"
               or key[1] == "/api/live/native-source-inspection/published-recap"
               or key[1] == "/api/live/native-source-inspection/published-recap/objects"
               or key[1] == "/api/live/world-plan-edit/actions/{action_id}/terminal-diagnostic"
               or key[1] == "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/graph-evidence"
               or key[1] == "/api/live/agent/worlds/{world_id}/plan-proposals/{action_id}/graph-evidence"
               or key[1] in {"/api/live/graph-authoring/object-kinds",
                             "/api/live/graph-authoring/prepare", "/api/live/graph-authoring/commit"}
               or key[1].startswith("/api/live/graph-authoring/document-relationship/")},
            **{("POST", f"{EXPLORER}/{operation}"): HOSTED_WORLD_SCOPE_RESOLVERS[("POST", f"{EXPLORER}/{operation}")]
               for operation in OPERATIONS},
            ("POST", f"{EXPLORER}/mentions/search"): HOSTED_WORLD_SCOPE_RESOLVERS[("POST", f"{EXPLORER}/mentions/search")],
            ("POST", f"{EXPLORER}/find"): HOSTED_WORLD_SCOPE_RESOLVERS[("POST", f"{EXPLORER}/find")],
            ("POST", f"{EXPLORER}/paths"): HOSTED_WORLD_SCOPE_RESOLVERS[("POST", f"{EXPLORER}/paths")],
            ("POST", f"{EXPLORER}/sessions"): HOSTED_WORLD_SCOPE_RESOLVERS[("POST", f"{EXPLORER}/sessions")],
            ("POST", f"{EXPLORER}/recent-connections"): HOSTED_WORLD_SCOPE_RESOLVERS[("POST", f"{EXPLORER}/recent-connections")],
            ("POST", f"{EXPLORER}/create-context"): HOSTED_WORLD_SCOPE_RESOLVERS[("POST", f"{EXPLORER}/create-context")],
            ("POST", CATALOG): HOSTED_WORLD_SCOPE_RESOLVERS[("POST", CATALOG)],
            ("POST", INSPECTION): access.resolve_hosted_explorer_world,
            ("POST", "/api/live/native-graph-inspection/recap-page"): access.resolve_hosted_explorer_world,
            ("POST", "/api/live/native-graph-inspection/related-recaps"): access.resolve_hosted_explorer_world,
            ("POST", "/api/live/native-graph-inspection/authoring-identities"): HOSTED_WORLD_SCOPE_RESOLVERS[("POST", "/api/live/native-graph-inspection/authoring-identities")],
            ("POST", access.COMPLETE_OBJECT_PATH): HOSTED_WORLD_SCOPE_RESOLVERS[("POST", access.COMPLETE_OBJECT_PATH)],
            ("POST", "/api/live/agent/worlds/{world_id}/conversation/commands/{command_id}/resolve"): access.resolve_hosted_conversation_world,
            ("GET", "/api/live/agent/worlds/{world_id}/conversation/commands/{command_id}/resolutions/{operation_id}"): access.resolve_hosted_conversation_world,
            ("POST", "/api/live/recap-name-review"): access.resolve_hosted_recap_name_review,
            ("POST", access.FIRST_WORLD_PREPARE_PATH): access.resolve_hosted_first_world,
            ("POST", access.FIRST_WORLD_CONFIRM_PATH): access.resolve_hosted_first_world,
            ("GET", access.BUILD_PDF_SOURCES_PATH): access.resolve_hosted_build_pdf_world,
            ("POST", f"{access.BUILD_PDF_SOURCES_PATH}/open"): access.resolve_hosted_build_pdf_world,
            ("POST", access.BUILD_PDF_SOURCES_PATH): access.resolve_hosted_build_pdf_world,
            ("GET", access.BUILD_PAGE_INVENTORY_PATH): access.resolve_hosted_build_page_inventory,
            ("GET", "/api/live/workspace-documents/pages/cited-recap"): access.resolve_hosted_build_page_inventory,
            ("POST", "/api/live/graph-preview/extraction-runs"): access.resolve_hosted_build_extraction,
            ("GET", "/api/live/graph-preview/extraction-runs"): access.resolve_hosted_saved_recap,
            ("GET", "/api/live/graph-preview/extraction-runs/{run_id}/recap-inspection"): access.resolve_hosted_saved_recap,
            ("GET", "/api/live/graph-preview/extraction-runs/{run_id}/candidate-projection"): access.resolve_hosted_saved_recap,
            ("GET", "/api/live/graph-preview/extraction-runs/{run_id}/recap-projection"): access.resolve_hosted_saved_recap,
            ("GET", "/api/live/graph-preview/extraction-runs/{run_id}/usage"): access.resolve_hosted_saved_recap,
            ("GET", "/api/live/graph-preview/extraction-runs/{run_id}"): access.resolve_hosted_exact_extraction_read,
            ("GET", "/api/live/world-workspace/trash"): HOSTED_WORLD_SCOPE_RESOLVERS[("GET", "/api/live/world-workspace/trash")],
            ("GET", "/api/live/rules/catalog"): access.resolve_hosted_rules_lookup,
            ("GET", "/api/live/rules/books"): access.resolve_hosted_rules_lookup,
            ("POST", "/api/live/rules/worlds/{world_id}/ask"): access.resolve_hosted_conversation_world,
            ("GET", "/api/live/rules/query"): access.resolve_hosted_rules_lookup,
            ("GET", "/api/live/rules/passages/{citation_id}"): access.resolve_hosted_rules_lookup,
            ("GET", "/api/live/plan-view"): access.resolve_hosted_plan_world_context,
            ("GET", "/api/live/extract-promote/worldbuilding/capabilities"): access.resolve_hosted_plan_world_context,
            ("GET", "/api/live/workspace-documents/world-runbooks"): access.resolve_hosted_plan_world_context,
            ("POST", "/api/live/workspace-documents/world-runbooks/{document_id}/tiptap/prepare"): access.resolve_hosted_runbook_write,
            ("POST", "/api/live/workspace-documents/world-runbooks/{document_id}/tiptap/commit"): access.resolve_hosted_runbook_write,
            ("POST", "/api/live/workspace-documents/world-runbooks"): HOSTED_WORLD_SCOPE_RESOLVERS[("POST", "/api/live/workspace-documents/world-runbooks")],
            ("GET", "/api/live/workspace-documents/world-runbooks/{document_id}"): access.resolve_hosted_runbook_read,
            ("GET", "/api/live/workspace-documents/world-runbooks/{document_id}/snapshot"): access.resolve_hosted_runbook_read,
            ("GET", "/api/live/workspace-documents/world-runbooks/{document_id}/committed-revision"): access.resolve_hosted_runbook_read,
            ("GET", "/api/live/workspace-documents/world-runbooks/{document_id}/committed-revision/{revision_n}"): access.resolve_hosted_runbook_read,
            ("GET", "/api/live/connected-pages/{operation_id}"): access.resolve_hosted_connected_page,
            ("POST", "/api/live/connected-pages/prepare"): access.resolve_hosted_connected_page,
            ("POST", "/api/live/connected-pages/confirm"): access.resolve_hosted_connected_page,
            ("POST", "/api/live/world-workspace/documents/{document_id}/trash"): access.resolve_hosted_workspace_lifecycle,
            ("POST", "/api/live/world-workspace/documents/{document_id}/restore"): access.resolve_hosted_workspace_lifecycle,
            ("POST", "/api/live/world-workspace/sessions/{run_id}/trash"): access.resolve_hosted_workspace_lifecycle,
            ("POST", "/api/live/world-workspace/sessions/{run_id}/restore"): access.resolve_hosted_workspace_lifecycle,
            ("GET", "/api/live/world-workspace/sessions/{run_id}/deletion"): access.resolve_hosted_play_read,
            ("GET", "/api/live/world-workspace/adventures/{document_id}/deletion"): access.resolve_hosted_play_read,
            ("GET", "/api/live/world-workspace/pages/{document_id}/deletion"): access.resolve_hosted_play_read,
            ("POST", "/api/live/world-workspace/sessions/{run_id}/delete"): access.resolve_hosted_workspace_lifecycle,
            ("POST", "/api/live/world-workspace/adventures/{document_id}/delete"): access.resolve_hosted_workspace_lifecycle,
            ("POST", "/api/live/world-workspace/pages/{document_id}/delete"): access.resolve_hosted_workspace_lifecycle,
            ("GET", "/api/live/workspace-documents/world-plans"): access.resolve_hosted_plan_world_context,
            ("GET", "/api/live/workspace-documents/world-plans/page"): access.resolve_hosted_plan_inventory_page,
            ("GET", "/api/live/workspace-documents/{document_id}/committed-revision"): access.resolve_hosted_committed_plan,
            ("GET", "/api/live/workspace-documents/{document_id}/committed-revision/{revision_n}"): access.resolve_hosted_committed_plan,
            ("POST", "/api/live/workspace-documents/world-plans"): access.resolve_hosted_plan_create,
            ("POST", "/api/live/world-play-runs/v2/preparation"): access.resolve_hosted_play_preparation,
            ("PUT", "/api/live/world-play-runs/v2/{run_id}"): access.resolve_hosted_play_creation,
            ("POST", "/api/live/extract-promote/runs/{run_id}/recap-evidence-corrections"): access.resolve_hosted_recap_correction,
            ("POST", "/api/live/extract-promote/runs/{run_id}/recap-candidate-corrections"): access.resolve_hosted_recap_correction,
            ("POST", "/api/live/extract-promote/runs/{run_id}/semantic-disposition"): access.resolve_hosted_recap_correction,
            ("POST", "/api/live/extract-promote/native-prepare"): access.resolve_hosted_native_publication,
            ("POST", "/api/live/extract-promote/native-confirm"): access.resolve_hosted_native_publication,
            ("POST", "/api/live/extract-promote/worldbuilding/prepare"): access.resolve_hosted_worldbuilding_write_plan,
            ("POST", "/api/live/extract-promote/worldbuilding/confirm"): access.resolve_hosted_worldbuilding_write_plan,
            ("POST", "/api/live/extract-promote/native-worldbuilding-context"): access.resolve_hosted_worldbuilding_review_context,
            ("POST", "/api/live/extract-promote/native-recap-context"): access.resolve_hosted_recap_review_context,
            ("POST", "/api/live/extract-promote/runs/{run_id}/selection-context"): access.resolve_hosted_recap_selection,
            ("POST", "/api/live/threats/query-hydration"): access.resolve_hosted_threat_hydration,
            ("POST", "/api/live/combat/scene-templates"): access.resolve_hosted_play_command,
            ("POST", "/api/live/combat/scene-templates/cancel"): access.resolve_hosted_play_command,
            ("GET", "/api/live/combat/scene-templates/operations/{operation_id}"): access.resolve_hosted_play_read,
            ("GET", "/api/live/combat/scene-templates/{document_id}/scenes/{scene_id}"): access.resolve_hosted_play_read,
            ("GET", "/api/live/combat/scene-templates/{document_id}/scenes/{scene_id}/versions/{revision}"): access.resolve_hosted_play_read,
            ("GET", "/api/live/combat/run-encounters/{run_id}/scenes/{scene_id}"): access.resolve_hosted_combat_encounter,
            ("GET", "/api/live/combat/run-encounters/{run_id}/scenes/{scene_id}/preview"): access.resolve_hosted_combat_encounter,
            ("POST", "/api/live/combat/run-encounters/{run_id}/scenes/{scene_id}"): access.resolve_hosted_combat_cast,
            ("POST", "/api/live/combat/run-encounters/{run_id}/scenes/{scene_id}/cancel"): access.resolve_hosted_combat_encounter,
            ("POST", "/api/live/combat/run-encounters/{run_id}/scenes/{scene_id}/inspect"): access.resolve_hosted_combat_encounter,
            ("GET", "/api/live/combat/run-encounters/{run_id}/scenes/{scene_id}/encounters/{encounter_id}"): access.resolve_hosted_combat_encounter,
            ("GET", "/api/live/combat/run-encounters/{run_id}/scenes/{scene_id}/encounters/{encounter_id}/effect-history"): access.resolve_hosted_combat_encounter,
            ("PUT", "/api/live/combat/run-encounters/{run_id}/scenes/{scene_id}/encounters/{encounter_id}"): access.resolve_hosted_combat_encounter,
            ("POST", "/api/live/combat/run-encounters/{run_id}/scenes/{scene_id}/encounters/{encounter_id}/mechanics-adoptions"): access.resolve_hosted_combat_encounter,
            ("POST", "/api/live/combat/run-encounters/{run_id}/scenes/{scene_id}/encounters/{encounter_id}/mechanics-adoptions:cancel"): access.resolve_hosted_combat_encounter,
            ("GET", "/api/live/combat/run-encounters/{run_id}/scenes/{scene_id}/encounters/{encounter_id}/mechanics-adoptions/{operation_id}"): access.resolve_hosted_combat_encounter,
            ("GET", "/api/live/combat/run-encounters/{run_id}/scenes/{scene_id}/encounters/{encounter_id}/mechanics-adoptions"): access.resolve_hosted_combat_encounter,
            ("POST", "/api/live/world-graph/managed-projection"): access.resolve_hosted_managed_projection,
            ("GET", "/api/live/graph-preview/document-processing/{request_id}"): access.resolve_hosted_build_recap_recovery,
            ("GET", "/api/live/graph-preview/document-processing"): access.resolve_hosted_build_recap_recovery,
            ("GET", "/api/live/graph-preview/document-receipts"): access.resolve_hosted_build_recap_recovery,
            ("GET", "/api/live/graph-preview/document-findings"): access.resolve_hosted_document_findings,
            ("GET", "/api/live/graph-preview/document-receipts/{reference}"): access.resolve_hosted_build_recap_recovery,
            ("GET", "/api/live/graph-preview/build-recap-launches/{request_id}"): access.resolve_hosted_build_recap_recovery,
            ("POST", "/api/live/graph-preview/document-processing"): access.resolve_hosted_build_extraction,
            ("POST", "/api/live/graph-preview/build-recap-launches"): access.resolve_hosted_build_extraction,
            ("POST", "/api/live/graph-preview/build-worldbuilding-launches"): access.resolve_hosted_build_extraction,
            ("GET", "/api/live/graph-preview/build-worldbuilding-launches/{request_id}"): access.resolve_hosted_build_recap_recovery,
            ("GET", "/api/live/source-statements/proposals/{operation_id}"): access.resolve_hosted_source_statement_proposal,
            ("POST", "/api/live/source-statements/proposals/{operation_id}/review"): access.resolve_hosted_source_statement_review,
            ("GET", "/api/live/source-statements/{world_id}/subjects/{entity_id}"): access.resolve_hosted_source_statement_subject,
            ("POST", "/api/live/source-statements/extend-evidence"): access.resolve_hosted_source_evidence_extension,
            ("POST", "/api/live/source-statements/prepare"): access.resolve_hosted_source_statement_publication,
            ("POST", "/api/live/source-statements/confirm"): access.resolve_hosted_source_statement_publication,
            ("GET", "/api/live/world-play-runs/v2"): access.resolve_hosted_play_read,
            ("PUT", "/api/live/world-play-runs/v2/{run_id}/rebase"): access.resolve_hosted_play_command,
            ("PUT", "/api/live/world-play-runs/v2/{run_id}/progress"): access.resolve_hosted_play_command,
            ("PUT", "/api/live/world-play-runs/v2/{run_id}/content/commands/{command_id}"): access.resolve_hosted_play_command,
            ("PUT", "/api/live/world-play-runs/v2/{run_id}/review/commands/{command_id}"): access.resolve_hosted_play_command,
            ("GET", "/api/live/world-play-runs/v2/active"): access.resolve_hosted_play_read,
            ("PUT", "/api/live/world-play-runs/v2/active"): access.resolve_hosted_play_command,
            ("GET", "/api/live/world-play-runs/v2/{run_id}"): access.resolve_hosted_play_read,
            ("GET", "/api/live/world-play-runs/v2/{run_id}/opening"): access.resolve_hosted_play_read,
            ("GET", "/api/live/world-play-runs/v2/{run_id}/review"): access.resolve_hosted_play_read,
            ("GET", "/api/live/world-session-evidence"): access.resolve_hosted_plan_world_context,
            ("GET", "/api/live/world-session-evidence/{run_id}/revisions/{revision}"): access.resolve_hosted_play_read,
            ("GET", "/api/live/world-play-runs/v2/{run_id}/content/proposals"): access.resolve_hosted_play_read,
            ("GET", "/api/live/world-play-runs/v2/{run_id}/content/proposals/{proposal_id}"): access.resolve_hosted_play_read,
            ("POST", "/api/live/world-play-runs/v2/{run_id}/content/proposals/{proposal_id}"): access.resolve_hosted_play_scene_proposal,
            ("GET", "/api/live/world-play-runs/v2/{run_id}/content"): access.resolve_hosted_play_read,
            ("GET", "/api/live/world-play-runs/v2/{run_id}/prepared-tables"): access.resolve_hosted_play_read,
            ("GET", "/api/live/world-play-runs/v2/{run_id}/content/revisions/{revision_n}"): access.resolve_hosted_play_read,
            ("GET", "/api/live/world-play-runs/v2/{run_id}/content/commands/{command_id}"): access.resolve_hosted_play_read,
            ("GET", "/api/live/world-play-runs/v2/{run_id}/prepared-tables/receipts"): access.resolve_hosted_play_table_receipts,
            ("PUT", "/api/live/world-play-runs/v2/{run_id}/prepared-tables/commands/{command_id}"): access.resolve_hosted_play_table_roll,
            ("GET", "/api/live/world-play-runs/v2/{run_id}/creation"): access.resolve_hosted_play_creation,
            ("POST", "/api/live/world-play-runs/v2/{run_id}/creation:cancel"): access.resolve_hosted_play_creation,
            ("GET", "/api/live/media/images/preparations/list"): access.resolve_hosted_image_history,
            ("GET", "/api/live/media/images/catalog"): access.resolve_hosted_image_catalog,
            ("POST", "/api/live/graph-authoring/worlds/{world_id}/graph-depictions"): access.resolve_hosted_conversation_world,
            ("POST", "/api/live/media/images/worlds/{world_id}/import"): access.resolve_hosted_conversation_world,
            ("POST", "/api/live/media/images/worlds/{world_id}/import-map"): access.resolve_hosted_conversation_world,
            ("GET", "/api/live/media/images/library"): access.resolve_hosted_media_library,
            ("GET", "/api/live/media/images/{asset_id}"): access.resolve_hosted_saved_artwork,
            ("GET", "/api/live/media/images/capabilities"): access.resolve_hosted_image_world,
            ("POST", "/api/live/media/images/generate"): access.resolve_hosted_image_world,
            ("POST", "/api/live/media/images/preparations/{action_id}/asset"): access.resolve_hosted_image_world,
            ("GET", "/api/live/media/images/preparations/{action_id}"): access.resolve_hosted_image_preparation,
            ("GET", "/api/live/media/images/{asset_id}/metadata"): access.resolve_hosted_saved_artwork,
            ("DELETE", "/api/live/media/images/{asset_id}"): access.resolve_hosted_saved_artwork,
            ("POST", "/api/live/media/images/{asset_id}/save"): access.resolve_hosted_saved_artwork,
            ("POST", "/api/live/media/images/{asset_id}/regenerate"): access.resolve_hosted_saved_artwork,
            ("GET", "/api/live/media/images/{asset_id}/original"): access.resolve_hosted_saved_artwork,
            ("GET", "/api/live/graph-preview/extraction-runs/{run_id}/build-context"): access.resolve_hosted_exact_extraction_read,
            ("GET", "/api/live/extract-promote/runs/{run_id}/review-package"): access.resolve_hosted_exact_extraction_read,
            ("GET", "/api/live/extract-promote/runs/{run_id}/worldbuilding-publication-coverage"): access.resolve_hosted_build_extraction,
            ("GET", "/api/live/extract-promote/runs/{run_id}/frozen-source-spans"): access.resolve_hosted_build_extraction,
            ("POST", "/api/live/extract-promote/runs/{run_id}/evidence-corrections"): access.resolve_hosted_worldbuilding_evidence_correction,
            ("POST", "/api/live/workspace-documents"): access.resolve_hosted_build_page_create,
            ("GET", "/api/live/workspace-documents/{document_id}"): access.resolve_hosted_build_page,
            ("PATCH", "/api/live/workspace-documents/{document_id}"): access.resolve_hosted_build_page_metadata,
            ("GET", "/api/live/workspace-documents/{document_id}/snapshot"): access.resolve_hosted_build_page,
            ("GET", "/api/live/workspace-documents/{document_id}/recap-campaigns"): access.resolve_hosted_build_page,
            ("GET", "/api/live/workspace-documents/{document_id}/native-world-source"): access.resolve_hosted_build_native_source,
            ("POST", "/api/live/workspace-documents/{document_id}/native-world-source"): access.resolve_hosted_build_native_source,
            ("GET", "/api/live/threat-drafts"): access.resolve_hosted_statblock_inventory,
            ("GET", "/api/live/saved-statblocks/lookup"): access.resolve_hosted_statblock_inventory,
            ("POST", "/api/live/agent/turn"): access.resolve_hosted_chat_turn,
            ("GET", "/api/live/agent/readiness"): HOSTED_WORLD_SCOPE_RESOLVERS[("GET", "/api/live/agent/readiness")],
            ("GET", "/api/live/agent/worlds/{world_id}/conversation"): access.resolve_hosted_conversation_world,
            ("POST", "/api/live/agent/worlds/{world_id}/conversation/new"): access.resolve_hosted_conversation_world,
            ("GET", "/api/live/agent/worlds/{world_id}/conversation/commands/{command_id}"): access.resolve_hosted_conversation_world,
            ("GET", "/api/live/agent/worlds/{world_id}/conversations"): access.resolve_hosted_conversation_world,
            ("POST", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/resume"): HOSTED_WORLD_SCOPE_RESOLVERS[("POST", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/resume")],
            **{
                key: HOSTED_WORLD_SCOPE_RESOLVERS[key]
                for operation in ("archive", "trash", "restore", "delete")
                for key in [("POST", f"/api/live/agent/worlds/{{world_id}}/conversations/{{conversation_id}}/{operation}")]
            },
            ("GET", "/api/live/agent/worlds/{world_id}/conversations/active/messages"): access.resolve_hosted_conversation_world,
            ("GET", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id:uuid}/messages"): access.resolve_hosted_conversation_world,
            ("GET", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/turns"): access.resolve_hosted_conversation_world,
            ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/context-trace/{trace_id}/export"): access.resolve_hosted_conversation_world,
            ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/context-trace/{trace_id}/prompt/{provider_attempt_id}"): access.resolve_hosted_conversation_world,
            ("POST", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/context-trace/prompts"): access.resolve_hosted_conversation_world,


            **{
                key: HOSTED_WORLD_SCOPE_RESOLVERS[key]
                for method in ("GET", "PUT")
                for key in [(method, "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/name")]
            },
            ("POST", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/turns/{turn_id}/undo"): access.resolve_hosted_conversation_world,
            ("GET", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/turns/{turn_id}/retry-attempts"): access.resolve_hosted_conversation_world,
            ("GET", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/turns/{turn_id}/discussion-retry-input"): access.resolve_hosted_conversation_world,
            ("GET", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/retry-context"): access.resolve_hosted_conversation_world,
            ("GET", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/drafts/{turn_id}"): access.resolve_hosted_conversation_world,
            ("PUT", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/drafts/{turn_id}"): access.resolve_hosted_conversation_world,
            ("GET", "/api/live/agent/worlds/{world_id}/build-proposals"): access.resolve_hosted_conversation_world,
            ("GET", "/api/live/agent/worlds/{world_id}/build-proposals/{action_id}"): access.resolve_hosted_conversation_world,
            ("GET", "/api/live/agent/worlds/{world_id}/build-proposals/{action_id}/prompt"): access.resolve_hosted_conversation_world,
            ("POST", "/api/live/agent/worlds/{world_id}/build-proposals/{action_id}/inserted"): access.resolve_hosted_build_insertion_ack,
            ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/native-source-sections/{citation_index}"): access.resolve_hosted_conversation_world,
            ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/session-records/{segment_index}/{read_id}"): access.resolve_hosted_conversation_world,
            ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/related-pages/{read_id}"): access.resolve_hosted_conversation_world,
            ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/saved-sections/{segment_index}/{section_event_id}"): access.resolve_hosted_conversation_world,
            ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/context-trace"): access.resolve_hosted_conversation_world,
            ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/saved-passage"): access.resolve_hosted_conversation_world,
            ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/connected-page-origin"): access.resolve_hosted_conversation_world,
            ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/context-trace/{trace_id}/source-passages/{source_read_event_id}"): access.resolve_hosted_conversation_world,
            ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/context-trace/{trace_id}/identities"): access.resolve_hosted_conversation_world,
            ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/context-trace/{trace_id}/steps/{sequence}/assertion"): access.resolve_hosted_conversation_world,
            ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/context-trace/{trace_id}/native-steps/{sequence}/assertion"): access.resolve_hosted_conversation_world,
            ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/rules-passages/{support_id}"): access.resolve_hosted_conversation_world,
            ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/native-body-excerpts/{citation_index}"): access.resolve_hosted_conversation_world,
            ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/source-passages/{citation_index}"): access.resolve_hosted_conversation_world,
            ("GET", "/api/live/combat/encounters/picker"): access.resolve_hosted_combat_encounter,
            ("GET", "/api/live/combat/encounters"): access.resolve_hosted_combat_encounter,
            ("POST", "/api/live/combat/encounters"): access.resolve_hosted_combat_cast,
            ("GET", "/api/live/combat/encounters/placements"): access.resolve_hosted_combat_cast,
            ("POST", "/api/live/combat/encounters/{encounter_id}/placement"): access.resolve_hosted_combat_cast,
            ("POST", "/api/live/combat/encounters/{encounter_id}/inventory"): access.resolve_hosted_combat_cast,
            ("POST", "/api/live/combat/encounters/{encounter_id}/equipment"): access.resolve_hosted_combat_cast,
            ("POST", "/api/live/combat/encounters/saved-mechanics/preview"): access.resolve_hosted_combat_encounter,
            ("POST", "/api/live/combat/encounters/accepted-mechanics/preview"): access.resolve_hosted_combat_encounter,
            ("POST", "/api/live/combat/encounters/world-mechanics/preview"): access.resolve_hosted_combat_encounter,
            ("GET", "/api/live/combat/encounters/{encounter_id}"): access.resolve_hosted_combat_encounter,
            ("POST", "/api/live/combat/encounters/{encounter_id}/cast"): access.resolve_hosted_combat_cast,
            ("GET", "/api/live/combat/encounters/{encounter_id}/effect-history"): access.resolve_hosted_combat_encounter,
            ("POST", "/api/live/combat/encounters/{encounter_id}/mechanics-adoptions"): access.resolve_hosted_combat_encounter,
            ("POST", "/api/live/combat/encounters/{encounter_id}/mechanics-adoptions:cancel"): access.resolve_hosted_combat_encounter,
            ("GET", "/api/live/combat/encounters/{encounter_id}/mechanics-adoptions/{operation_id}"): access.resolve_hosted_combat_encounter,
            ("GET", "/api/live/combat/encounters/{encounter_id}/mechanics-adoptions"): access.resolve_hosted_combat_encounter,
            ("PUT", "/api/live/combat/encounters/{encounter_id}"): access.resolve_hosted_combat_encounter,
            ("GET", "/api/live/threat-drafts/{draft_id}/mechanics-revisions/{revision_id}"): access.resolve_hosted_saved_statblock,
            ("GET", "/api/live/threat-drafts/{draft_id}/mechanics-revisions"): access.resolve_hosted_saved_statblock,
            ("GET", "/api/live/threat-drafts/{draft_id}/native-creature"): access.resolve_hosted_native_creature,
            ("POST", "/api/live/threat-drafts/{draft_id}/native-creature/prepare"): access.resolve_hosted_native_creature,
            ("POST", "/api/live/threat-drafts/{draft_id}/native-creature/confirm"): access.resolve_hosted_native_creature,
            ("DELETE", "/api/live/threat-drafts/{draft_id}/saved-statblock"): access.resolve_hosted_saved_statblock,
            ("POST", "/api/live/threat-drafts/{draft_id}/mechanics-revisions"): access.resolve_hosted_statblock_revision_save,
            ("GET", "/api/live/threat-drafts/{draft_id}/mechanics-revision-operations/{operation_id}"): access.resolve_hosted_saved_statblock,
            ("POST", "/api/live/threat-drafts/{draft_id}/mechanics-revision-operations/{operation_id}:recover"): access.resolve_hosted_saved_statblock,
            ("GET", "/api/live/world-mechanics/associations"): access.resolve_hosted_statblock_inventory,
            ("POST", "/api/live/world-mechanics/associations"): access.resolve_hosted_mechanics_association,
            ("GET", "/api/live/world-mechanics/associations/creatures"): access.resolve_hosted_plan_world_context,
            ("GET", "/api/live/world-mechanics/associations/requests/{request_id}"): access.resolve_hosted_plan_world_context,
            ("POST", "/api/live/tiptap/markdown-write/prepare"): access.resolve_hosted_build_page,
            ("POST", "/api/live/tiptap/markdown-write/commit"): access.resolve_hosted_build_page,
            ("POST", "/api/live/tiptap/markdown-write/page-save"): access.resolve_hosted_authored_page_save,
            ("POST", "/api/live/tiptap/markdown-write/plan-save"): access.resolve_hosted_plan_editor_save,
            ("POST", "/api/live/worlds/{world_id}/pdf-adventure-events/prepare"): access.resolve_hosted_build_pdf_world,
            ("POST", "/api/live/worlds/{world_id}/pdf-adventure-events/confirm"): access.resolve_hosted_build_pdf_world,
            ("POST", "/api/live/agent/worlds/{world_id}/build-source-withdrawals"): access.resolve_hosted_conversation_world,
            ("GET", PDF_REVIEW): access.resolve_hosted_build_pdf_world,
            ("POST", f"{PDF_REVIEW}/from-regions"): access.resolve_hosted_build_pdf_world,
            ("PUT", PDF_REVIEW): access.resolve_hosted_build_pdf_world,
            ("POST", f"{PDF_REVIEW}/accept/{{draft_id}}"): access.resolve_hosted_build_pdf_world,
            ("POST", f"{PDF_REVIEW}/append/{{draft_id}}"): access.resolve_hosted_build_pdf_world,
            ("GET", f"{PDF_REVIEW}/publication"): access.resolve_hosted_build_pdf_world,
            ("POST", f"{PDF_REVIEW}/publication"): access.resolve_hosted_build_pdf_world,
            ("GET", f"{PDF_REVIEW}/publication/statblock"): access.resolve_hosted_build_pdf_world,
            ("POST", f"{PDF_REVIEW}/creature-draft"): access.resolve_hosted_build_pdf_world,
            ("GET", access.WORLD_LOOKUP_PATH): access.resolve_hosted_world_lookup,
            ("POST", access.WORLD_INITIALIZE_GRAPH_PATH): access.resolve_hosted_graph_initialization,
        },
        collection_authorizers={
            ("GET", COLLECTION): access.hosted_owner_collection,
            ("POST", f"{COLLECTION}/inventory"): access.hosted_owner_inventory,
            ("POST", f"{COLLECTION}/deletion"): access.hosted_owner_deletion,
        },
    )
    unrelated_calls = []

    @app.api_route("/api/live/graph-authoring/confirm", methods=["POST"])
    @app.api_route("/api/provider", methods=["POST"])
    def unrelated():
        unrelated_calls.append(True)
        return {"secret": "must never be reached"}

    client = _OfflineClient(app)
    return SimpleNamespace(**locals())


def _payload(x, operation, world_id="managed"):
    if operation == "graph":
        return {"managed_world_id": world_id}
    body = {"managed_world_id": world_id, "operation_id": str(uuid4())}
    if operation == "prepare":
        body.update(
            native_world_id=x.lane.bound["native_world_id"],
            binding_version=3,
            expected_revision_id=x.lane.repo.get_head(
                x.lane.bound["native_world_id"]
            ).head_revision_id,
            kind="create_object",
            name="Synthetic hosted person",
            object_kind="person",
        )
    return body


def _prepare(x):
    body = _payload(x, "prepare")
    response = x.client.post("prepare", json=body)
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "prepared"
    return {key: body[key] for key in ("managed_world_id", "operation_id")}


def _assert_unchanged(x, before, journal):
    assert _snapshot(x.lane.repo) == before
    assert InMemoryExplorerStore.rows == journal


@pytest.mark.parametrize("key", ["managed", "native"])
def test_graph_open_refuses_world_removal_before_native_access(hosted, monkeypatch, application_state_dsn, key):
    import psycopg
    from application_state.world_catalog.types import NativeGraphProvisioningRecord
    from apps.live_control_server.integrations.dungeonmind import native_world_source_admission as source
    from tests.application_state.test_purge_journal import _insert

    reserved = NativeGraphProvisioningRecord(
        native_world_id="world:" + "a" * 32, provisioning_id="provision:" + "b" * 32,
    )
    hosted.records["managed"] = hosted.records["managed"].model_copy(update={"native_graph_binding": reserved})
    with psycopg.connect(application_state_dsn) as conn:
        _insert(conn, "managed" if key == "managed" else "unrelated",
                reserved.native_world_id if key == "native" else "other", target_kind="world")
    monkeypatch.setattr(source, "_repository", lambda: pytest.fail("opened a claimed Graph"))
    path = access.WORLD_INITIALIZE_GRAPH_PATH + "?managed_world_id=managed"
    response = hosted.client.request("POST", path)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "graph_initialization_failed"
    assert hosted.records["managed"].native_graph_binding == reserved


@pytest.fixture
def record_graph_repo(record_core_dsn):
    from dungeonmind.infrastructure.postgres import PostgresNativeSourceEvidenceRepository
    from dungeonmind.infrastructure.postgres.database import PostgresDatabase

    return PostgresNativeSourceEvidenceRepository(PostgresDatabase(record_core_dsn))


def test_owner_can_open_reserved_empty_graph_and_retry(
    hosted, monkeypatch, application_state_dsn, record_graph_repo, record_core_dsn,
):
    from application_state.world_catalog.types import NativeGraphProvisioningRecord
    from apps.live_control_server.integrations.dungeonmind import native_world_source_admission as source

    x = hosted
    reserved = NativeGraphProvisioningRecord(
        native_world_id="world:" + "a" * 32, provisioning_id="provision:" + "b" * 32,
    )
    x.records["managed"] = x.records["managed"].model_copy(update={"native_graph_binding": reserved})
    repository = record_graph_repo
    monkeypatch.setattr(explorer_service.native, "repository", lambda: repository)
    monkeypatch.setenv("DUNGEONMIND_WORLD_GRAPH_AUTHORITY_DATABASE_URL", record_core_dsn)
    monkeypatch.setattr(explorer_service.native, "read_repository", _REAL_NATIVE_READ_REPOSITORY)

    def check_exclusion():
        import psycopg
        from tests.application_state.test_purge_journal import _insert

        with psycopg.connect(application_state_dsn, autocommit=True) as conn:
            for world, space in (("managed", "other"), ("other", reserved.native_world_id)):
                with pytest.raises(psycopg.errors.LockNotAvailable):
                    _insert(conn, world, space, target_kind="world")
            with conn.transaction(force_rollback=True):
                _insert(conn, "unrelated", "unrelated", target_kind="world")

    def open_repository():
        check_exclusion()
        return repository

    monkeypatch.setattr(source, "_repository", open_repository)

    def save(record, *, expected_revision):
        check_exclusion()
        assert expected_revision == 1
        x.records[record.world_id] = record
        return StoredWorld(record, 2)
    monkeypatch.setattr(catalog, "save_world", save)
    path = access.WORLD_INITIALIZE_GRAPH_PATH + "?managed_world_id=managed"

    assert x.client.request("POST", path, session="other-session").status_code == 403
    assert x.client.request("POST", path, session=None).status_code == 401
    assert x.client.request("POST", path, origin="https://evil.example").status_code == 403
    assert x.client.request("POST", path + "&managed_world_id=foreign").status_code == 403
    assert repository.get_head(reserved.native_world_id) is None
    first = x.client.request("POST", path)
    assert first.status_code == 200, first.text
    assert first.json()["native_graph_binding"]["status"] == "active"
    head = repository.get_head(reserved.native_world_id)
    assert head is not None
    graph = x.client.post("graph", json={"managed_world_id": "managed"})
    assert graph.status_code == 200, graph.text
    assert graph.json()["graph"]["nodes"] == []
    retry = x.client.request("POST", path)
    assert retry.status_code == 200, retry.text
    assert repository.get_head(reserved.native_world_id) == head
    request = {
        "managed_world_id": "managed", "native_world_id": reserved.native_world_id,
        "binding_version": 1, "expected_revision_id": head.head_revision_id,
        "operation_id": str(uuid4()), "kind": "create_object",
        "name": "Hollow Bridge", "object_kind": "location",
    }
    prepared = x.client.post("prepare", json=request)
    assert prepared.status_code == 200, prepared.text
    assert prepared.json()["status"] == "prepared", prepared.text
    operation = {key: request[key] for key in ("managed_world_id", "operation_id")}
    committed = x.client.post("confirm", json=operation)
    assert committed.status_code == 200, committed.text
    assert committed.json()["status"] == "committed"
    reopened = x.client.post("graph", json={"managed_world_id": "managed"})
    assert reopened.status_code == 200, reopened.text
    assert any(node["name"] == "Hollow Bridge" for node in reopened.json()["graph"]["nodes"])
    bridge_id = committed.json()["created_node_id"]
    saved_object = {
        "resolve": "current_record",
        "scope": {"managed_world_id": "managed"},
        "selection": {"kind": "entity", "entity_id": bridge_id},
    }

    def reject_full_graph(*args, **kwargs):
        pytest.fail("The current-record read must not expand into a full Graph")

    with monkeypatch.context() as direct:
        direct.setattr(explorer_service.native, "read_context", reject_full_graph)
        details = x.client.request("POST", INSPECTION, json=saved_object)
        assert details.status_code == 200, details.text
        assert details.json()["entity"]["identity"]["entity_id"] == bridge_id
        assert details.json()["scope"]["revision_id"] == reopened.json()["graph"]["revision_id"]
        assert "Hollow Bridge" in details.text
        assert details.headers["cache-control"] == "no-store"
        assert x.client.request("POST", INSPECTION, json=saved_object, session="other-session").status_code == 403
    second = {**request, "expected_revision_id": reopened.json()["graph"]["revision_id"],
              "operation_id": str(uuid4()), "name": "Mira", "object_kind": "person"}
    assert x.client.post("prepare", json=second).json()["status"] == "prepared"
    second_result = x.client.post("confirm", json={key: second[key] for key in ("managed_world_id", "operation_id")})
    assert second_result.status_code == 200, second_result.text
    person_id = second_result.json()["created_node_id"]
    graph = second_result.json()["graph"]["graph"]
    connection = {"managed_world_id": "managed", "native_world_id": reserved.native_world_id,
                  "binding_version": 1, "expected_revision_id": graph["revision_id"],
                  "operation_id": str(uuid4()), "kind": "connect", "source_id": person_id,
                  "target_id": bridge_id, "predicate": "located_in"}
    prepared = x.client.post("prepare", json=connection)
    assert prepared.status_code == 200, prepared.text
    assert prepared.json()["status"] == "prepared", prepared.text
    result = x.client.post("confirm", json={key: connection[key] for key in ("managed_world_id", "operation_id")})
    assert result.status_code == 200, result.text
    reopened = x.client.post("graph", json={"managed_world_id": "managed"})
    assert any(edge["source_id"] == person_id and edge["target_id"] == bridge_id
               for edge in reopened.json()["graph"]["edges"])
    # A replay from the reservation cannot activate an already populated graph.
    populated = repository.get_head(reserved.native_world_id)
    x.records["managed"] = x.records["managed"].model_copy(update={"native_graph_binding": reserved})
    assert x.client.request("POST", path).status_code == 503
    assert x.records["managed"].native_graph_binding == reserved
    assert repository.get_head(reserved.native_world_id) == populated


def test_interrupted_graph_open_recovers_and_owner_revocation_prevents_activation(hosted, monkeypatch, application_state_dsn, record_graph_repo):
    from application_state.world_catalog.types import NativeGraphProvisioningRecord
    from apps.live_control_server.integrations.dungeonmind import native_world_source_admission as source

    x = hosted
    reserved = NativeGraphProvisioningRecord(
        native_world_id="world:" + "c" * 32, provisioning_id="provision:" + "d" * 32,
    )
    x.records["managed"] = x.records["managed"].model_copy(update={"native_graph_binding": reserved})
    repository = record_graph_repo
    monkeypatch.setattr(source, "_repository", lambda: repository)
    original = source._ensure_native_source_space
    def revoke_after_genesis(*args, **kwargs):
        original(*args, **kwargs)
        x.records["managed"] = x.records["managed"].model_copy(update={"owner_subject": OTHER_OWNER})
    monkeypatch.setattr(source, "_ensure_native_source_space", revoke_after_genesis)
    path = access.WORLD_INITIALIZE_GRAPH_PATH + "?managed_world_id=managed"
    assert x.client.request("POST", path).status_code == 403
    head = repository.get_head(reserved.native_world_id)
    assert head is not None
    assert x.records["managed"].native_graph_binding.status == "provisioning"
    x.records["managed"] = x.records["managed"].model_copy(update={"owner_subject": OWNER})
    monkeypatch.setattr(source, "_ensure_native_source_space", original)
    def save(record, *, expected_revision):
        assert expected_revision == 1
        x.records[record.world_id] = record
        return StoredWorld(record, 2)
    monkeypatch.setattr(catalog, "save_world", save)
    assert x.client.request("POST", path).status_code == 200
    assert repository.get_head(reserved.native_world_id) == head


def test_graph_open_rejects_unrelated_existing_genesis(hosted, monkeypatch, application_state_dsn, record_graph_repo):
    from application_state.world_catalog.types import NativeGraphProvisioningRecord
    from apps.live_control_server.integrations.dungeonmind import native_world_source_admission as source
    from dungeonmind.application.vnext import initialize_empty_knowledge_space
    from datetime import datetime, UTC

    x = hosted
    reserved = NativeGraphProvisioningRecord(
        native_world_id="world:" + "e" * 32, provisioning_id="provision:" + "f" * 32,
    )
    x.records["managed"] = x.records["managed"].model_copy(update={"native_graph_binding": reserved})
    repository = record_graph_repo
    domain, profile = source._genesis_descriptors()
    initialize_empty_knowledge_space(repository=source._genesis_repository(repository), space_id=reserved.native_world_id,
        initialization_id="unrelated-genesis", created_at=datetime(2026, 11, 10, tzinfo=UTC),
        domain_contract=domain, semantic_profile=profile)
    head = repository.get_head(reserved.native_world_id)
    monkeypatch.setattr(source, "_repository", lambda: repository)
    path = access.WORLD_INITIALIZE_GRAPH_PATH + "?managed_world_id=managed"
    assert x.client.request("POST", path).status_code == 503
    assert x.records["managed"].native_graph_binding.status == "provisioning"
    assert repository.get_head(reserved.native_world_id) == head


def test_graph_open_preserves_existing_admitted_sources(hosted, monkeypatch, application_state_dsn, record_graph_repo):
    from hashlib import sha256
    from datetime import datetime, UTC
    from application_state.world_catalog.types import NativeGraphProvisioningRecord
    from apps.live_control_server.integrations.dungeonmind import native_world_source_admission as source
    from dungeonmind.infrastructure.postgres.record_source import RecordSourceCommand
    from dungeonmind.contracts.vnext.native_source import NativeTextSourceAdmissionV1
    from graph_memory.vnext.domain_runtime import GM_LABEL

    x = hosted
    reserved = NativeGraphProvisioningRecord(
        native_world_id="world:" + "1" * 32, provisioning_id="provision:" + "2" * 32,
    )
    x.records["managed"] = x.records["managed"].model_copy(update={"native_graph_binding": reserved})
    repository = record_graph_repo
    monkeypatch.setattr(source, "_repository", lambda: repository)
    source._ensure_native_source_space(repository, "managed", reserved.native_world_id)
    text = "A lantern lights the bridge."
    body_digest = sha256(text.encode()).hexdigest()
    domain, profile = source._genesis_descriptors()
    command = RecordSourceCommand(NativeTextSourceAdmissionV1(
            space_id=reserved.native_world_id, admission_id="source-test",
            expected_parent_revision_id=repository.get_head(reserved.native_world_id).head_revision_id,
            created_at=datetime(2026, 11, 10, tzinfo=UTC), body_text=text,
            expected_body_sha256=body_digest, source_classification="dungeonbuddy.source:worldbuilding",
            authority="primary", visibility={"kind": "labels_any", "labels": [GM_LABEL]},
            origin={"namespace": "dungeonbuddy.source", "object_id": "page", "revision_id": "sha256:" + body_digest},
            spans=[dict(client_ref="span:test", evidence_role="support", start_byte=0, end_byte=len(text.encode()),
                        expected_slice_sha256=body_digest)],
    ), domain, profile, lambda *_: True)
    intent = command.prepare(repository._database)
    command.dispatch(repository._database, intent)
    receipt = command.read(repository._database, intent)
    assert receipt is not None
    head = repository.get_head(reserved.native_world_id)
    def save(record, *, expected_revision):
        x.records[record.world_id] = record
        return StoredWorld(record, expected_revision + 1)
    monkeypatch.setattr(catalog, "save_world", save)
    path = access.WORLD_INITIALIZE_GRAPH_PATH + "?managed_world_id=managed"
    result = x.client.request("POST", path)
    assert result.status_code == 200, result.text
    assert repository.get_head(reserved.native_world_id) == head
    assert head.head_revision_id == receipt.publication_receipt.published_revision_id
    assert command.read(repository._database, intent) == receipt


def test_graph_open_rejects_reservation_change_before_activation(hosted, monkeypatch, application_state_dsn, record_graph_repo):
    from application_state.world_catalog.types import NativeGraphProvisioningRecord
    from apps.live_control_server.integrations.dungeonmind import native_world_source_admission as source

    x = hosted
    reserved = NativeGraphProvisioningRecord(
        native_world_id="world:" + "5" * 32, provisioning_id="provision:" + "6" * 32,
    )
    x.records["managed"] = x.records["managed"].model_copy(update={"native_graph_binding": reserved})
    repository = record_graph_repo
    monkeypatch.setattr(source, "_repository", lambda: repository)
    original = source._ensure_native_source_space
    def change_reservation(*args, **kwargs):
        original(*args, **kwargs)
        changed = reserved.model_copy(update={"provisioning_id": "provision:" + "7" * 32})
        x.records["managed"] = x.records["managed"].model_copy(update={"native_graph_binding": changed})
    monkeypatch.setattr(source, "_ensure_native_source_space", change_reservation)
    path = access.WORLD_INITIALIZE_GRAPH_PATH + "?managed_world_id=managed"
    assert x.client.request("POST", path).status_code == 409
    assert x.records["managed"].native_graph_binding.status == "provisioning"
    assert x.records["managed"].native_graph_binding.provisioning_id == "provision:" + "7" * 32
    assert repository.get_head(reserved.native_world_id) is not None


def test_owner_inventory_scopes_one_batch_and_rechecks_access(hosted, monkeypatch):
    from application_state.world_catalog import purge

    calls = []

    def inventory(*, actor_subject, world_ids):
        calls.append((actor_subject, world_ids))
        return {"managed": purge.WorldLibraryImpact(1, 2, 3, 4, 5, 6, 7, 8)} if "managed" in world_ids else {}

    monkeypatch.setattr(purge, "world_library_impacts", inventory)
    path = f"{COLLECTION}/inventory"
    body = {"world_ids": ["managed", "foreign", "not-allowlisted"]}
    response = hosted.client.request("POST", path, json=body)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    assert list(response.json()) == ["managed"]
    assert response.json()["managed"]["turns"] == 8
    assert calls == [(OWNER, ["managed", "foreign"])]
    monkeypatch.setenv(HOSTED_WORLD_ACCESS_ENV, json.dumps({"foreign": [OWNER]}))
    assert hosted.client.request("POST", path, json=body).json() == {}
    assert calls[-1] == (OWNER, ["foreign"])


def test_owner_inventory_store_failure_leaves_the_whole_batch_unresolved(hosted, monkeypatch):
    from application_state.world_catalog import purge

    calls = []

    def unavailable(*, actor_subject, world_ids):
        calls.append((actor_subject, world_ids))
        raise RuntimeError("private storage detail")

    monkeypatch.setattr(purge, "world_library_impacts", unavailable)
    response = hosted.client.request("POST", f"{COLLECTION}/inventory",
                                     json={"world_ids": ["managed", "not-allowlisted"]})
    assert calls == [(OWNER, ["managed"])]
    assert response.status_code == 503
    assert response.json() == {"detail": {"code": "world_authorization_unavailable"}}


def test_owner_inventory_rejects_ambiguous_or_unauthenticated_requests(hosted, monkeypatch):
    from application_state.world_catalog import purge

    monkeypatch.setattr(purge, "world_library_impacts", lambda **_: pytest.fail("unexpected inventory"))
    path = f"{COLLECTION}/inventory"
    for ids in ([], ["managed"] * 2, [" managed"], list(map(str, range(65)))):
        assert hosted.client.request("POST", path, json={"world_ids": ids}).status_code == 422
    body = {"world_ids": ["managed"]}
    assert hosted.client.request("POST", path, json=body, session=None).status_code == 401
    assert hosted.client.request("POST", path + "?scope=all", json=body).status_code == 403
    assert hosted.client.request("POST", path, json={**body, "actor": OWNER}).status_code == 422


def test_owner_collection_returns_only_allowlisted_owned_sanitized_records(hosted):
    x = hosted
    before = _snapshot(x.lane.repo)
    response = x.client.request("GET", COLLECTION)
    assert response.status_code == 200, response.text
    result = response.json()
    assert [record["world_id"] for record in result["records"]] == ["managed"]
    record = result["records"][0]
    assert record["name"] == "Shared display name"
    assert set(record) == {
        "schema_version",
        "world_id",
        "name",
        "source_root_relpath",
        "created_at",
        "native_graph_binding",
    }
    assert record["native_graph_binding"] == {"status": "active", "binding_version": 3}
    for secret in (
        OWNER,
        OTHER_OWNER,
        OUTSIDER,
        "private-head",
        "native-foreign",
        "unowned",
        "not-allowlisted",
    ):
        assert secret not in response.text
    _assert_unchanged(x, before, {})


def test_alternate_owner_collection_does_not_confuse_equal_world_names(hosted):
    response = hosted.client.request("GET", COLLECTION, session="other-session")
    assert response.status_code == 200, response.text
    assert [r["world_id"] for r in response.json()["records"]] == ["foreign"]
    assert OWNER not in response.text and "managed-markdown" not in response.text


@pytest.mark.parametrize(
    "session",
    ["outsider-session", "all-session"] + [f"{p}-session" for p in WorldPermission],
)
def test_nonowners_including_each_action_grantee_get_empty_collection(hosted, session):
    response = hosted.client.request("GET", COLLECTION, session=session)
    assert response.status_code == 200, response.text
    assert response.json()["records"] == []


def test_introspected_owner_reads_actual_native_graph_without_writes(hosted):
    x = hosted
    before = _snapshot(x.lane.repo)
    response = x.client.post("graph", json=_payload(x, "graph"))
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["managed_world_id"] == "managed"
    assert result["native_world_id"] == x.lane.bound["native_world_id"]
    assert result["binding_version"] == 3
    assert (
        result["graph"]["revision_id"]
        == x.lane.repo.get_head(result["native_world_id"]).head_revision_id
    )
    assert result["graph"]["nodes"] == []
    capabilities = result["graph"]["capabilities"]
    assert capabilities["create"] and capabilities["connect"]
    assert "person" in capabilities["object_kinds"]
    assert not capabilities["rename"] and not capabilities["delete"]
    assert x.app.dependency_overrides == {}
    assert x.catalog_reads and len(x.client.dms_requests) == 1
    outbound = x.client.dms_requests[0]
    assert str(outbound.url) == f"{DMS_ORIGIN}{DMS_CURRENT_USER_PATH}"
    assert outbound.headers["cookie"] == f"{DMS_SESSION_COOKIE_NAME}=owner-session"
    _assert_unchanged(x, before, {})


def test_native_document_read_requires_the_hosted_world_owner(hosted, monkeypatch):
    from apps.live_control_server.services import native_source_inspection

    calls = []

    def document(request, principal):
        calls.append((request.scope.managed_world_id, request.source_revision_id, principal.managed_world_id))
        return {"title": "Fixture source"}

    monkeypatch.setattr(native_source_inspection, "document", document)
    path = "/api/live/native-source-inspection/document"
    request = {"scope": {"managed_world_id": "managed"}, "source_revision_id": "saved"}
    assert hosted.client.request("POST", path, json=request, session="other-session").status_code == 403
    conflict = {**request, "scope": {"managed_world_id": "foreign"}}
    assert hosted.client.request("POST", path, json=conflict).status_code == 403
    assert not calls
    response = hosted.client.request("POST", path, json=request)
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    assert calls == [("managed", "saved", "managed")]


def test_graph_add_context_uses_hosted_owner_scope(hosted, monkeypatch):
    calls = []

    def create_context(body, principal):
        calls.append((body.managed_world_id, principal.managed_world_id, principal.subject))
        return {"revision_id": "fixture-head"}

    monkeypatch.setattr(explorer_service, "create_context", create_context)
    payload = {"managed_world_id": "managed"}
    allowed = hosted.client.post("create-context", json=payload)
    assert allowed.status_code == 200, allowed.text
    assert allowed.json() == {"revision_id": "fixture-head"}
    assert allowed.headers["cache-control"] == "no-store"
    assert hosted.client.post("create-context", json={**payload, "managed_world_id": "foreign"}).status_code == 403
    assert hosted.client.post("create-context", json=payload, origin="https://foreign.example.test").status_code == 403
    assert calls == [("managed", "managed", HOSTED_OWNER)]


def test_recent_connections_require_the_hosted_world_owner(hosted, monkeypatch):
    from unittest.mock import Mock

    preview = Mock(return_value={"connections": []})
    monkeypatch.setattr(explorer_service, "recent_connections", preview)
    body = {"managed_world_id": "managed"}
    assert hosted.client.post("recent-connections", json=body, session="other-session").status_code == 403
    assert hosted.client.post("recent-connections", json={**body, "managed_world_id": "foreign"}).status_code == 403
    assert hosted.client.post("recent-connections", json=body, origin="https://foreign.example.test").status_code == 403
    preview.assert_not_called()
    allowed = hosted.client.post("recent-connections", json=body)
    assert allowed.status_code == 200 and allowed.json() == {"connections": []}
    assert "no-store" in allowed.headers["cache-control"]
    assert preview.call_args.args[1].managed_world_id == "managed"
    assert preview.call_args.args[1].subject == HOSTED_OWNER


def test_graph_find_uses_hosted_owner_scope(hosted, monkeypatch):
    from unittest.mock import Mock

    find = Mock(return_value={"matches": []})
    monkeypatch.setattr(explorer_service, "find_objects", find)
    payload = {"managed_world_id": "managed", "query": "Élodie"}
    allowed = hosted.client.post("find", json=payload)
    assert allowed.status_code == 200, allowed.text
    assert allowed.headers["cache-control"] == "no-store"
    request, principal = find.call_args.args
    assert (request.managed_world_id, request.query) == ("managed", "Élodie")
    assert (principal.managed_world_id, principal.subject) == ("managed", HOSTED_OWNER)

    assert hosted.client.post("find", json={**payload, "managed_world_id": "foreign"}).status_code == 403
    assert hosted.client.post("find", json={**payload, "revision_id": "client-selected"}).status_code == 403
    assert hosted.client.post("find", json=payload, origin="https://foreign.example.test").status_code == 403
    assert find.call_count == 1


def test_unresolved_document_mentions_require_current_world_owner(hosted, monkeypatch):
    from application_state.ingest import document_publication

    calls = []

    def find(world, query):
        calls.append((world, query))
        return [{"document_id": "fixture", "title": "Tideglass notes", "label": "Élodie"}]

    monkeypatch.setattr(document_publication, "search_unresolved_document_mentions", find)
    payload = {"managed_world_id": "managed", "query": "Élodie"}
    path = "mentions/search"
    owner = hosted.client.post(path, json=payload)
    assert owner.status_code == 200, owner.text
    assert owner.json()["matches"][0]["label"] == "Élodie"
    assert hosted.client.post(path, json={**payload, "managed_world_id": "foreign"}).status_code == 403
    assert hosted.client.post(path, json=payload, origin="https://foreign.example.test").status_code == 403
    assert calls == [("managed", "Élodie")]


def test_hosted_graph_response_checks_static_owner_and_binding_once_at_each_boundary(
    hosted, monkeypatch, application_state_dsn,
):
    import psycopg
    from application_state.ingest import document_publication

    catalog.save_world(hosted.records["managed"], expected_revision=0)
    monkeypatch.setattr(catalog, "get_world_owner", _REAL_WORLD_OWNER)
    monkeypatch.setattr(catalog, "get_world_binding", _REAL_WORLD_BINDING)
    execute = psycopg.Cursor.execute
    app_reads = []

    def capture(cursor, query, *args, **kwargs):
        if isinstance(query, str):
            if "SELECT owner_subject FROM workspace.managed_world" in query:
                app_reads.append("owner")
            elif "workspace.world_native_binding" in query:
                app_reads.append("owner and binding" if "world.owner_subject" in query else "binding")
        return execute(cursor, query, *args, **kwargs)

    monkeypatch.setattr(psycopg.Cursor, "execute", capture)
    payload = {"managed_world_id": "managed", "query": "Harbor"}
    allowed = hosted.client.post("mentions/search", json=payload)
    assert allowed.status_code == 200 and allowed.json()["matches"] == []
    # The mention lookup itself reads a binding between the two response guards.
    assert app_reads == ["owner", "owner", "owner and binding", "binding", "owner and binding"]

    def revoke_before_response(world_id, query):
        with psycopg.connect(application_state_dsn) as conn:
            conn.execute(
                "UPDATE workspace.managed_world SET owner_subject=%s WHERE world_id=%s",
                (OTHER_OWNER, world_id),
            )
        return [{"label": "Hidden fixture"}]

    monkeypatch.setattr(document_publication, "search_unresolved_document_mentions", revoke_before_response)
    denied = hosted.client.post("mentions/search", json=payload)
    assert denied.status_code == 403 and "matches" not in denied.json()


def test_owner_prepare_confirm_recovery_use_native_receipt_and_subject_scope(hosted):
    x = hosted
    body = _prepare(x)
    assert (HOSTED_OWNER, "managed", body["operation_id"]) in InMemoryExplorerStore.rows
    committed = x.client.post("confirm", json=body)
    assert committed.status_code == 200, committed.text
    first = committed.json()
    assert first["status"] == "committed"
    assert first["created_node_id"].startswith("ent:")
    assert first["created_node_id"] in {
        node["id"] for node in first["graph"]["graph"]["nodes"]
    }
    after = _snapshot(x.lane.repo)
    recovered = x.client.post("operations/read", json=body)
    replayed = x.client.post("confirm", json=body)
    for response in (recovered, replayed):
        assert response.status_code == 200, response.text
        assert response.json()["created_node_id"] == first["created_node_id"]
        assert response.json()["status"] == "committed"
    assert _snapshot(x.lane.repo) == after



def _interrupted_owner_prepare(x, monkeypatch):
    request = _payload(x, "prepare")
    original = InMemoryExplorerStore.mark_prepared

    def interrupted(*args, **kwargs):
        raise RuntimeError("synthetic interruption before the review journal write")

    monkeypatch.setattr(InMemoryExplorerStore, "mark_prepared", interrupted)
    response = x.client.post("prepare", json=request)
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "unknown"
    monkeypatch.setattr(InMemoryExplorerStore, "mark_prepared", original)
    return request, {key: request[key] for key in ("managed_world_id", "operation_id")}


def test_owner_interrupted_prepare_recovers_exact_draft_without_duplicate_admission(
    hosted, monkeypatch
):
    x = hosted
    request, lookup = _interrupted_owner_prepare(x, monkeypatch)
    after_admission = _snapshot(x.lane.repo)
    result = x.client.post("operations/read", json=lookup)
    assert result.status_code == 200, result.text
    assert result.json()["status"] == "unknown"
    assert result.json()["recovery_action"] == "retry_prepare"
    assert _snapshot(x.lane.repo) == after_admission
    changed = x.client.post("prepare", json={**request, "name": "Different request"})
    assert changed.status_code == 409
    assert changed.json()["detail"]["code"] == "operation_id_conflict"
    recovered = x.client.post("prepare", json=request)
    assert recovered.status_code == 200, recovered.text
    assert recovered.json()["status"] == "prepared"
    assert recovered.json()["operation_id"] == request["operation_id"]
    assert _snapshot(x.lane.repo) == after_admission
    committed = x.client.post("confirm", json=lookup)
    assert committed.status_code == 200, committed.text
    assert committed.json()["status"] == "committed"
    assert sum(node["name"] == request["name"] for node in committed.json()["graph"]["graph"]["nodes"]) == 1


@pytest.mark.parametrize("session", ["other-session", "all-session"])
def test_nonowner_cannot_discover_or_retry_an_interrupted_owner_prepare(
    hosted, monkeypatch, session
):
    x = hosted
    request, lookup = _interrupted_owner_prepare(x, monkeypatch)
    before, journal = _snapshot(x.lane.repo), copy.deepcopy(InMemoryExplorerStore.rows)
    for operation, body in (("operations/read", lookup), ("prepare", request)):
        response = x.client.post(operation, session=session, json=body)
        assert response.status_code == 403, response.text
        assert "recovery_action" not in response.json()
        _assert_unchanged(x, before, journal)


@pytest.mark.parametrize("revoke", ["owner", "binding"])
def test_interrupted_prepare_retry_advice_is_withheld_after_midread_revocation(
    hosted, monkeypatch, revoke
):
    x = hosted
    _, lookup = _interrupted_owner_prepare(x, monkeypatch)
    before, journal = _snapshot(x.lane.repo), copy.deepcopy(InMemoryExplorerStore.rows)
    original = InMemoryExplorerStore.get_operation
    record = x.records["managed"]

    def get_operation_and_revoke(store, operation_id):
        result = original(store, operation_id)
        change = {"owner_subject": OTHER_OWNER} if revoke == "owner" else {
            "native_graph_binding": record.native_graph_binding.model_copy(
                update={"native_world_id": "native-foreign", "binding_version": 4}
            )
        }
        x.records["managed"] = record.model_copy(update=change)
        return result

    monkeypatch.setattr(InMemoryExplorerStore, "get_operation", get_operation_and_revoke)
    response = x.client.post("operations/read", json=lookup)
    assert response.status_code == (403 if revoke == "owner" else 409), response.text
    assert "recovery_action" not in response.json() and "status" not in response.json()
    _assert_unchanged(x, before, journal)

def test_hosted_subject_cannot_recover_local_operator_journal(hosted, monkeypatch):
    x = hosted
    monkeypatch.setenv(DEPLOYMENT_ENVIRONMENT_ENV, "local")
    monkeypatch.setenv(AUTH_MODE_ENV, "local_operator")
    local_body = _payload(x, "prepare")
    local = x.client.post(
        "prepare",
        session=None,
        headers={"Authorization": f"Bearer {TOKEN}"},
        json=local_body,
    )
    assert local.status_code == 200, local.text
    assert local.json()["status"] == "prepared"
    local_key = ("local_operator", "managed", local_body["operation_id"])
    local_row = copy.deepcopy(InMemoryExplorerStore.rows[local_key])

    # An opaque DMS subject may equal a local identity string, but the two
    # authentication domains must never share operations or native receipt IDs.
    x.client.subjects["owner-session"] = "local_operator"
    x.records["managed"] = x.records["managed"].model_copy(
        update={"owner_subject": "local_operator"}
    )
    monkeypatch.setenv(DEPLOYMENT_ENVIRONMENT_ENV, "production")
    monkeypatch.setenv(AUTH_MODE_ENV, "hosted_dms")
    monkeypatch.setenv(
        HOSTED_WORLD_ACCESS_ENV, json.dumps({"managed": ["local_operator"]})
    )
    lookup = {key: local_body[key] for key in ("managed_world_id", "operation_id")}
    before = _snapshot(x.lane.repo)
    for operation in ("operations/read", "confirm"):
        response = x.client.post(operation, json=lookup)
        assert response.status_code == (
            200 if operation == "operations/read" else 404
        ), response.text
        if operation == "operations/read":
            assert response.json()["status"] == "not_found"
        else:
            assert response.json()["detail"]["code"] == "operation_not_found"
        assert "review" not in response.json() and "graph" not in response.json()
    assert _snapshot(x.lane.repo) == before

    hosted_body = _payload(x, "prepare")
    hosted_body["operation_id"] = local_body["operation_id"]
    prepared = x.client.post("prepare", json=hosted_body)
    assert prepared.status_code == 200, prepared.text
    assert prepared.json()["status"] == "prepared"
    hosted_row = InMemoryExplorerStore.rows[
        ("hosted_dms:local_operator", "managed", local_body["operation_id"])
    ]
    assert hosted_row["source_admission_id"] != local_row["source_admission_id"]
    assert InMemoryExplorerStore.rows[local_key] == local_row


@pytest.mark.parametrize("operation", OPERATIONS)
@pytest.mark.parametrize(
    "session",
    ["other-session", "outsider-session", "all-session"]
    + [f"{p}-session" for p in WorldPermission],
)
def test_allowlist_or_action_grants_never_make_a_nonowner_native_gm(
    hosted, operation, session
):
    x = hosted
    before = _snapshot(x.lane.repo)
    response = x.client.post(operation, session=session, json=_payload(x, operation))
    assert response.status_code == 403, response.text
    assert "Synthetic hosted person" not in response.text
    _assert_unchanged(x, before, {})


@pytest.mark.parametrize("operation", OPERATIONS)
@pytest.mark.parametrize(
    "world_id", ["foreign", "unowned", "not-allowlisted", "does-not-exist"]
)
def test_owned_id_cannot_select_foreign_unowned_hidden_or_missing_world(
    hosted, operation, world_id
):
    x = hosted
    before = _snapshot(x.lane.repo)
    response = x.client.post(operation, json=_payload(x, operation, world_id))
    assert response.status_code == 403, response.text
    assert "private-head" not in response.text
    _assert_unchanged(x, before, {})


def test_exact_draft_lookup_keeps_hosted_owner_scope_and_does_not_confirm(hosted):
    x = hosted
    draft = _payload(x, "prepare")
    assert x.client.post("prepare", json=draft).json()["status"] == "prepared"
    before, journal = _snapshot(x.lane.repo), copy.deepcopy(InMemoryExplorerStore.rows)
    for options in ({"session": "other-session"}, {"origin": None}):
        denied = x.client.post("operations/read", json=draft, **options)
        assert denied.status_code == 403 and draft["name"] not in denied.text
    assert x.client.post("operations/read", json=draft).json()["status"] == "prepared"
    assert x.client.post("operations/read", json=draft | {"name": "changed"}).status_code == 409
    _assert_unchanged(x, before, journal)


@pytest.mark.parametrize("operation", ["confirm", "operations/read"])
def test_guessed_operation_does_not_cross_principal_or_world(hosted, operation):
    x = hosted
    prepared = _prepare(x)
    before, journal = _snapshot(x.lane.repo), copy.deepcopy(InMemoryExplorerStore.rows)
    # Another real owner can enter their own World, but cannot recover alpha's journal.
    response = x.client.post(
        operation,
        session="other-session",
        json={**prepared, "managed_world_id": "foreign"},
    )
    if operation == "confirm":
        assert response.status_code == 404, response.text
    else:
        assert response.status_code == 200, response.text
        assert response.json() == {
            "schema": "dmb_native_graph_explorer_v1",
            "operation_id": prepared["operation_id"],
            "managed_world_id": "foreign",
            "native_world_id": "native-foreign",
            "binding_version": 3,
            "status": "not_found",
        }
    assert "Synthetic hosted person" not in response.text
    assert "review" not in response.json()
    _assert_unchanged(x, before, journal)


@pytest.mark.parametrize("operation", OPERATIONS)
@pytest.mark.parametrize("origin", [None, "https://foreign.example.test", "null"])
def test_all_hosted_explorer_posts_require_trusted_origin(hosted, operation, origin):
    x = hosted
    before = _snapshot(x.lane.repo)
    response = x.client.post(operation, origin=origin, json=_payload(x, operation))
    assert response.status_code == 403, response.text
    assert x.catalog_reads == []
    _assert_unchanged(x, before, {})


@pytest.mark.parametrize(
    ("session", "status"),
    [
        (None, 401),
        ("expired-session", 401),
        ("unavailable-session", 503),
        ("timeout-session", 503),
        ("redirect-session", 503),
        ("malformed-session", 503),
    ],
)
@pytest.mark.parametrize("collection", [False, True])
def test_expired_or_failed_dms_never_reaches_app_or_native_authority(
    hosted, session, status, collection
):
    x = hosted
    before = _snapshot(x.lane.repo)
    if collection:
        response = x.client.request("GET", COLLECTION, session=session)
    else:
        response = x.client.post("graph", session=session, json=_payload(x, "graph"))
    assert response.status_code == status, response.text
    assert x.catalog_reads == []
    assert len(x.client.dms_requests) == (0 if session is None else 1)
    _assert_unchanged(x, before, {})


@pytest.mark.parametrize("session", [None, "outsider-session"])
def test_caller_identity_role_and_local_bearer_cannot_replace_dms_owner(
    hosted, session
):
    x = hosted
    before = _snapshot(x.lane.repo)
    response = x.client.post(
        "graph",
        session=session,
        json=_payload(x, "graph"),
        headers={
            "X-User-ID": OWNER,
            "X-Subject": OWNER,
            "X-Role": "gm",
            "X-Forwarded-User": OWNER,
            "Authorization": f"Bearer {TOKEN}",
        },
    )
    assert response.status_code == (401 if session is None else 403), response.text
    for outbound in x.client.dms_requests:
        assert "authorization" not in outbound.headers
        assert "x-user-id" not in outbound.headers
        assert "x-role" not in outbound.headers
    _assert_unchanged(x, before, {})


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"managedWorldId": "managed"},
        {"managed_world_id": ["managed"]},
        {"managed_world_id": " managed"},
        {"managed_world_id": "managed", "role": "gm"},
        {"managed_world_id": "managed", "world_id": "foreign"},
        {"managed_world_id": "managed", "nested": {"worldId": "foreign"}},
    ],
)
def test_hostile_graph_payload_is_denied_before_catalog_or_graph(hosted, body):
    x = hosted
    before = _snapshot(x.lane.repo)
    response = x.client.post("graph", json=body)
    assert response.status_code == 403, response.text
    assert x.catalog_reads == []
    _assert_unchanged(x, before, {})


@pytest.mark.parametrize(
    "raw",
    [
        '{"managed_world_id":"managed","managed_world_id":"foreign"}',
        '{"managed_world_id":"managed","managed_world_id":"managed"}',
        '{"managed_world_id":"managed"',
        "[]",
        "null",
    ],
)
def test_malformed_or_duplicate_json_never_reaches_catalog(hosted, raw):
    response = hosted.client.post(
        "graph", content=raw, headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 403, response.text
    assert hosted.catalog_reads == []


@pytest.mark.parametrize("operation", OPERATIONS)
@pytest.mark.parametrize(
    "query",
    [
        "world_id=foreign",
        "managed_world_id=managed&managed_world_id=foreign",
        "managed_world_id=managed&managed_world_id=managed",
        "worldId=managed",
        "native_world_id=native-foreign",
        "unexpected=ignored",
    ],
)
def test_query_selector_cannot_override_typed_body_scope(hosted, operation, query):
    x = hosted
    before = _snapshot(x.lane.repo)
    response = x.client.request(
        "POST", f"{EXPLORER}/{operation}?{query}", json=_payload(x, operation)
    )
    assert response.status_code == 403, response.text
    _assert_unchanged(x, before, {})


@pytest.mark.parametrize(
    "query",
    ["world_id=foreign", "managed_world_id=managed", "worldId=managed&worldId=foreign"],
)
def test_collection_cannot_be_used_as_a_world_selector_bypass(hosted, query):
    response = hosted.client.request("GET", f"{COLLECTION}?{query}")
    assert response.status_code == 403, response.text


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", COLLECTION),
        ("PUT", f"{COLLECTION}/managed/native-graph-binding"),
        ("POST", f"{COLLECTION}/managed/native-graph-binding/deactivate"),
        ("GET", f"{COLLECTION}/"),
        ("HEAD", COLLECTION),
        ("GET", f"{EXPLORER}/graph"),
        ("POST", f"{EXPLORER}/graph/"),
        ("POST", f"{CATALOG}/"),
        ("POST", "/api/live/native-graph-inspection/source"),
        ("POST", "/api/live/graph-authoring/confirm"),
        ("POST", "/api/provider"),
    ],
)
def test_exact_route_registration_does_not_open_other_capabilities(
    hosted, method, path
):
    x = hosted
    before = _snapshot(x.lane.repo)
    response = x.client.request(method, path, json={"managed_world_id": "managed"})
    assert response.status_code == 403, response.text
    assert x.unrelated_calls == [] and x.catalog_reads == []
    _assert_unchanged(x, before, {})


@pytest.mark.parametrize("collection", [False, True])
def test_catalog_failure_is_closed_and_does_not_reveal_internal_error(
    hosted, monkeypatch, collection
):
    def unavailable(*_):
        raise ApplicationStateUnavailableError("synthetic-private-catalog-coordinate")

    monkeypatch.setattr(catalog, "get_world", unavailable)
    monkeypatch.setattr(catalog, "list_owned_worlds", unavailable)
    response = (
        hosted.client.request("GET", COLLECTION)
        if collection
        else hosted.client.post("graph", json=_payload(hosted, "graph"))
    )
    assert response.status_code in {403, 503}, response.text
    assert "synthetic-private-catalog-coordinate" not in response.text


@pytest.mark.parametrize("operation", ["confirm", "operations/read"])
@pytest.mark.parametrize("revoke", ["owner", "allowlist"])
def test_revocation_after_prepare_denies_confirm_and_recovery_without_effects(
    hosted, monkeypatch, operation, revoke
):
    x = hosted
    body = _prepare(x)
    before, journal = _snapshot(x.lane.repo), copy.deepcopy(InMemoryExplorerStore.rows)
    if revoke == "owner":
        x.records["managed"] = x.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER}
        )
    else:
        monkeypatch.setenv(
            HOSTED_WORLD_ACCESS_ENV, json.dumps({"managed": [OTHER_OWNER]})
        )
    response = x.client.post(operation, json=body)
    assert response.status_code == 403, response.text
    assert "review" not in response.json()
    _assert_unchanged(x, before, journal)


def test_owner_transfer_cannot_recover_previous_owners_operation(hosted):
    x = hosted
    body = _prepare(x)
    x.records["managed"] = x.records["managed"].model_copy(
        update={"owner_subject": OTHER_OWNER}
    )
    before, journal = _snapshot(x.lane.repo), copy.deepcopy(InMemoryExplorerStore.rows)
    response = x.client.post("operations/read", json=body, session="other-session")
    assert response.status_code == 200, response.text
    assert response.json() == {
        "schema": "dmb_native_graph_explorer_v1",
        "operation_id": body["operation_id"],
        "managed_world_id": "managed",
        "native_world_id": x.lane.bound["native_world_id"],
        "binding_version": 3,
        "status": "not_found",
    }
    assert "Synthetic hosted person" not in response.text
    _assert_unchanged(x, before, journal)


def test_local_native_bearer_behavior_remains_available_only_on_loopback(
    hosted, monkeypatch
):
    x = hosted
    monkeypatch.setenv(DEPLOYMENT_ENVIRONMENT_ENV, "local")
    monkeypatch.setenv(AUTH_MODE_ENV, "local_operator")
    response = x.client.post(
        "graph",
        session=None,
        origin=None,
        headers={"Authorization": f"Bearer {TOKEN}"},
        json=_payload(x, "graph"),
    )
    assert response.status_code == 200, response.text
    assert x.client.dms_requests == []
    denied = x.client.post(
        "graph", session=None, origin=None, json=_payload(x, "graph")
    )
    assert denied.status_code == 401


@pytest.mark.parametrize(
    "proxy_header",
    [
        "Forwarded",
        "X-Forwarded-For",
        "X-Forwarded-Host",
        "X-Forwarded-Proto",
        "X-Real-IP",
    ],
)
def test_local_bearer_is_not_usable_through_forwarding_proxy(
    hosted, monkeypatch, proxy_header
):
    x = hosted
    monkeypatch.setenv(DEPLOYMENT_ENVIRONMENT_ENV, "local")
    monkeypatch.setenv(AUTH_MODE_ENV, "local_operator")
    response = x.client.post(
        "graph",
        session=None,
        headers={"Authorization": f"Bearer {TOKEN}", proxy_header: "127.0.0.1"},
        json=_payload(x, "graph"),
    )
    assert response.status_code == 403, response.text
    assert x.catalog_reads == [] and x.client.dms_requests == []


def test_local_bearer_cannot_cross_nonloopback_peer(hosted, monkeypatch):
    x = hosted
    monkeypatch.setenv(DEPLOYMENT_ENVIRONMENT_ENV, "local")
    monkeypatch.setenv(AUTH_MODE_ENV, "local_operator")
    x.client.peer = "203.0.113.42"
    response = x.client.post(
        "graph",
        session=None,
        headers={"Authorization": f"Bearer {TOKEN}"},
        json=_payload(x, "graph"),
    )
    assert response.status_code == 403, response.text
    assert x.catalog_reads == [] and x.client.dms_requests == []


def test_collection_revalidates_ownership_after_middleware_admission(
    hosted, monkeypatch
):
    x = hosted
    original = catalog.list_owned_worlds
    read_collection = access.revalidate_hosted_owner_collection
    calls = []

    def track(*args):
        calls.append(True)
        return original(*args)

    def transfer_before_route_read(request):
        assert request.state.hosted_world_collection == {"owner_listing": True}
        assert calls == []
        x.records["managed"] = x.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER}
        )
        return read_collection(request)

    monkeypatch.setattr(catalog, "list_owned_worlds", track)
    monkeypatch.setattr(access, "revalidate_hosted_owner_collection", transfer_before_route_read)
    response = x.client.request("GET", COLLECTION)
    assert response.status_code == 200, response.text
    assert response.json()["records"] == []
    assert len(calls) == 1


def test_compact_graph_consolidates_service_authority_checks(hosted, monkeypatch):
    x = hosted
    checks = []
    read_binding = catalog.get_world_binding

    def record_service_check(world_id, **options):
        checks.append((world_id, options.get("required_owner_subject")))
        return read_binding(world_id, **options)

    monkeypatch.setattr(catalog, "get_world_binding", record_service_check)
    body = {**_payload(x, "graph"), "compact": True}
    response = x.client.post("graph", json=body)
    assert response.status_code == 200, response.text
    assert response.json()["schema"] == "dmb_native_graph_explorer_compact_v1"
    assert checks == [("managed", OWNER)] * 2
    assert x.catalog_reads == ["managed"] * 4


@pytest.mark.parametrize("dynamic", [False, True])
@pytest.mark.parametrize("display_requested", [False, True])
def test_hosted_graph_checks_owner_without_loading_world_grants(
    hosted, monkeypatch, application_state_dsn, dynamic, display_requested,
):
    import psycopg

    saved = catalog.save_world(hosted.records["managed"], expected_revision=0)
    assert saved.record.access_grants
    monkeypatch.setattr(catalog, "get_world", lambda *_: pytest.fail("read full World for owner check"))
    monkeypatch.setattr(catalog, "get_world_owner", _REAL_WORLD_OWNER)
    monkeypatch.setattr(catalog, "get_world_binding", _REAL_WORLD_BINDING)
    if dynamic:
        from tests.application_state.test_hosted_world_creation_postgres import _enable

        monkeypatch.setenv(HOSTED_WORLD_ACCESS_ENV, json.dumps({"foreign": [OTHER_OWNER]}))
        monkeypatch.setenv("DMB_HOSTED_OWNER_CREATION_CAPABILITY", "1")
        _enable(application_state_dsn)
        with psycopg.connect(application_state_dsn) as conn:
            conn.execute(
                "INSERT INTO workspace.hosted_world_admission(world_id, creator_subject) VALUES (%s, %s)",
                ("managed", OWNER),
            )
    else:
        monkeypatch.delenv("DMB_HOSTED_OWNER_CREATION_CAPABILITY", raising=False)

    execute = psycopg.Cursor.execute
    owner_reads = []
    admission_reads = []
    binding_reads = []

    def capture(cursor, query, *args, **kwargs):
        if isinstance(query, str):
            if query.lstrip().startswith("SELECT") and "FROM workspace.hosted_world_creation_policy" in query:
                admission_reads.append(query)
            elif "SELECT owner_subject FROM workspace.managed_world" in query:
                owner_reads.append(query)
            elif "workspace.world_native_binding" in query:
                binding_reads.append(query)
        return execute(cursor, query, *args, **kwargs)

    monkeypatch.setattr(psycopg.Cursor, "execute", capture)
    body = {**_payload(hosted, "graph"), "compact": True}
    headers = {"X-Buddy-Graph-Projection": "1", "X-Buddy-Graph-Display": "1"} if display_requested else {}
    allowed = hosted.client.post("graph", json=body, headers=headers)
    assert allowed.status_code == 200, allowed.text
    assert bool(allowed.headers.get("X-Buddy-Graph-Revalidation")) == display_requested
    assert len(binding_reads) == 2
    assert all("application_state.schema_migrations" in query for query in binding_reads)
    assert all(("workspace.graph_support_generation" in query) == display_requested for query in binding_reads)
    if dynamic:
        assert len(admission_reads) >= 4 and not owner_reads
        assert all("world.owner_subject" not in query for query in binding_reads)
    else:
        assert len(owner_reads) == 2 and not admission_reads
        assert all("world.owner_subject" in query for query in binding_reads)
        assert all("application_state.schema_migrations" in query for query in owner_reads)

    pack = explorer_service._compact_graph_envelope

    def revoke_at_response(envelope):
        result = pack(envelope)
        with psycopg.connect(application_state_dsn) as conn:
            if dynamic:
                conn.execute(
                    "UPDATE workspace.hosted_world_admission SET revoked_at=clock_timestamp() WHERE world_id=%s",
                    ("managed",),
                )
            else:
                conn.execute(
                    "UPDATE workspace.managed_world SET owner_subject=%s WHERE world_id=%s",
                    (OTHER_OWNER, "managed"),
                )
        return result

    monkeypatch.setattr(explorer_service, "_compact_graph_envelope", revoke_at_response)
    denied = hosted.client.post("graph", json=body, headers={"X-Buddy-Graph-Projection": "1"})
    assert denied.status_code == 403
    assert "graph" not in denied.json() and "X-Buddy-Graph-Projection" not in denied.headers


@pytest.mark.parametrize("change, expected_status", [("owner", 403), ("binding", 409)])
def test_compact_graph_checks_authority_after_packing(hosted, monkeypatch, change, expected_status):
    x = hosted
    pack = explorer_service._compact_graph_envelope

    def change_authority(envelope):
        result = pack(envelope)
        record = x.records["managed"]
        update = {"owner_subject": OTHER_OWNER} if change == "owner" else {
            "native_graph_binding": record.native_graph_binding.model_copy(update={"binding_version": 4}),
        }
        x.records["managed"] = record.model_copy(update=update)
        return result

    monkeypatch.setattr(explorer_service, "_compact_graph_envelope", change_authority)
    response = x.client.post("graph", json={**_payload(x, "graph"), "compact": True})
    assert response.status_code == expected_status, response.text
    assert "graph" not in response.json()


@pytest.mark.parametrize("timing", [False, True])
@pytest.mark.parametrize("binding_unavailable", [False, True])
def test_compact_graph_withholds_result_on_revocation_during_final_binding_read(
    hosted, monkeypatch, timing, binding_unavailable,
):
    x = hosted
    binding = catalog.get_world_binding
    guard = explorer_service._assert_binding
    body = {**_payload(x, "graph"), "compact": True}
    first = x.client.post("graph", json=body, headers={"X-Buddy-Graph-Projection": "1"})
    assert first.status_code == 200, first.text

    def revoke_during_binding(world_id, **options):
        record = x.records["managed"]
        x.records["managed"] = record.model_copy(update={"owner_subject": OTHER_OWNER})
        if binding_unavailable:
            raise ApplicationStateUnavailableError("binding unavailable")
        return binding(world_id, **options)

    def guard_with_revocation(expected, principal, **kwargs):
        monkeypatch.setattr(catalog, "get_world_binding", revoke_during_binding)
        return guard(expected, principal, **kwargs)

    monkeypatch.setattr(explorer_service, "_assert_binding", guard_with_revocation)
    headers = {"X-Buddy-Graph-Projection": first.headers["x-buddy-graph-projection"]}
    if timing:
        headers["X-Buddy-Graph-Timing"] = "1"
    response = x.client.post("graph", json=body, headers=headers)
    assert response.status_code == 403, response.text
    assert "graph" not in response.json()
    assert "server-timing" not in response.headers
    assert "x-buddy-graph-projection" not in response.headers


def test_graph_result_is_withheld_when_owner_changes_during_native_read(
    hosted, monkeypatch
):
    x = hosted
    before = _snapshot(x.lane.repo)

    def read_repository_and_revoke(**_):
        x.records["managed"] = x.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER}
        )
        return x.lane.repo

    monkeypatch.setattr(
        explorer_service.native, "read_repository", read_repository_and_revoke
    )
    response = x.client.post("graph", json=_payload(x, "graph"))
    assert response.status_code == 403, response.text
    assert "graph" not in response.json()
    _assert_unchanged(x, before, {})


@pytest.mark.parametrize("operation", ["prepare", "confirm"])
def test_revocation_at_journal_checkpoint_prevents_next_native_publication(
    hosted, monkeypatch, operation
):
    x = hosted
    body = _payload(x, "prepare") if operation == "prepare" else _prepare(x)
    before = _snapshot(x.lane.repo)
    checkpoints = []

    def revoke_at_checkpoint(_store):
        checkpoints.append(True)
        x.records["managed"] = x.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER}
        )

    monkeypatch.setattr(InMemoryExplorerStore, "checkpoint", revoke_at_checkpoint)
    response = x.client.post(operation, json=body)
    assert checkpoints
    assert response.status_code == 403, response.text
    assert "review" not in response.json() and "graph" not in response.json()
    assert _snapshot(x.lane.repo) == before
    # A retained uncertainty marker is allowed; it cannot imply publication.
    assert (
        InMemoryExplorerStore.rows[(HOSTED_OWNER, "managed", body["operation_id"])][
            "status"
        ]
        == "unknown"
    )


@pytest.mark.parametrize("operation", ["prepare", "confirm", "operations/read"])
def test_operation_payloads_cannot_smuggle_extra_authority_fields(hosted, operation):
    x = hosted
    body = _payload(x, operation)
    body["principal_subject"] = OWNER
    response = x.client.post(operation, json=body)
    assert response.status_code == 403, response.text
    assert x.catalog_reads == [] and InMemoryExplorerStore.rows == {}


@pytest.mark.parametrize("field", ["native_world_id", "binding_version"])
def test_owner_cannot_supply_a_foreign_native_binding_for_prepare(hosted, field):
    x = hosted
    body = _payload(x, "prepare")
    body[field] = "native-foreign" if field == "native_world_id" else 4
    before = _snapshot(x.lane.repo)
    response = x.client.post("prepare", json=body)
    assert response.status_code == 409, response.text
    _assert_unchanged(x, before, {})


def test_collection_rejects_body_even_when_selector_matches_owner(hosted):
    response = hosted.client.request(
        "GET", COLLECTION, json={"managed_world_id": "managed"}
    )
    assert response.status_code == 403, response.text
    assert hosted.catalog_reads == []


@pytest.mark.parametrize(
    ("operation", "committed"),
    [
        ("confirm", False),
        ("confirm", True),
        ("operations/read", True),
    ],
)
def test_revocation_during_runtime_setup_prevents_commit_or_recovery_dispatch(
    hosted, monkeypatch, operation, committed
):
    x = hosted
    body = _prepare(x)
    if committed:
        response = x.client.post("confirm", json=body)
        assert response.status_code == 200 and response.json()["status"] == "committed"
    before = _snapshot(x.lane.repo)
    original = explorer_service.transport.runtime
    setups, dispatches = [], []

    def runtime_and_revoke(*args, **kwargs):
        runtime = original(*args, **kwargs)
        setups.append(True)
        x.records["managed"] = x.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER}
        )

        def dispatch(*dispatch_args, **dispatch_kwargs):
            dispatches.append(True)
            return runtime.commit_prepared_change(*dispatch_args, **dispatch_kwargs)

        return SimpleNamespace(commit_prepared_change=dispatch)

    monkeypatch.setattr(explorer_service.transport, "runtime", runtime_and_revoke)
    response = x.client.post(operation, json=body)
    assert setups
    assert response.status_code == 403, response.text
    assert "graph" not in response.json() and "review" not in response.json()
    assert dispatches == []
    assert _snapshot(x.lane.repo) == before


def test_owner_change_after_dispatch_hides_committed_result_and_denies_retry(
    hosted, monkeypatch
):
    x = hosted
    body = _prepare(x)
    original = explorer_service.transport.runtime
    dispatched = []

    def runtime_revoking_after_commit(*args, **kwargs):
        runtime = original(*args, **kwargs)

        def dispatch(*dispatch_args, **dispatch_kwargs):
            result = runtime.commit_prepared_change(*dispatch_args, **dispatch_kwargs)
            dispatched.append(result)
            x.records["managed"] = x.records["managed"].model_copy(
                update={"owner_subject": OTHER_OWNER}
            )
            return result

        return SimpleNamespace(commit_prepared_change=dispatch)

    monkeypatch.setattr(
        explorer_service.transport, "runtime", runtime_revoking_after_commit
    )
    response = x.client.post("confirm", json=body)
    assert response.status_code == 403, response.text
    assert len(dispatched) == 1
    assert "graph" not in response.json() and "created_node_id" not in response.json()
    # The documented race permits a publication dispatched while still owned to
    # finish. It does not permit its data to be returned after owner revocation.
    assert (
        x.lane.repo.get_head(x.lane.bound["native_world_id"]).head_revision_id
        == dispatched[0].child_revision_id
    )
    after = _snapshot(x.lane.repo)
    for operation in ("confirm", "operations/read"):
        denied = x.client.post(operation, json=body)
        assert denied.status_code == 403, denied.text
    assert len(dispatched) == 1
    assert _snapshot(x.lane.repo) == after


@pytest.mark.parametrize("collection", [False, True])
def test_successful_hosted_graph_and_selector_responses_are_not_cacheable(
    hosted, collection
):
    response = (
        hosted.client.request("GET", COLLECTION)
        if collection
        else hosted.client.post("graph", json=_payload(hosted, "graph"))
    )
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize(
    "change",
    [
        {"status": "inactive"},
        {"native_world_id": "native-foreign"},
        {"binding_version": 4},
    ],
)
@pytest.mark.parametrize("hook", ["native_read", "journal_read"])
def test_prepared_status_is_withheld_when_binding_changes_during_request(
    hosted, monkeypatch, change, hook
):
    x = hosted
    body = _prepare(x)
    before, journal = _snapshot(x.lane.repo), copy.deepcopy(InMemoryExplorerStore.rows)
    record = x.records["managed"]

    def change_binding():
        x.records["managed"] = record.model_copy(
            update={
                "native_graph_binding": record.native_graph_binding.model_copy(
                    update=change
                ),
            }
        )

    if hook == "native_read":

        def read_repository():
            change_binding()
            return x.lane.repo

        monkeypatch.setattr(explorer_service.native, "read_repository", read_repository)
    else:
        original = InMemoryExplorerStore.get_operation

        def get_operation(store, operation_id):
            result = original(store, operation_id)
            change_binding()
            return result

        monkeypatch.setattr(InMemoryExplorerStore, "get_operation", get_operation)

    response = x.client.post("operations/read", json=body)
    assert response.status_code == 409, response.text
    assert "review" not in response.json() and "graph" not in response.json()
    _assert_unchanged(x, before, journal)


@pytest.mark.parametrize("state", ["not_found", "rejected"])
def test_early_operation_status_rechecks_binding_before_disclosure(
    hosted, monkeypatch, state
):
    x = hosted
    if state == "not_found":
        body = _payload(x, "operations/read")
    else:
        body = _prepare(x)
        InMemoryExplorerStore(HOSTED_OWNER, "managed").mark_rejected(
            body["operation_id"],
            code="synthetic_rejection",
            error="Private rejection explanation",
            updated_at="2026-11-10T00:00:00Z",
        )
    before, journal = _snapshot(x.lane.repo), copy.deepcopy(InMemoryExplorerStore.rows)
    original = InMemoryExplorerStore.get_operation
    record = x.records["managed"]

    def get_operation_and_rebind(store, operation_id):
        result = original(store, operation_id)
        x.records["managed"] = record.model_copy(
            update={
                "native_graph_binding": record.native_graph_binding.model_copy(
                    update={"native_world_id": "native-foreign", "binding_version": 4}
                ),
            }
        )
        return result

    monkeypatch.setattr(
        InMemoryExplorerStore, "get_operation", get_operation_and_rebind
    )
    response = x.client.post("operations/read", json=body)
    assert response.status_code == 409, response.text
    assert "status" not in response.json() and "Private rejection" not in response.text
    _assert_unchanged(x, before, journal)


def test_allowlisted_world_without_app_catalog_record_is_not_authorized(
    hosted, monkeypatch
):
    x = hosted
    monkeypatch.setenv(HOSTED_WORLD_ACCESS_ENV, json.dumps({"missing-world": [OWNER]}))
    response = x.client.post("graph", json={"managed_world_id": "missing-world"})
    assert response.status_code == 403, response.text
    assert x.catalog_reads == ["missing-world"]
    assert InMemoryExplorerStore.rows == {}


def test_catalog_identity_must_match_the_exact_requested_world(hosted, monkeypatch):
    x = hosted
    original = catalog.get_world

    def confused_catalog(world_id):
        stored = original(world_id)
        if stored is not None:
            return StoredWorld(
                stored.record.model_copy(update={"world_id": "foreign"}),
                stored.revision,
            )
        return None

    monkeypatch.setattr(catalog, "get_world", confused_catalog)
    response = x.client.post("graph", json=_payload(x, "graph"))
    assert response.status_code == 403, response.text
    assert InMemoryExplorerStore.rows == {}


def _inspection_payload(x, entity_id="ent:guessed"):
    return {
        "scope": {
            "managed_world_id": "managed",
            "native_world_id": x.lane.bound["native_world_id"],
            "binding_version": 3,
            "revision_id": x.lane.repo.get_head(
                x.lane.bound["native_world_id"]
            ).head_revision_id,
            "scope_mode": "world",
            "campaign_id": None,
        },
        "selection": {"kind": "entity", "entity_id": entity_id},
    }


def _inspection_entity(request, **fields):
    pin = request["scope"]
    entity_id = request["selection"]["entity_id"]
    return SimpleNamespace(
        identity=SimpleNamespace(space_id=pin["native_world_id"], revision_id=pin["revision_id"], entity_id=entity_id),
        entity=SimpleNamespace(entity_id=entity_id),
        found=True,
        completeness=SimpleNamespace(status="complete"),
        assertions=[{"metadata": {}}],
        **fields,
    )


def _create_entity(x):
    response = x.client.post("confirm", json=_prepare(x))
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "committed"
    return response.json()["created_node_id"]


def test_current_document_link_reads_one_entity_without_listing_the_world(hosted, monkeypatch):
    entity_id = _create_entity(hosted)
    pinned = _inspection_payload(hosted, entity_id)
    expected = hosted.client.request("POST", INSPECTION, json=pinned)
    assert expected.status_code == 200
    def reject_listing(*_):
        pytest.fail("Current links must not enumerate the World")

    monkeypatch.setattr(inspection_service.EntityReadService, "list_entity_rows", reject_listing)
    monkeypatch.setattr(inspection_service.EntityReadService, "list_entities_with_assertions", reject_listing)
    scope = {"managed_world_id": "managed", "scope_mode": "world", "campaign_id": None}
    body = {"scope": scope, "resolve": "current", "selection": pinned["selection"]}
    response = hosted.client.request("POST", INSPECTION, json=body)
    assert response.status_code == 200, response.text
    assert response.json() == expected.json()
    assert response.headers["cache-control"] == "no-store"
    assert hosted.client.request("POST", INSPECTION, session="other-session", json=body).status_code == 403
    missing = {**body, "selection": {"kind": "entity", "entity_id": "ent:missing"}}
    assert hosted.client.request("POST", INSPECTION, json=missing).status_code == 409
    for invalid in (
        {"scope": scope, "selection": pinned["selection"]},
        {**body, "scope": pinned["scope"]},
        {**body, "scope": {**scope, "scope_mode": "campaign", "campaign_id": "other"}},
        {**body, "selection": {"kind": "source", "assertion_id": "a", "evidence_ref_id": "e"}},
        {**body, "selection": {**body["selection"], "include_depictions": True}},
    ):
        assert hosted.client.request("POST", INSPECTION, json=invalid).status_code == 403


def test_current_record_link_refuses_legacy_storage_without_fallback(hosted, monkeypatch):
    def reject_full_read(*args, **kwargs):
        pytest.fail("The record-only request must not expand into a full Graph")

    monkeypatch.setattr(explorer_service.native, "read_context", reject_full_read)
    body = {
        "resolve": "current_record",
        "scope": {"managed_world_id": "managed"},
        "selection": {"kind": "entity", "entity_id": "ent:linked"},
    }
    response = hosted.client.request("POST", INSPECTION, json=body)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "native_inspection_record_unavailable"
    assert hosted.client.request("POST", INSPECTION, session="other-session", json=body).status_code == 403


def test_owner_inspects_actual_loaded_entity_without_source_body_prefetch(
    hosted, monkeypatch
):
    x = hosted
    entity_id = _create_entity(x)
    body = _inspection_payload(x, entity_id)
    before, journal = _snapshot(x.lane.repo), copy.deepcopy(InMemoryExplorerStore.rows)

    def forbidden_source_open(*_, **__):
        pytest.fail("Entity inspection must not prefetch source body")

    monkeypatch.setattr(
        inspection_service, "open_admitted_native_text", forbidden_source_open
    )
    response = x.client.request("POST", INSPECTION, json=body)
    assert response.status_code == 200, response.text
    assert response.json()["schema"] == "dmb_native_graph_entity_v1"
    assert response.json()["scope"] == body["scope"]
    assert entity_id in response.text and "Synthetic hosted person" in response.text
    assert "source" not in response.json()
    assert response.headers["cache-control"] == "no-store"
    _assert_unchanged(x, before, journal)


@pytest.mark.parametrize(("session", "status"), [("owner-session", 200), ("other-session", 403)])
@pytest.mark.parametrize(("view", "schema"), [
    ("objects", "dmb_native_graph_objects_v1"),
    ("named-classes", "dmb_native_named_classes_v1"),
])
def test_object_index_requires_owner_and_world_scope(hosted, session, status, view, schema):
    body = {"managed_world_id": "managed", "view": view}
    response = hosted.client.request("POST", CATALOG, session=session, json=body)
    assert response.status_code == status, response.text
    if status == 200:
        assert response.json()["schema"] == schema
        assert response.headers["cache-control"] == "no-store"
    campaign = {**body, "scope_mode": "campaign", "campaign_id": "other"}
    assert hosted.client.request("POST", CATALOG, session=session, json=campaign).status_code == 403


@pytest.mark.parametrize(
    "session",
    ["other-session", "outsider-session", "all-session"]
    + [f"{p}-session" for p in WorldPermission],
)
def test_entity_inspection_requires_owner_not_nonowner_action_grants(hosted, session):
    x = hosted
    before = _snapshot(x.lane.repo)
    response = x.client.request(
        "POST", INSPECTION, session=session, json=_inspection_payload(x)
    )
    assert response.status_code == 403, response.text
    _assert_unchanged(x, before, {})


@pytest.mark.parametrize("field", ["native_world_id", "binding_version", "revision_id"])
def test_entity_inspection_requires_exact_native_binding_and_revision_pin(
    hosted, field
):
    x = hosted
    entity_id = _create_entity(x)
    body = _inspection_payload(x, entity_id)
    body["scope"][field] = 4 if field == "binding_version" else "foreign:identity"
    before, journal = _snapshot(x.lane.repo), copy.deepcopy(InMemoryExplorerStore.rows)
    response = x.client.request("POST", INSPECTION, json=body)
    assert response.status_code == 409, response.text
    assert "entity" not in response.json()
    _assert_unchanged(x, before, journal)


def test_foreign_or_missing_entity_cannot_be_opened_from_owned_world_pin(hosted):
    x = hosted
    body = _inspection_payload(x, "ent:foreign-owner-entity")
    before = _snapshot(x.lane.repo)
    response = x.client.request("POST", INSPECTION, json=body)
    assert response.status_code == 409, response.text
    assert "entity" not in response.json()
    _assert_unchanged(x, before, {})


def test_hosted_entity_read_returns_pdf_reference_without_rendering(hosted, monkeypatch):
    from types import SimpleNamespace

    entity_id = "ent:pdf-backed"
    evidence_id = "pdf-region:fixture"
    request = _inspection_payload(hosted, entity_id)

    from apps.live_control_server.services import native_graph_record_assertion as record_reader

    class FixtureEntityReader:
        def get_complete_entity(self, read, selected_id):
            assert selected_id == entity_id
            return _inspection_entity(
                request,
                evidence=[{"evidence_ref_id": evidence_id, "evidence_role": "support"}],
            )

    def forbidden_render(*args, **kwargs):
        pytest.fail("Hosted entity inspection must not render PDF evidence")

    monkeypatch.setattr(record_reader, "EntityReadService", FixtureEntityReader)
    monkeypatch.setattr(inspection_service, "render_admitted_pdf_evidence", forbidden_render)

    response = hosted.client.request("POST", INSPECTION, json=request)
    assert response.status_code == 200, response.text
    assert response.json()["entity"]["evidence"][0]["evidence_ref_id"] == evidence_id



@pytest.mark.parametrize(("session", "status"), [("owner-session", 200), ("other-session", 403)])
def test_hosted_chronology_requires_world_owner(hosted, session, status):
    body = _inspection_payload(hosted)
    body["selection"] = {"kind": "chronology"}
    response = hosted.client.request("POST", INSPECTION, session=session, json=body)
    assert response.status_code == status, response.text
    if status == 200:
        packet = response.json()
        assert packet["scope"] == body["scope"]
        assert packet["schema"] == "dmb_native_graph_chronology_v1"
        assert packet["assertions"] == []


def test_hosted_owner_opens_exact_admitted_source_span(hosted):
    from datetime import UTC, datetime
    from worldkeeper.application import contracts as wk
    from graph_memory.vnext.domain_runtime import CAMPAIGN_SCOPE_AXIS

    lane = hosted.lane
    evidence_id = lane.support_ids["first"]
    meta = wk.AssertionMetadata(
        scope=(wk.ScopeBinding(CAMPAIGN_SCOPE_AXIS, lane.run.campaign_id),),
        visibility=wk.Visibility("labels_any", ("dungeonbuddy.visibility:gm",)),
        epistemic_basis="speculative",
        claim_mode="dungeonbuddy.claim:belief",
        standing="provisional",
        temporal_scope=wk.TemporalScope(kind="unknown"),
        evidence_ref_ids=(evidence_id,),
    )
    runtime = explorer_service.transport.runtime(
        lane.repo, lane.domain, lane.profile,
        now=datetime.now(UTC), operation_id="hosted-chronology-evidence",
    )
    intent = wk.WorldChangeIntent(
        lane.bound["native_world_id"], "fixture", (
            wk.CreateObject("fixture", (
                wk.CreateFact("name", "dnd5e:name", wk.LiteralFactValue("Fixture"), meta),
                wk.CreateFact("classification", "dnd5e:classification", wk.TermRefFactValue("dungeonbuddy:event"), meta),
            )),
        ),
    )
    result = runtime.commit_prepared_change(runtime.prepare_change(intent), confirmed_by="local_operator")
    body = _inspection_payload(hosted)
    chronology = hosted.client.request(
        "POST", INSPECTION, json={**body, "selection": {"kind": "chronology"}},
    )
    assert chronology.status_code == 200, chronology.text
    assert any(row["predicate"] == "dnd5e:name" for row in chronology.json()["assertions"])
    body["selection"] = {
        "kind": "source", "assertion_id": next(row.durable_assertion_id for row in result.assertion_results if row.client_op_id == "name"),
        "evidence_ref_id": evidence_id,
    }
    response = hosted.client.request("POST", INSPECTION, json=body)
    assert response.status_code == 200, response.text
    packet = response.json()
    assert packet["scope"] == body["scope"]
    assert packet["source"]["text"] == lane.text.splitlines(keepends=True)[0]
    assert "body_text" not in packet["source"]
    denied = hosted.client.request("POST", INSPECTION, session="other-session", json=body)
    assert denied.status_code == 403, denied.text


def test_guessed_source_selection_cannot_open_source(
    hosted, monkeypatch
):
    x = hosted
    body = _inspection_payload(x)
    body["selection"] = {
        "kind": "source",
        "assertion_id": "assertion:guessed",
        "evidence_ref_id": "evidence:guessed",
    }

    def forbidden_source_open(*_, **__):
        pytest.fail("Guessed evidence must not reach the source reader")

    monkeypatch.setattr(
        inspection_service, "open_admitted_native_text", forbidden_source_open
    )
    response = x.client.request("POST", INSPECTION, json=body)
    assert response.status_code == 409, response.text
    assert set(x.catalog_reads) == {"managed"}
    assert "source" not in response.json()


@pytest.mark.parametrize("mutation", ["campaign", "extra_authority", "query"])
def test_inspection_scope_is_closed_world_entity_only(hosted, mutation):
    x = hosted
    body = _inspection_payload(x)
    path = INSPECTION
    if mutation == "campaign":
        body["scope"].update(scope_mode="campaign", campaign_id="campaign:synthetic")
    elif mutation == "extra_authority":
        body["selection"]["owner_subject"] = OWNER
    else:
        path += "?managed_world_id=managed&managed_world_id=managed"
    response = x.client.request("POST", path, json=body)
    assert response.status_code == 403, response.text
    assert x.catalog_reads == []


@pytest.mark.parametrize(
    ("session", "origin", "status"),
    [
        (None, FRONTEND_ORIGIN, 401),
        ("expired-session", FRONTEND_ORIGIN, 401),
        ("unavailable-session", FRONTEND_ORIGIN, 503),
        ("owner-session", None, 403),
        ("owner-session", "https://foreign.test", 403),
    ],
)
def test_inspection_preserves_dms_and_origin_boundary(hosted, session, origin, status):
    x = hosted
    response = x.client.request(
        "POST", INSPECTION, session=session, origin=origin, json=_inspection_payload(x)
    )
    assert response.status_code == status, response.text
    assert x.catalog_reads == []


@pytest.mark.parametrize("revoke", ["owner", "binding"])
def test_entity_inspection_result_is_withheld_after_midread_revocation(
    hosted, monkeypatch, revoke
):
    x = hosted
    body = _inspection_payload(x, _create_entity(x))
    before, journal = _snapshot(x.lane.repo), copy.deepcopy(InMemoryExplorerStore.rows)
    record = x.records["managed"]

    def read_repository_and_revoke(*, verification_cache):
        assert verification_cache is not None
        update = (
            {"owner_subject": OTHER_OWNER}
            if revoke == "owner"
            else {
                "native_graph_binding": record.native_graph_binding.model_copy(
                    update={"binding_version": 4}
                )
            }
        )
        x.records["managed"] = record.model_copy(update=update)
        return x.lane.repo

    monkeypatch.setattr(
        explorer_service.native, "read_repository", read_repository_and_revoke
    )
    response = x.client.request("POST", INSPECTION, json=body)
    assert response.status_code == (403 if revoke == "owner" else 409), response.text
    assert "entity" not in response.json()
    _assert_unchanged(x, before, journal)


def test_exact_world_lookup_reads_full_metadata_only_for_response(hosted, monkeypatch):
    from apps.live_control_server.services import plan_source_turn

    reads = []
    prepared = []
    original = catalog.get_world

    def full_record(world_id, *, required_owner_subject):
        reads.append((world_id, required_owner_subject))
        return original(world_id, required_owner_subject=required_owner_subject)

    def prepare(world_id, principal):
        prepared.append(world_id)
        return None, None

    monkeypatch.setattr(catalog, "get_world", full_record)
    monkeypatch.setattr(plan_source_turn, "prepare", prepare)
    response = hosted.client.request("GET", f"{COLLECTION}/lookup?managed_world_id=managed")
    assert response.status_code == 200
    assert reads == [("managed", OWNER)]
    assert prepared == []
    assert hosted.catalog_reads == ["managed"]


def test_exact_world_lookup_returns_the_same_public_record(hosted):
    response = hosted.client.request("GET", f"{COLLECTION}/lookup?managed_world_id=managed")
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == hosted.client.request("GET", COLLECTION).json()["records"][0]


def test_world_entry_reuses_one_session_and_returns_the_owner_filtered_record(hosted):
    path = f"{COLLECTION}/lookup?managed_world_id=managed"
    response = hosted.client.request("GET", path, headers={"X-Buddy-World-Entry": "1"})
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    assert len(hosted.client.dms_requests) == 1
    assert hosted.catalog_reads == ["managed"]
    ordinary = hosted.client.request("GET", path)
    assert response.json() == {
        "schema_version": "dmb_hosted_world_entry_v1",
        "status": "authenticated",
        "subject": OWNER,
        "display_name": None,
        "world": ordinary.json(),
    }


@pytest.mark.parametrize(("session", "selector", "status"), [
    (None, "managed_world_id=managed", 401),
    ("unavailable-session", "managed_world_id=managed", 503),
    ("other-session", "managed_world_id=managed", 403),
    ("owner-session", "managed_world_id=unowned", 403),
    ("owner-session", "managed_world_id=managed&managed_world_id=foreign", 403),
])
def test_world_entry_preserves_authentication_and_exact_owner_scope(hosted, session, selector, status):
    response = hosted.client.request(
        "GET", f"{COLLECTION}/lookup?{selector}", session=session, headers={"X-Buddy-World-Entry": "1"}
    )
    assert response.status_code == status, response.text
    assert "subject" not in response.json()
    assert "world" not in response.json()


@pytest.mark.parametrize("query", [
    "managed_world_id=unowned",
    "managed_world_id=managed&managed_world_id=managed",
    "managed_world_id=managed&extra=1",
])
def test_exact_world_lookup_rejects_unowned_or_ambiguous_selection(hosted, query):
    response = hosted.client.request("GET", f"{COLLECTION}/lookup?{query}")
    assert response.status_code == 403, response.text


def test_exact_world_lookup_denies_invalid_allowlisted_id_without_catalog_read(hosted, monkeypatch):
    monkeypatch.setenv(HOSTED_WORLD_ACCESS_ENV, json.dumps({"Invalid.World": [OWNER]}))
    response = hosted.client.request("GET", f"{COLLECTION}/lookup?managed_world_id=Invalid.World")
    assert response.status_code == 403, response.text
    assert hosted.catalog_reads == []


@pytest.mark.parametrize("entry", [False, True])
def test_exact_world_lookup_denies_ownership_transfer_after_admission(hosted, monkeypatch, entry):
    original = access.hosted_auth._resolve_authoritative_world_id

    async def transfer_after_admission(request, resolver):
        world_id = await original(request, resolver)
        assert resolver is access.resolve_hosted_world_lookup
        hosted.records[world_id] = hosted.records[world_id].model_copy(update={"owner_subject": OTHER_OWNER})
        return world_id

    monkeypatch.setattr(access.hosted_auth, "_resolve_authoritative_world_id", transfer_after_admission)
    response = hosted.client.request(
        "GET", f"{COLLECTION}/lookup?managed_world_id=managed",
        headers={"X-Buddy-World-Entry": "1"} if entry else None,
    )
    assert response.status_code == 403, response.text
    assert "world" not in response.json() and "subject" not in response.json()
    assert hosted.catalog_reads == ["managed"]


@pytest.mark.parametrize("session, suffix, expected", [
    ("owner-session", "", 200),
    ("other-session", "", 403),
    ("owner-session", "?world_id=foreign", 403),
    ("owner-session", "/statblock-reviews", 403),
])
def test_hosted_pdf_read_is_exact_and_owner_scoped(hosted, monkeypatch, session, suffix, expected):
    from apps.live_control_server.routes import agent
    from apps.live_control_server.integrations.dungeonmind import native_world_source_admission as sources

    monkeypatch.setattr(agent, "_verified_world_id", lambda world: world)
    monkeypatch.setattr(sources, "_source_world_binding", lambda *_: SimpleNamespace(native_world_id="managed-native"))
    monkeypatch.setattr(sources, "_repository", lambda: SimpleNamespace(
        list_public_native_pdf_revisions=lambda *_a, **_kw: [],
    ))
    path = access.BUILD_PDF_SOURCES_PATH.format(world_id="managed") + suffix
    response = hosted.client.request("GET", path, session=session)
    assert response.status_code == expected, response.text
    if expected == 200:
        assert response.json() == {"documents": [], "next": None}


@pytest.mark.parametrize("query, session, expected", [
    ("world_id=managed", "owner-session", 200),
    ("world_id=managed", "other-session", 403),
    ("world_id=foreign", "owner-session", 403),
    ("world_id=managed&world_id=foreign", "owner-session", 403),
    ("", "owner-session", 403),
])
def test_build_page_inventory_is_scoped_to_owned_world(hosted, monkeypatch, query, session, expected):
    calls = []

    def list_pages(_root, *, world_id, **_filters):
        calls.append(world_id)
        return []

    monkeypatch.setattr(workspace_documents, "list_workspace_documents", list_pages)
    response = hosted.client.request("GET", f"{access.BUILD_PAGE_INVENTORY_PATH}?{query}", session=session)
    assert response.status_code == expected, response.text
    assert calls == (["managed"] if expected == 200 else [])
    if expected == 200:
        assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("overflow", [False, True])
def test_hosted_build_inventory_denies_ownership_transfer_during_read(hosted, monkeypatch, overflow):
    def transfer():
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )

    def list_pages(*_, **__):
        if not overflow:
            transfer()
        return [SimpleNamespace(campaign_id="private-tag")] * (2 if overflow else 1)

    def tags(**_):
        assert overflow
        transfer()
        return ["private-tag"]

    monkeypatch.setattr(workspace_documents, "list_workspace_documents", list_pages)
    monkeypatch.setattr(workspace_documents, "list_workspace_page_campaign_tags", tags)
    response = hosted.client.request("GET", f"{access.BUILD_PAGE_INVENTORY_PATH}?world_id=managed&limit=1")
    assert response.status_code == 403, response.text
    assert "private-tag" not in response.text

@pytest.mark.parametrize("during_recheck", [False, True])
def test_hosted_pdf_document_open_rechecks_owner_before_returning_bytes(hosted, monkeypatch, during_recheck):
    from apps.live_control_server.routes import agent
    from apps.live_control_server.integrations.dungeonmind import native_world_source_admission as sources

    calls = []
    binding = SimpleNamespace(native_world_id="managed-native")

    def resolve(_, world_id):
        if during_recheck and calls:
            hosted.records[world_id] = hosted.records[world_id].model_copy(update={"owner_subject": OTHER_OWNER})
        return binding

    def read(world_id, body, request, *, hosted_read, allow_document):
        assert hosted_read and allow_document
        original = resolve(None, world_id)
        calls.append(world_id)
        if not during_recheck:
            hosted.records[world_id] = hosted.records[world_id].model_copy(update={"owner_subject": OTHER_OWNER})
        return b"private", None, None, original

    monkeypatch.setattr(sources, "_source_world_binding", resolve)
    monkeypatch.setattr(agent, "_read_build_pdf", read)
    path = access.BUILD_PDF_SOURCES_PATH.format(world_id="managed") + "/open"
    body = {"document_revision_id": "srev:test"}
    assert hosted.client.request("POST", path, json=body, session="other-session").status_code == 403
    assert hosted.client.request("POST", path, json=body, origin=None).status_code == 403
    assert not calls
    response = hosted.client.request("POST", path, json=body)
    assert calls == ["managed"]
    assert response.status_code == 403 and b"private" not in response.content


@pytest.mark.parametrize("during_recheck", [False, True])
def test_hosted_pdf_list_denies_ownership_transfer_during_read(hosted, monkeypatch, during_recheck):
    from apps.live_control_server.integrations.dungeonmind import native_world_source_admission as sources

    listed = False

    def transfer():
        hosted.records["managed"] = hosted.records["managed"].model_copy(update={"owner_subject": OTHER_OWNER})

    def list_revisions(*_args, **_kwargs):
        nonlocal listed
        listed = True
        if not during_recheck:
            transfer()
        return []

    def resolve(*_):
        if listed and during_recheck:
            transfer()
        return SimpleNamespace(native_world_id="managed-native")

    monkeypatch.setattr(sources, "_source_world_binding", resolve)
    monkeypatch.setattr(sources, "_repository", lambda: SimpleNamespace(list_public_native_pdf_revisions=list_revisions))
    path = access.BUILD_PDF_SOURCES_PATH.format(world_id="managed")
    response = hosted.client.request("GET", path)
    assert response.status_code == 403, response.text
    assert "documents" not in response.json()


@pytest.mark.parametrize("session, origin, suffix, expected, transfer", [
    ("owner-session", FRONTEND_ORIGIN, "", 200, False),
    ("owner-session", FRONTEND_ORIGIN, "", 403, True),
    ("other-session", FRONTEND_ORIGIN, "", 403, False),
    ("owner-session", "https://outside.example", "", 403, False),
    ("owner-session", FRONTEND_ORIGIN, "?world_id=foreign", 403, False),
    ("owner-session", FRONTEND_ORIGIN, "/open", 403, False),
])
def test_binary_pdf_body_only_reaches_authorized_upload(hosted, monkeypatch, session, origin, suffix, expected, transfer, application_state_dsn):
    from hashlib import sha256
    from apps.live_control_server.routes import agent
    from apps.live_control_server.integrations.dungeonmind import native_world_source_admission as sources

    calls = []

    owner = catalog.get_world_owner
    checks = []

    def assert_worker():
        with pytest.raises(RuntimeError, match="no running event loop"):
            asyncio.get_running_loop()

    def checked_owner(world_id):
        assert_worker()
        checks.append(world_id)
        return owner(world_id)

    def verified(world_id):
        assert_worker()
        return world_id

    def binding(_, world_id):
        assert_worker()
        if transfer:
            hosted.records[world_id] = hosted.records[world_id].model_copy(update={"owner_subject": OTHER_OWNER})
        return SimpleNamespace(native_world_id="managed-native")

    def retain(command, raw):
        calls.append(raw)
        return SimpleNamespace(source_revision_id="retained", content_sha256=sha256(raw).hexdigest())

    monkeypatch.setattr(catalog, "get_world_owner", checked_owner)
    monkeypatch.setattr(agent, "_verified_world_id", verified)
    monkeypatch.setattr(sources, "_source_world_binding", binding)
    monkeypatch.setattr(sources, "_repository", lambda: SimpleNamespace(get_head=lambda _: object(), retain_native_pdf_source=retain))
    path = access.BUILD_PDF_SOURCES_PATH.format(world_id="managed") + suffix
    path += ("&" if "?" in path else "?") + f"admission_id={uuid4()}"
    pdf = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=300)
    writer.write(pdf)
    payload = pdf.getvalue()
    response = hosted.client.request(
        "POST", path, session=session, origin=origin,
        headers={"Content-Type": "application/pdf", "X-Pdf-Created-At": "2026-11-15T00:00:00Z"}, content=payload,
    )
    assert response.status_code == expected, response.text
    assert calls == ([payload] if expected == 200 else [])
    if expected == 200:
        assert response.json()["source_revision_id"] == "retained"
        assert checks == ["managed"] * 3


@pytest.mark.parametrize("session, suffix, expected", [
    ("owner-session", "", 200),
    ("other-session", "", 403),
    ("owner-session", "/unregistered", 403),
])
def test_hosted_pdf_review_checks_owner_before_read(hosted, monkeypatch, session, suffix, expected):
    review_id = uuid4()
    reads = []

    def read_review(*, world_id, review_id):
        reads.append((world_id, review_id))
        return {"regions": [], "revision": 1}

    monkeypatch.setattr(pdf_statblock_review, "read_review", read_review)
    monkeypatch.setattr("apps.live_control_server.routes.agent._verified_world_id", lambda world: world)
    response = hosted.client.request(
        "GET", PDF_REVIEW.format(world_id="managed", review_id=review_id) + suffix, session=session,
    )
    assert response.status_code == expected, response.text
    assert reads == ([("managed", review_id)] if expected == 200 else [])
    if expected == 200:
        assert response.headers["cache-control"] == "no-store"


def test_hosted_pdf_extraction_checks_world_before_processing(hosted):
    path = PDF_REVIEW.format(world_id="managed", review_id=uuid4()) + "/from-regions"
    assert hosted.client.request("POST", path, json={}, session="other-session").status_code == 403
    assert hosted.client.request("POST", path, json={}, origin=None).status_code == 403
    response = hosted.client.request("POST", path, json={})
    assert response.status_code == 422, response.text
    assert response.json()["detail"]["code"] == "invalid_pdf_statblock_extraction_request"


def test_hosted_pdf_review_save_checks_owner_and_expected_revision(hosted, monkeypatch):
    from application_state.errors import ApplicationStateConflictError
    from apps.live_control_server.routes import agent

    review_id = uuid4()
    path = PDF_REVIEW.format(world_id="managed", review_id=review_id)
    body = {"definition": {}, "regions": [], "expected_revision": 1}
    writes = []

    def save_review(**fields):
        writes.append(fields)
        if fields["expected_revision"] != 1:
            raise ApplicationStateConflictError("stale review")
        return {"revision": 2}

    monkeypatch.setattr(agent, "_verified_world_id", lambda world: world)
    monkeypatch.setattr(agent, "_authorized_pdf_statblock", lambda *args, **kwargs: (
        SimpleNamespace(model_dump=lambda **kwargs: {}), [],
    ))
    monkeypatch.setattr(pdf_statblock_review, "save_review", save_review)
    assert hosted.client.request("PUT", path, json=body, session="other-session").status_code == 403
    assert hosted.client.request("PUT", path, json=body, origin=None).status_code == 403
    assert writes == []
    response = hosted.client.request("PUT", path, json=body)
    assert response.status_code == 200, response.text
    assert response.json() == {"revision": 2}
    assert writes == [{
        "world_id": "managed", "review_id": review_id, "expected_revision": 1,
        "definition": {}, "regions": [],
    }]
    response = hosted.client.request("PUT", path, json={**body, "expected_revision": 0})
    assert response.status_code == 409, response.text


def test_hosted_pdf_review_denies_ownership_transfer_during_read(hosted, monkeypatch):
    def read_review(**_scope):
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        return {"regions": [], "revision": 1, "definition": {"secret": "private-draft"}}

    monkeypatch.setattr(pdf_statblock_review, "read_review", read_review)
    monkeypatch.setattr("apps.live_control_server.routes.agent._verified_world_id", lambda world: world)
    path = PDF_REVIEW.format(world_id="managed", review_id=uuid4())
    response = hosted.client.request("GET", path)
    assert response.status_code == 403, response.text
    assert "private-draft" not in response.text


@pytest.mark.parametrize("session, expected_revision, expected", [
    ("owner-session", 1, 200),
    ("owner-session", 2, 409),
    ("other-session", 1, 403),
])
def test_hosted_pdf_prepares_only_its_canonical_draft(hosted, monkeypatch, session, expected_revision, expected):
    from apps.live_control_server.routes import agent, statblock_storage
    from apps.live_control_server.services import threat_draft_store

    review_id = uuid4()
    draft_id = _pdf_review_creature_draft_id("managed", review_id)
    calls = []
    monkeypatch.setattr(agent, "_verified_world_id", lambda world: world)
    monkeypatch.setattr(statblock_storage, "statblock_data_root", lambda _: None)
    monkeypatch.setattr(pdf_statblock_review, "read_review", lambda **_: {
        "revision": 1, "regions": [],
        "definition": {"identity": {"name": "Synthetic creature"}, "ruleset": {"system": "dnd5e", "edition": "2024"}},
    })

    def create(_root, body, *, stable_id):
        calls.append((body.world_id, stable_id))
        return SimpleNamespace(draft_id=stable_id, version=1)

    monkeypatch.setattr(threat_draft_store, "create_threat_draft", create)
    path = PDF_REVIEW.format(world_id="managed", review_id=review_id)
    response = hosted.client.request(
        "POST", f"{path}/creature-draft?expected_revision={expected_revision}", session=session,
    )
    assert response.status_code == expected, response.text
    assert calls == ([("managed", draft_id)] if expected == 200 else [])

@pytest.mark.parametrize("session, expected", [("owner-session", 404), ("other-session", 403)])
def test_hosted_pdf_accept_refuses_unrelated_draft_before_storage(hosted, monkeypatch, session, expected):
    from apps.live_control_server.routes import agent, statblock_storage

    monkeypatch.setattr(agent, "_verified_world_id", lambda world: world)
    monkeypatch.setattr(statblock_storage, "statblock_data_root", lambda _: pytest.fail("unexpected draft access"))
    validation = json.loads((Path(__file__).parent / "fixtures/statblocks/v1/validate-response.json").read_text())
    path = PDF_REVIEW.format(world_id="managed", review_id=uuid4())
    response = hosted.client.request("POST", f"{path}/accept/{uuid4()}", session=session, json={
        "operation_id": str(uuid4()),
        "expected_draft_version": 1,
        "expected_revision": 1,
        "validation_receipt": validation["validation_receipt"],
        "validation_definition_digest": validation["definition_digest"],
    })
    assert response.status_code == expected, response.text


@pytest.mark.parametrize(
    "session, origin, expected",
    [("owner-session", FRONTEND_ORIGIN, 200), ("other-session", FRONTEND_ORIGIN, 403),
     ("owner-session", None, 403)],
)
def test_hosted_pdf_append_requires_world_owner_and_origin(hosted, monkeypatch, session, origin, expected):
    from apps.live_control_server.routes import agent, statblock_candidates
    from apps.live_control_server.services.statblock_saved_revision import append_pdf_review

    monkeypatch.setattr(agent, "_verified_world_id", lambda world: world)
    review_id, draft_id = uuid4(), uuid4()
    calls = []

    def append(callback, **kwargs):
        assert callback is append_pdf_review
        calls.append((kwargs["world_id"], kwargs["review_id"], kwargs["draft_id"]))
        return {"state": "committed"}

    monkeypatch.setattr(statblock_candidates, "_revision_call", append)
    path = PDF_REVIEW.format(world_id="managed", review_id=review_id)
    response = hosted.client.request("POST", f"{path}/append/{draft_id}", session=session, origin=origin, json={
        "operation_id": str(uuid4()), "expected_revision": 1,
        "base": {"provider": "dungeonmind", "statblock_id": "sb_saved", "revision_id": "rev_published",
                 "contract": "dungeonmind.dungeonbuddy-statblocks", "contract_version": "1.0.0",
                 "definition_digest": "sha256:" + "a" * 64},
    })
    assert response.status_code == expected, response.text
    assert calls == ([("managed", review_id, str(draft_id))] if expected == 200 else [])


@pytest.mark.parametrize("session, expected", [("owner-session", 200), ("other-session", 403)])
def test_hosted_publication_status_only_reads_the_owners_review(hosted, monkeypatch, session, expected):
    from apps.live_control_server.routes import agent
    from apps.live_control_server.services import native_threat_creation as creature

    review_id = uuid4()
    reads = []

    def read_review(*, world_id, review_id):
        reads.append((world_id, review_id))
        return {"regions": [], "revision": 1}

    monkeypatch.setattr(agent, "_verified_world_id", lambda world: world)
    monkeypatch.setattr(pdf_statblock_review, "read_review", read_review)
    monkeypatch.setattr(creature.native, "binding", lambda world: world)
    monkeypatch.setattr(creature.native, "read_repository", lambda: None)
    monkeypatch.setattr(creature, "existing", lambda *_: None)
    path = PDF_REVIEW.format(world_id="managed", review_id=review_id)
    response = hosted.client.request("GET", f"{path}/publication", session=session)
    assert response.status_code == expected, response.text
    assert reads == ([("managed", review_id)] if expected == 200 else [])

@pytest.mark.parametrize("session, exact_review, expected", [
    ("owner-session", True, 200),
    ("owner-session", True, 503),
    ("owner-session", False, 409),
    ("other-session", True, 403),
])
def test_hosted_pdf_publish_recovers_only_exact_review(hosted, monkeypatch, session, exact_review, expected):
    from application_state.mechanics_revisions.types import PDF_REVIEW_PROVENANCE
    from application_state.world_mechanics.types import MechanicsLocator
    from apps.live_control_server.models.statblock_mechanics_acceptance import MechanicsLocatorV1
    from apps.live_control_server.routes import agent, native_threat_creation, world_mechanics_associations
    from apps.live_control_server.services import native_threat_creation as creature

    review_id = uuid4()
    draft_id = _pdf_review_creature_draft_id("managed", review_id)
    provenance = {"world_id": "managed", "review_id": str(review_id), "revision": 1 if exact_review else 2, "regions": []}
    through = {PDF_REVIEW_PROVENANCE: provenance}
    source_locator = MechanicsLocatorV1(
        provider="dungeonmind", statblock_id="sb_saved", revision_id="rev_published",
        contract="dungeonmind.dungeonbuddy-statblocks", contract_version="1.0.0",
        definition_digest="sha256:" + "a" * 64,
    )
    locator = MechanicsLocator.model_validate(source_locator.model_dump())
    draft = SimpleNamespace(accepted_mechanics_ref=SimpleNamespace(to_mechanics_locator=lambda: source_locator))
    calls = []
    monkeypatch.setattr(agent, "_verified_world_id", lambda world: world)
    monkeypatch.setattr(pdf_statblock_review, "read_review", lambda **_: {"revision": 1, "regions": []})
    monkeypatch.setattr(native_threat_creation, "statblock_data_root", lambda _: None)
    monkeypatch.setattr(creature, "owned_draft", lambda *_: draft)
    def resolve_saved_source(_root, *, world_id, draft_id, locator: MechanicsLocator):
        assert locator == MechanicsLocator.model_validate(source_locator.model_dump())
        return draft, locator, "acceptance", None, SimpleNamespace(provenance={"accepted_through": through})

    monkeypatch.setattr(creature, "resolve_saved_source", resolve_saved_source)
    monkeypatch.setattr(creature, "get_acceptance_operation", lambda *_, **__: SimpleNamespace(
        request_body={"accepted_through": through},
    ))

    def status(_root, actual_draft_id, world_id, principal, *, authorize_write=None):
        if authorize_write is not None:
            authorize_write()
        calls.append((actual_draft_id, world_id, principal.subject))
        return {"state": "published", "node_id": "published-creature"}

    monkeypatch.setattr(creature, "status", status)
    monkeypatch.setattr(world_mechanics_associations, "list_associations", lambda *_: [
        SimpleNamespace(request=SimpleNamespace(
            draft_id=draft_id, target=SimpleNamespace(node_id="published-creature", campaign_scope=None),
        ), proof=SimpleNamespace(locator=locator)),
    ])
    if expected == 503:
        from apps.live_control_server.services import world_creature_selection

        monkeypatch.setattr(world_mechanics_associations, "list_associations", lambda *_: [])

        def unavailable(_world):
            raise ApplicationStateUnavailableError("Creature catalog unavailable")

        monkeypatch.setattr(world_creature_selection, "catalog", unavailable)
    path = PDF_REVIEW.format(world_id="managed", review_id=review_id)
    response = hosted.client.request("POST", f"{path}/publication?expected_revision=1", session=session)
    assert response.status_code == expected, response.text
    assert calls == ([(draft_id, "managed", HOSTED_OWNER)] if expected in {200, 503} else [])
    if expected == 200:
        assert response.json() == {"draft_id": str(draft_id), "revision_id": locator.revision_id}

@pytest.mark.parametrize("session, match, transfer, expected", [
    ("owner-session", True, False, 200),
    ("owner-session", False, False, 404),
    ("other-session", True, False, 403),
    ("owner-session", True, True, 403),
])
def test_hosted_build_reads_only_exact_published_statblock(hosted, monkeypatch, session, match, transfer, expected):
    from apps.live_control_server.routes import agent, statblock_candidates

    review_id = uuid4()
    draft_id = _pdf_review_creature_draft_id("managed", review_id)
    monkeypatch.setattr(agent, "get_pdf_statblock_publication",
                        lambda *_: {"draft_id": draft_id, "revision_id": "rev_exact"})
    reads = []

    def open_saved(draft, revision, world, request):
        reads.append((draft, revision, world))
        if transfer:
            hosted.records["managed"] = hosted.records["managed"].model_copy(
                update={"owner_subject": OTHER_OWNER},
            )
        return {"pdf_portrait": "retained-artwork"}

    monkeypatch.setattr(statblock_candidates, "open_saved_revision", open_saved)
    path = PDF_REVIEW.format(world_id="managed", review_id=review_id)
    revision = "rev_exact" if match else "rev_other"
    response = hosted.client.request(
        "GET", f"{path}/publication/statblock?draft_id={draft_id}&revision_id={revision}", session=session,
    )
    assert response.status_code == expected, response.text
    assert reads == ([(str(draft_id), revision, "managed")] if expected == 200 or transfer else [])
    if expected == 200:
        assert response.json() == {"pdf_portrait": "retained-artwork"}
    else:
        assert "retained-artwork" not in response.text


def test_hosted_first_world_prepare_uses_stored_world_and_rechecks_before_preparing(hosted, monkeypatch):
    from apps.live_control_server.services import promotable_ingest_run, native_first_world_publication

    monkeypatch.setattr(
        promotable_ingest_run, "resolve_promotable_ingest_run",
        lambda run_id, *, root: SimpleNamespace(world_id="managed" if run_id in {"owned", "changed"} else "foreign"),
    )
    prepared = []

    def prepare(payload, *, principal_subject, authorize_world):
        assert payload.schema_ == "dmb_native_first_world_prepare_request_v1"
        assert principal_subject == HOSTED_OWNER
        assert callable(authorize_world)
        authorize_world("foreign" if payload.run_id == "changed" else "managed")
        prepared.append(payload.run_id)
        raise extract_promote.ExtractPromoteError("probe reached", code="probe_reached", status_code=409)

    monkeypatch.setattr(native_first_world_publication, "prepare_native_first_world", prepare)
    payload = {"schema": "dmb_native_first_world_prepare_request_v1", "runId": "owned", "decisions": [{"assertionId": "source-assertion", "decision": "create_new"}]}
    route = access.FIRST_WORLD_PREPARE_PATH

    assert hosted.client.request("POST", route, json=payload).status_code == 409
    assert hosted.client.request("POST", route, json=payload, session="other-session").status_code == 403
    assert hosted.client.request("POST", route, json={**payload, "runId": "foreign"}).status_code == 403
    assert hosted.client.request("POST", route, json=payload, origin="https://untrusted.example").status_code == 403
    assert hosted.client.request("POST", route, json={**payload, "runId": "changed"}).status_code == 403
    assert prepared == ["owned"]


@pytest.mark.parametrize("suffix, reader", [
    ("", "get_workspace_document"),
    ("/snapshot", "get_workspace_document_snapshot"),
    ("/snapshot?view=committed", "get_committed_page_snapshot"),
    ("/snapshot?view=passage", "get_committed_page_snapshot"),
])
def test_hosted_page_read_rechecks_owner(hosted, application_state_dsn, monkeypatch, suffix, reader):
    from application_state.content import pages

    catalog.create_world(name="managed", owner_subject=OWNER)
    page = pages.create_page(world_id="managed", title="Private Page")
    document = str(page.page.work_object_id)
    pages.commit_page(document, "Private content", world_id="managed",
                      expected_revision=page.page.object_revision, expected_working_copy_revision=None)
    read = getattr(workspace_documents, reader)

    def transfer_after_read(*args, **kwargs):
        result = read(*args, **kwargs)
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        return result

    monkeypatch.setattr(workspace_documents, reader, transfer_after_read)
    response = hosted.client.request("GET", f"/api/live/workspace-documents/{document}{suffix}")
    assert response.status_code == 403
    assert "Private" not in response.text


@pytest.mark.parametrize("condition", ["current", "owner_transfer", "new_draft", "read_failure"])
def test_hosted_page_commit_offers_only_current_authorized_snapshot(
    hosted, application_state_dsn, monkeypatch, condition,
):
    from psycopg import OperationalError

    from application_state.content import pages
    from apps.live_control_server.routes import live

    catalog.create_world(name="managed", owner_subject=OWNER)
    page = pages.create_page(
        world_id="managed", title="Saved Page", require_processing_intent=True,
    )
    document = str(page.page.work_object_id)
    body = {
        "document_id": document,
        "markdown": "# Saved Page\n\nExact saved text.\n",
        "expected_revision": page.page.object_revision,
    }
    editor = "/api/live/tiptap/markdown-write"
    snapshot_path = f"/api/live/workspace-documents/{document}/snapshot"
    preparation = hosted.client.request("POST", f"{editor}/prepare", json=body)
    assert preparation.status_code == 200, preparation.text
    body["writer_confirm_token"] = preparation.json()["writer_confirm_token"]
    headers = {"X-Buddy-Verify-Page-Save": "1"}
    read = live.get_workspace_document_snapshot
    original_owner_record = hosted.records["managed"]

    def read_after_commit(root, document_id):
        current = read(root, document_id)
        assert current.loaded_revision == page.page.object_revision + 1
        if condition == "read_failure":
            raise OperationalError("simulated lost read connection")
        if condition == "owner_transfer":
            hosted.records["managed"] = original_owner_record.model_copy(
                update={"owner_subject": OTHER_OWNER},
            )
        elif condition == "new_draft":
            pages.save_draft(
                document, "Private newer draft.", world_id="managed",
                expected_revision=current.loaded_revision,
                expected_working_copy_revision=current.working_copy_revision,
            )
            current = read(root, document_id)
        return current

    with monkeypatch.context() as patch:
        patch.setattr(live, "get_workspace_document_snapshot", read_after_commit)
        committed = hosted.client.request("POST", f"{editor}/commit", json=body, headers=headers)
    assert committed.status_code == 200, committed.text
    assert committed.headers["cache-control"] == "no-store"
    result = committed.json()
    assert result["committed_revision"] == page.page.object_revision + 1

    reopened = hosted.client.request("GET", snapshot_path)
    if condition == "owner_transfer":
        assert reopened.status_code == 403
        assert "verified_page_snapshot" not in result
        assert "Exact saved text." not in committed.text
        hosted.records["managed"] = original_owner_record
    else:
        assert reopened.status_code == 200, reopened.text
    if condition == "new_draft":
        assert "verified_page_snapshot" not in result
        assert "Private newer draft." not in committed.text
        assert reopened.json()["committed_markdown"] == body["markdown"]
    elif condition == "read_failure":
        assert "verified_page_snapshot" not in result
        assert reopened.json()["markdown"] == body["markdown"]
        assert reopened.json()["content_sha256"] == result["normalized_content_sha256"]
    elif condition == "current":
        assert result["verified_page_snapshot"] == reopened.json()
        assert result["verified_page_snapshot"]["markdown"] == body["markdown"]
        replayed = hosted.client.request("POST", f"{editor}/commit", json=body, headers=headers)
        assert replayed.status_code == 200, replayed.text
        assert replayed.json()["verified_page_snapshot"] == reopened.json()
        legacy = hosted.client.request("POST", f"{editor}/commit", json=body)
        assert legacy.status_code == 200, legacy.text
        assert "verified_page_snapshot" not in legacy.json()
        assert legacy.json()["committed_revision"] == result["committed_revision"]


def test_hosted_one_request_page_save_retains_observed_basis_and_exact_replay(
    hosted, application_state_dsn,
):
    from application_state.content import pages

    catalog.create_world(name="managed", owner_subject=OWNER)
    page = pages.create_page(
        world_id="managed", title="Enrolled", require_processing_intent=True,
    )
    document = str(page.page.work_object_id)
    route = "/api/live/tiptap/markdown-write/page-save"
    snapshot_path = f"/api/live/workspace-documents/{document}/snapshot"
    snapshot = hosted.client.request("GET", snapshot_path).json()
    assert snapshot["supports_direct_page_save"] is True
    body = {
        "world_id": "managed",
        "document_id": document,
        "markdown": "# One-request Page\n\nThe verified save.\n",
        "expected_revision": snapshot["loaded_revision"],
        "expected_working_copy_revision": snapshot.get("working_copy_revision"),
    }
    assert hosted.client.request("POST", route, json=body, session="other-session").status_code == 403
    assert hosted.client.request("POST", route, json={**body, "world_id": "foreign"}).status_code == 403

    other = pages.save_draft(
        document, "Another editor's draft.", world_id="managed",
        expected_revision=body["expected_revision"],
        expected_working_copy_revision=body["expected_working_copy_revision"],
    )
    assert other.page.object_revision == body["expected_revision"] + 1
    assert hosted.client.request("POST", route, json=body).status_code == 409
    saved_draft = hosted.client.request("GET", snapshot_path).json()
    assert saved_draft["working_copy_revision"] != body["expected_working_copy_revision"]
    assert saved_draft["markdown"] == "Another editor's draft."

    body["expected_revision"] = saved_draft["loaded_revision"]
    assert hosted.client.request("POST", route, json=body).status_code == 409
    body["expected_working_copy_revision"] = saved_draft["working_copy_revision"]
    lossy = hosted.client.request("POST", route, json={
        **body, "markdown": "# Example\n\n| a | b |\n| :--- | ---: |\n| 1 | 2 |\n",
    })
    assert lossy.status_code == 422
    assert hosted.client.request("GET", snapshot_path).json() == saved_draft

    saved = hosted.client.request("POST", route, json=body)
    assert saved.status_code == 200, saved.text
    assert saved.headers["cache-control"] == "no-store"
    receipt = saved.json()
    opened = hosted.client.request("GET", snapshot_path).json()
    assert receipt["committed_revision"] == body["expected_revision"] + 1
    assert receipt["verified_page_snapshot"] == opened
    assert opened["markdown"] == body["markdown"]
    assert opened["content_sha256"] == receipt["normalized_content_sha256"]
    replay = hosted.client.request("POST", route, json=body)
    assert replay.status_code == 200, replay.text
    assert replay.json() == receipt
    assert hosted.client.request("POST", route, json={**body, "markdown": "Different loss."}).status_code == 409

    pages.save_draft(
        document, "Keep this draft.", world_id="managed",
        expected_revision=opened["loaded_revision"],
        expected_working_copy_revision=opened["working_copy_revision"],
    )
    assert hosted.client.request("POST", route, json=body).status_code == 409
    assert hosted.client.request("GET", snapshot_path).json()["markdown"] == "Keep this draft."


def test_hosted_one_request_page_save_refuses_legacy_and_archived_pages(
    hosted, application_state_dsn,
):
    from application_state.content import pages

    catalog.create_world(name="managed", owner_subject=OWNER)
    for enrolled in (False, True):
        page = pages.create_page(
            world_id="managed", title="Not eligible", require_processing_intent=enrolled,
        )
        if enrolled:
            page = pages.update_page(
                str(page.page.work_object_id), world_id="managed",
                expected_revision=page.page.object_revision, status="discarded",
            )
        document = str(page.page.work_object_id)
        body = {
            "world_id": "managed",
            "document_id": document,
            "markdown": "Would change the document.",
            "expected_revision": page.page.object_revision,
            "expected_working_copy_revision": None,
        }
        response = hosted.client.request("POST", "/api/live/tiptap/markdown-write/page-save", json=body)
        assert response.status_code == 409, response.text
        assert pages.committed_page(document, world_id="managed").revision is None


def test_hosted_one_request_page_save_rechecks_owner_under_the_write_lock(
    hosted, application_state_dsn, monkeypatch,
):
    from application_state.content import pages

    catalog.create_world(name="managed", owner_subject=OWNER)
    page = pages.create_page(
        world_id="managed", title="Enrolled", require_processing_intent=True,
    )
    document = str(page.page.work_object_id)
    body = {
        "world_id": "managed", "document_id": document, "markdown": "Protected content.",
        "expected_revision": page.page.object_revision, "expected_working_copy_revision": None,
    }
    commit = pages.commit_page

    def transfer_then_commit(*args, **kwargs):
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        return commit(*args, **kwargs)

    monkeypatch.setattr(pages, "commit_page", transfer_then_commit)
    result = hosted.client.request("POST", "/api/live/tiptap/markdown-write/page-save", json=body)
    assert result.status_code == 403
    assert pages.committed_page(document, world_id="managed").revision is None


def test_hosted_passage_returns_only_saved_text(hosted, application_state_dsn):
    from application_state.content import pages

    catalog.create_world(name="managed", owner_subject=OWNER)
    page = pages.create_page(world_id="managed", title="Passage")
    document = str(page.page.work_object_id)
    url = f"/api/live/workspace-documents/{document}/snapshot"
    text = "# Scene\nA lantern glows.\n" * 1000
    saved, revision = pages.commit_page(document, text, world_id="managed",
        expected_revision=page.page.object_revision, expected_working_copy_revision=None)
    pages.save_draft(document, "Private draft", world_id="managed",
        expected_revision=saved.page.object_revision,
        expected_working_copy_revision=pages.committed_page(document, world_id="managed").working_copy_revision)
    original = hosted.client.request("GET", url + "?view=committed")
    assert original.status_code == 200
    passage = hosted.client.request("GET", url + "?view=passage")
    assert passage.status_code == 200, passage.text
    assert passage.headers["cache-control"] == "no-store"
    assert passage.json() == {
        "record": original.json()["record"],
        "committed_markdown": revision.markdown,
        "committed_content_sha256": revision.content_sha256,
    }
    assert hosted.client.request("GET", url + "?view=passage", session="other-session").status_code == 403


def test_hosted_build_page_create_save_reopen_and_scope(hosted, application_state_dsn, monkeypatch):
    registered = catalog.create_world(name="managed", owner_subject=OWNER)
    assert registered.record.world_id == "managed"
    assert registered.record.owner_subject == OWNER
    documents = "/api/live/workspace-documents"
    editor = "/api/live/tiptap/markdown-write"
    create = {
        "title": "First source", "kind": "worldbuilding_source",
        "authority_state": "draft", "visibility_state": "internal",
        "source_domain": "worldbuilding", "document_class": "lore",
        "world_id": "managed", "campaign_id": "managed",
    }
    assert hosted.client.request("POST", documents, json=create, session="other-session").status_code == 403
    assert hosted.client.request("POST", documents, json={**create, "campaign_id": "foreign"}).status_code == 403
    created = hosted.client.request("POST", documents, json=create)
    assert created.status_code == 200, created.text
    record = created.json()
    document = f"{documents}/{record['document_id']}"
    from tests.integration.test_build_images_postgres import saved_image

    artwork = saved_image(access.hosted_world_media_owner("managed"))
    foreign_artwork = saved_image(access.hosted_world_media_owner("foreign"))
    markdown = f"# First source\n\nThe pilot town has a well.\n\n![Well](dmb-media:{artwork['asset_id']})\n"
    request = {
        "document_id": record["document_id"], "markdown": markdown,
        "expected_revision": record["revision"],
    }

    assert hosted.client.request("GET", document, session="other-session").status_code == 403
    assert hosted.client.request("GET", f"{document}/snapshot?world_id=foreign").status_code == 403
    assert hosted.client.request("POST", f"{editor}/prepare", json=request, session="other-session").status_code == 403
    foreign_request = {**request, "markdown": f"![Foreign](dmb-media:{foreign_artwork['asset_id']})"}
    assert hosted.client.request("POST", f"{editor}/prepare", json=foreign_request).status_code == 422
    prepared = hosted.client.request("POST", f"{editor}/prepare", json=request)
    assert prepared.status_code == 200, prepared.text
    token = prepared.json()["writer_confirm_token"]
    commit = {**request, "writer_confirm_token": token}
    assert hosted.client.request("POST", f"{editor}/commit", json=commit, session="other-session").status_code == 403
    from apps.live_control_server.services import tiptap_markdown_write

    validate_media = tiptap_markdown_write.validate_saved_media_references
    with monkeypatch.context() as patch:
        def transfer_during_validation(markdown, owner):
            validate_media(markdown, owner)
            from fastapi import HTTPException

            def reject_previous_owner(*_):
                raise HTTPException(403, detail="World ownership changed")

            patch.setattr(access, "_owned_world", reject_previous_owner)

        patch.setattr(tiptap_markdown_write, "validate_saved_media_references", transfer_during_validation)
        assert hosted.client.request("POST", f"{editor}/commit", json=commit).status_code == 403
    unchanged = hosted.client.request("GET", f"{document}/snapshot")
    assert unchanged.status_code == 200
    assert unchanged.json()["loaded_revision"] == record["revision"]

    committed = hosted.client.request("POST", f"{editor}/commit", json=commit)
    assert committed.status_code == 200, committed.text
    reopened = hosted.client.request("GET", f"{document}/snapshot")
    assert reopened.status_code == 200, reopened.text
    assert reopened.headers["cache-control"] == "no-store"
    assert "The pilot town has a well." in reopened.json()["markdown"]


    previous = reopened.json()
    rename = {"title": "Renamed Pilot page", "expected_revision": previous["record"]["revision"]}
    assert hosted.client.request("PATCH", document, json=rename, session="other-session").status_code == 403
    assert hosted.client.request("PATCH", document, json={**rename, "visibility_state": "player_safe"}).status_code == 403
    assert hosted.client.request("PATCH", document, json={"title": rename["title"]}).status_code == 403
    assert hosted.client.request("PATCH", f"{document}?world_id=foreign", json=rename).status_code == 403
    renamed = hosted.client.request("PATCH", document, json=rename)
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["title"] == rename["title"]
    assert hosted.client.request("PATCH", document, json=rename).status_code == 409
    reopened = hosted.client.request("GET", f"{document}/snapshot")
    assert reopened.status_code == 200, reopened.text
    assert reopened.json()["record"]["title"] == rename["title"]
    assert reopened.json()["markdown"] == previous["markdown"]

    recap = {
        "expected_revision": reopened.json()["record"]["revision"],
        "recap_campaign_id": "winter-campaign",
        "recap_session": 8,
    }
    assert hosted.client.request("PATCH", document, json=recap, session="other-session").status_code == 403
    assert hosted.client.request("PATCH", document, json={**recap, "recap_session": True}).status_code == 403
    from apps.live_control_server.services import managed_world_graph_projection, recap_ingest_context

    binding = SimpleNamespace(managed_world_id="managed", native_world_id="managed-native", binding_version=1)

    listing = f"{document}/recap-campaigns"
    calls = []
    token = recap_ingest_context.recap_binding_token(binding)

    def campaigns(world):
        calls.append(world)
        return token, ["winter-campaign"]

    monkeypatch.setattr(recap_ingest_context, "list_recap_campaigns", campaigns)
    assert hosted.client.request("GET", listing, session="other-session").status_code == 403
    assert hosted.client.request("GET", listing + "?world_id=elsewhere").status_code == 403
    assert calls == []
    listed = hosted.client.request("GET", listing)
    assert listed.status_code == 200, listed.text
    assert listed.json() == {"world_id": "managed", "binding": token, "campaign_ids": ["winter-campaign"], "can_create": True}
    assert calls == ["managed"]
    recap["recap_binding"] = token

    def verified_recap_context(*, managed_world_id, campaign_id):
        assert managed_world_id == "managed"
        if campaign_id != "winter-campaign":
            raise recap_ingest_context.RecapIngestContextError(
                "Campaign is absent from this World", code="campaign_not_found", status_code=404,
            )
        return binding

    monkeypatch.setattr(recap_ingest_context, "resolve_verified_recap_campaign", verified_recap_context)
    def resolve_locked_binding(world):
        import psycopg

        with psycopg.connect(application_state_dsn, autocommit=True) as conn:
            with pytest.raises(psycopg.errors.LockNotAvailable):
                conn.execute(
                    "SELECT 1 FROM workspace.managed_world WHERE world_id = %s FOR UPDATE NOWAIT",
                    (world,),
                )
        return binding

    monkeypatch.setattr(managed_world_graph_projection, "resolve_managed_world_binding", resolve_locked_binding)
    assert hosted.client.request(
        "PATCH", document, json={**recap, "recap_campaign_id": "another-world-campaign"},
    ).status_code == 404
    with monkeypatch.context() as patch:
        patch.setattr(
            managed_world_graph_projection, "resolve_managed_world_binding",
            lambda _: SimpleNamespace(managed_world_id="managed", native_world_id="new-native", binding_version=2),
        )
        assert hosted.client.request("PATCH", document, json=recap).status_code == 409
    for registration in ({}, {"register_recap_campaign": True}):
        stale = {**recap, **registration, "recap_binding": "0" * 64}
        assert hosted.client.request("PATCH", document, json=stale).status_code == 409
    saved_recap = hosted.client.request("PATCH", document, json=recap)
    assert saved_recap.status_code == 200, saved_recap.text
    assert hosted.client.request("PATCH", document, json=recap).status_code == 409
    reopened = hosted.client.request("GET", f"{document}/snapshot")
    assert reopened.status_code == 200, reopened.text
    assert reopened.json()["record"]["recap_campaign_id"] == "winter-campaign"
    assert reopened.json()["record"]["recap_session"] == 8
    assert reopened.json()["markdown"] == previous["markdown"]

    registrations = []
    def register(target, campaign):
        assert target == resolve_locked_binding("managed")
        if (target.native_world_id, campaign) not in registrations:
            registrations.append((target.native_world_id, campaign))

    with monkeypatch.context() as patch:
        patch.setattr(recap_ingest_context, "register_recap_campaign", register)
        request = {**recap, "register_recap_campaign": True, "recap_campaign_id": "test-new-campaign",
                   "expected_revision": reopened.json()["record"]["revision"]}
        assert hosted.client.request("PATCH", document, json=request, session="other-session").status_code == 403
        assert hosted.client.request("PATCH", document, json={**request, "expected_revision": recap["expected_revision"]}).status_code == 409
        assert registrations == []
        registered = hosted.client.request("PATCH", document, json=request)
        assert registered.status_code == 200, registered.text
        assert registered.json()["recap_campaign_id"] == "test-new-campaign"
        repeated = hosted.client.request("PATCH", document, json={**request, "expected_revision": registered.json()["revision"]})
        assert repeated.status_code == 200, repeated.text
        assert repeated.json()["revision"] == registered.json()["revision"]
        assert registrations == [("managed-native", "test-new-campaign")]

    restored = hosted.client.request("PATCH", document, json={**recap, "expected_revision": registered.json()["revision"]})
    assert restored.status_code == 200, restored.text
    reopened = hosted.client.request("GET", f"{document}/snapshot")

    from apps.live_control_server.services import graph_preview_runner, graph_run_registry

    runs = {}

    def run_extraction(*, source_artifact_id, **kwargs):
        run_id = str(uuid4())
        run = SimpleNamespace(
            run_id=run_id, source_artifact_id=source_artifact_id, source_domain="worldbuilding",
            lineage={},
            model_dump=lambda **kwargs: {"run_id": run_id},
        )
        runs[run_id] = run
        return SimpleNamespace(run=run, failure_kind=None, diagnostics=[])

    monkeypatch.setattr(graph_preview_runner, "run_worldbuilding_production_extraction", run_extraction)
    monkeypatch.setattr(graph_run_registry, "get_extraction_run", runs.__getitem__)
    launch = "/api/live/graph-preview/extraction-runs"
    snapshot = reopened.json()
    extraction = {
        "document_id": record["document_id"],
        "expected_revision": snapshot["record"]["revision"],
        "expected_content_sha256": snapshot["content_sha256"],
    }
    native_source = f"{document}/native-world-source"
    revision = snapshot["record"]["revision"]
    native_reads = []

    def read_native_source(_root, document_id, *, expected_revision):
        native_reads.append((document_id, expected_revision))
        return workspace_documents.NativeWorldSourceAdmissionStatus(
            state="pending", world_id="managed", document_id=document_id,
            loaded_revision=revision, body_sha256=snapshot["content_sha256"],
            admission_id="test-admission", space_id="native-managed",
        )

    monkeypatch.setattr(workspace_documents, "read_native_world_source_status", read_native_source)
    assert hosted.client.request("GET", native_source, session="other-session").status_code == 403
    assert hosted.client.request("GET", native_source + "?world_id=managed").status_code == 403
    assert hosted.client.request("GET", native_source + "?expected_revision=1&expected_revision=2").status_code == 403
    assert not native_reads
    for query, expected in (("", None), (f"?expected_revision={revision}", revision)):
        status = hosted.client.request("GET", native_source + query)
        assert status.status_code == 200, status.text
        assert status.json()["document_id"] == record["document_id"]
        assert status.json()["loaded_revision"] == revision
        assert status.headers["cache-control"] == "no-store"
        assert native_reads[-1] == (record["document_id"], expected)

    assert snapshot["record"]["target_relpath"] is None
    assert hosted.client.request("POST", launch, json=extraction, session="other-session").status_code == 403
    assert not runs

    from apps.live_control_server.services import source_artifact_registry

    original_world = hosted.records["managed"]
    committed_page_input = source_artifact_registry._committed_page_input

    def transfer_after_snapshot(*args, **kwargs):
        saved = committed_page_input(*args, **kwargs)
        hosted.records["managed"] = original_world.model_copy(update={"owner_subject": OTHER_OWNER})
        return saved

    def transfer_after_registration(_root, candidate, _content, *, authorize):
        authorize()
        hosted.records["managed"] = original_world.model_copy(update={"owner_subject": OTHER_OWNER})
        return candidate

    with monkeypatch.context() as transfer:
        transfer.setattr(source_artifact_registry, "_committed_page_input", transfer_after_snapshot)
        transfer.setattr(source_artifact_registry, "_register_source_input",
                         lambda **_: pytest.fail("Source registered after ownership changed"))
        blocked = hosted.client.request("POST", launch, json=extraction)
        assert blocked.status_code == 403, blocked.text
        assert not runs
    hosted.records["managed"] = original_world

    with monkeypatch.context() as transfer:
        transfer.setattr(source_artifact_registry, "_register_page_source", transfer_after_registration)
        blocked = hosted.client.request("POST", launch, json=extraction)
        assert blocked.status_code == 403, blocked.text
        assert not runs
    hosted.records["managed"] = original_world

    started = hosted.client.request("POST", launch, json=extraction)
    assert started.status_code == 200, started.text
    exact_run = f"{launch}/{started.json()['run']['run_id']}"
    for route in (exact_run, f"{exact_run}/build-context"):
        assert hosted.client.request("GET", route, session="other-session").status_code == 403
        read = hosted.client.request("GET", route)
        assert read.status_code == 200, read.text
        assert read.headers["cache-control"] == "no-store"

    reviewed_runs = []

    def read_review_package(run_id):
        reviewed_runs.append(run_id)
        raise extract_promote.ExtractPromoteError(
            "Review package is still being prepared.",
            code="review_package_pending",
            status_code=409,
        )

    monkeypatch.setattr(extract_promote, "get_exact_run_review_package", read_review_package)
    run_id = started.json()["run"]["run_id"]
    review_route = f"/api/live/extract-promote/runs/{run_id}/review-package"
    assert hosted.client.request("GET", review_route, session="other-session").status_code == 403
    assert not reviewed_runs
    read = hosted.client.request("GET", review_route)
    assert read.status_code == 409, read.text
    assert reviewed_runs == [run_id]
    assert read.headers["cache-control"] == "no-store"


def test_hosted_graph_depiction_requires_owner_and_current_entity(hosted, monkeypatch):
    from uuid import uuid4

    import dungeonmind.application.vnext as core
    from application_state import graph_depictions, map_publication
    from apps.live_control_server.models.native_graph_inspection import InspectionPin

    entity = "ent:depiction-fixture"
    body = _inspection_payload(hosted, entity)

    class EntityReader:
        def get_complete_entity(self, read, selected_id):
            return _inspection_entity(body) if selected_id == entity else SimpleNamespace(assertions=(), found=False)

    def pinned(scope, principal, **kwargs):
        bound = inspection_service.native.binding(scope.managed_world_id)
        return bound, None, None, InspectionPin.model_validate(body["scope"]), None

    from apps.live_control_server.services import native_graph_record_assertion as record_reader

    monkeypatch.setattr(core, "EntityReadService", EntityReader)
    monkeypatch.setattr(record_reader, "EntityReadService", EntityReader)
    monkeypatch.setattr(inspection_service, "EntityReadService", EntityReader)
    monkeypatch.setattr(inspection_service, "_pinned", pinned)
    asset = uuid4()
    path = "/api/live/graph-authoring/worlds/managed/graph-depictions"
    update = {"asset_id": str(asset), "entity_id": entity, "expected_revision_id": body["scope"]["revision_id"]}
    saved = []

    def save(target, *, media_owner, asset_id, previous_asset_id, authorize):
        authorize(None)
        saved.append((target, media_owner, asset_id, previous_asset_id))

    from contextlib import nullcontext
    conn = object()
    monkeypatch.setattr(inspection_service, "unit_of_work", lambda: nullcontext(conn))

    def links(target, *, media_owner, connection=None):
        assert connection is None or connection is conn
        assert (target, media_owner) == saved[0][:2]
        return (graph_depictions.GraphDepiction(asset, "a" * 64, "image/png", 3, 3),)

    monkeypatch.setattr(graph_depictions, "save_graph_depiction", save)
    monkeypatch.setattr(graph_depictions, "list_graph_depictions", links)
    monkeypatch.setattr(map_publication, "map_evidence_links", lambda *a, **kw: pytest.fail("no visual regions"))
    assert hosted.client.request("POST", path, json=update, session="other-session").status_code == 403
    assert hosted.client.request("POST", path, json=update, origin=None).status_code == 403
    assert hosted.client.request("POST", path, json={**update, "expected_revision_id": "stale"}).status_code == 409
    assert hosted.client.request("POST", path, json={**update, "entity_id": "ent:unknown"}).status_code == 404
    assert saved == []
    result = hosted.client.request("POST", path, json=update)
    assert result.status_code == 200, result.text
    assert saved[0][1:] == ("hosted_world:managed", asset, None)
    assert result.json()["depictions"][0]["asset_id"] == str(asset)
    body["selection"]["include_depictions"] = True
    inspection = hosted.client.request("POST", INSPECTION, json=body)
    assert inspection.status_code == 200, inspection.text
    assert inspection.json()["depictions"] == result.json()["depictions"]
    assert inspection.json()["map_evidence_regions"] == {}


def test_hosted_image_import_is_private_and_idempotent(hosted, application_state_dsn):
    from io import BytesIO

    from PIL import Image

    from application_state.unit_of_work import unit_of_work

    world_id = "managed"
    with unit_of_work() as conn:
        conn.execute(
            "INSERT INTO workspace.managed_world (world_id, name, source_root_relpath, created_at, owner_subject, revision) "
            "VALUES (%s, 'Managed', 'corpus/managed', 'fixture', %s, 1)",
            (world_id, OWNER),
        )
    buffer = BytesIO()
    Image.new("RGB", (3, 3), "orange").save(buffer, format="PNG")
    payload = buffer.getvalue()
    path = f"/api/live/media/images/worlds/{world_id}/import"

    assert hosted.client.request("POST", path, content=payload, origin=None).status_code == 403
    assert hosted.client.request("POST", path, content=payload, session="other-session").status_code == 403
    assert hosted.client.request("POST", path, content=b"invalid").status_code == 422
    imported = hosted.client.request("POST", path, content=payload)
    assert imported.status_code == 200, imported.text
    record = imported.json()
    assert record["state"] == "staged"
    assert record["delivery_url"] is None
    assert hosted.client.request("POST", path, content=payload).json()["asset_id"] == record["asset_id"]
    map_path = f"{path}-map"
    assert hosted.client.request("POST", map_path, content=payload, session="other-session").status_code == 403
    assert hosted.client.request("POST", map_path, content=payload).json()["asset_id"] == record["asset_id"]
    with unit_of_work() as conn:
        assert conn.execute(
            "SELECT count(*) FROM media.map_original WHERE asset_id = %s",
            (record["asset_id"],),
        ).fetchone() == (1,)
    original = f"/api/live/media/images/{record['asset_id']}/original"
    assert hosted.client.request("GET", original).content == payload
    assert hosted.client.request("GET", original, session="other-session").status_code == 403

    asset_path = original.removesuffix("/original")
    headers = {"If-Match": f'"{record["created_at"]}/staged"'}
    assert hosted.client.request("DELETE", asset_path, headers=headers, session="other-session").status_code == 403
    assert hosted.client.request("DELETE", asset_path, headers=headers, origin=None).status_code == 403
    assert hosted.client.request("DELETE", asset_path).status_code == 412
    deleted = hosted.client.request("DELETE", asset_path, headers=headers)
    assert deleted.status_code == 204, deleted.text
    assert hosted.client.request("GET", original).status_code == 403
    assert hosted.client.request("POST", path, content=payload).status_code == 200
    assert hosted.client.request("DELETE", asset_path, headers=headers).status_code == 409
    assert hosted.client.request("GET", original).content == payload

    with unit_of_work() as conn:
        conn.execute("UPDATE workspace.managed_world SET owner_subject = %s WHERE world_id = %s", (OTHER_OWNER, world_id))
    different = BytesIO()
    Image.new("RGB", (2, 2), "blue").save(different, format="PNG")
    assert hosted.client.request("POST", path, content=different.getvalue()).status_code == 403
    with unit_of_work() as conn:
        assert conn.execute(
            "SELECT count(*) FROM media.asset WHERE owner_id = %s",
            (access.hosted_world_media_owner(world_id),),
        ).fetchone() == (1,)


def test_hosted_saved_artwork_owner_and_original(hosted, application_state_dsn, monkeypatch):
    from io import BytesIO

    from PIL import Image
    from application_state import media

    world_id = next(iter(access.hosted_auth.hosted_world_access()))
    image = BytesIO()
    Image.new("RGB", (2, 2)).save(image, format="PNG")
    payload = image.getvalue()
    asset = media.stage_image(payload, access.hosted_world_media_owner(world_id), {})
    path = f"/api/live/media/images/{asset['asset_id']}"
    metadata = hosted.client.request("GET", f"{path}/metadata")
    assert metadata.status_code == 200, metadata.text
    assert metadata.json()["asset_id"] == str(asset["asset_id"])
    assert "visual" not in metadata.json()
    diagnostic_path = f"{path}/metadata?visual_trace=true"
    diagnostic = hosted.client.request("GET", diagnostic_path)
    assert diagnostic.status_code == 200, diagnostic.text
    assert diagnostic.headers["cache-control"] == "no-store"
    assert diagnostic.json()["visual"]["records"] == []
    assert hosted.client.request("GET", diagnostic_path, session="other-session").status_code == 403
    for invalid in (diagnostic_path+"&visual_trace=true", diagnostic_path+"&world_id=other",
                    f"{path}/original?visual_trace=true"):
        assert hosted.client.request("GET", invalid).status_code == 403
    original = hosted.client.request("GET", f"{path}/original")
    assert original.status_code == 200, original.text
    assert original.content == payload
    assert original.headers["cache-control"] == "no-store"
    for suffix in ("metadata", "original"):
        assert hosted.client.request("GET", f"{path}/{suffix}", session="other-session").status_code == 403
        assert hosted.client.request("GET", f"{path}/{suffix}?world_id={world_id}").status_code == 403

    from unittest.mock import ANY, AsyncMock
    from uuid import UUID

    from apps.live_control_server.routes import media_images
    from tests.integration.test_build_images_postgres import ready

    owner = access.hosted_world_media_owner(world_id)
    def save_with_guard(identifier, scope, *, authorize_write):
        authorize_write()
        return ready(media.get_asset(identifier, scope))

    save = AsyncMock(side_effect=save_with_guard)
    monkeypatch.setattr(media_images.media_storage, "save_asset", save)
    save_path = f"{path}/save"
    assert hosted.client.request("POST", save_path, json={}, session="other-session").status_code == 403
    assert hosted.client.request("POST", save_path, json={}, origin=None).status_code == 403
    assert hosted.client.request("POST", save_path, json={"unexpected": True}).status_code == 403
    save.assert_not_called()
    saved = hosted.client.request("POST", save_path, json={})
    assert saved.status_code == 200, saved.text
    assert saved.json()["state"] == "ready"
    assert media.get_asset(asset["asset_id"], owner)["state"] == "ready"
    save.assert_awaited_once_with(UUID(str(asset["asset_id"])), owner, authorize_write=ANY)

    from types import SimpleNamespace

    provider = SimpleNamespace(
        generate_image=AsyncMock(return_value=SimpleNamespace(
            images=[SimpleNamespace(content=payload, media_type="image/png")],
            observation=SimpleNamespace(model_dump=lambda **kwargs: {"provider": "fixture"}),
        )),
        aclose=AsyncMock(),
    )
    monkeypatch.setattr(media_images, "_fal_key", lambda: "fixture")
    monkeypatch.setattr(media_images, "_image_client", lambda: provider)
    asset_id = str(asset["asset_id"])
    parent = media.get_asset(asset_id, owner)
    edit_path = f"/api/live/media/images/{asset_id}/regenerate"
    edit = {"mode": "new", "instructions": "Paint the gate at dawn.", "expected_content_sha256": parent["content_sha256"]}
    assert hosted.client.request("POST", edit_path, json=edit, session="other-session").status_code == 403
    assert hosted.client.request("POST", edit_path, json=edit, origin=None).status_code == 403
    assert hosted.client.request("POST", edit_path, json={**edit, "expected_content_sha256": "0" * 64}).status_code == 409
    provider.generate_image.assert_not_called()
    regenerated = hosted.client.request("POST", edit_path, json=edit)
    assert regenerated.status_code == 200, regenerated.text
    child = regenerated.json()["asset_id"]
    assert child != asset_id
    assert regenerated.json()["parent_asset_id"] == asset_id
    assert media.get_asset(child, owner)["state"] == "staged"
    assert media.get_asset(asset_id, owner) == parent
    assert hosted.client.request("GET", f"/api/live/media/images/{child}/original").content == payload
    provider.generate_image.assert_awaited_once()

    from unittest.mock import Mock

    stage = Mock(wraps=media.stage_image)
    monkeypatch.setattr(media, "stage_image", stage)
    generated_result = provider.generate_image.return_value

    async def transfer_during_generation(*_args):
        hosted.records[world_id] = hosted.records[world_id].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        return generated_result

    provider.generate_image.side_effect = transfer_during_generation
    denied = hosted.client.request("POST", edit_path, json=edit)
    assert denied.status_code == 403, denied.text
    assert provider.generate_image.await_count == 2
    stage.assert_not_called()


def test_hosted_plan_context_requires_exact_owned_world(hosted):
    world_id = next(iter(access.hosted_auth.hosted_world_access()))
    for query, version in ((f"world_id={world_id}", "v1"), (f"scope_mode=world&world_id={world_id}", "v2")):
        path = f"/api/live/plan-view?{query}"
        hosted.catalog_reads.clear()
        response = hosted.client.request("GET", path)
        assert response.status_code == 200, response.text
        assert hosted.catalog_reads == [world_id, world_id]  # middleware and route recheck
        assert response.json()["world_id"] == world_id
        assert response.json()["schema_version"] == f"dmb_managed_world_plan_context_{version}"
        assert response.headers["cache-control"] == "no-store"
        assert hosted.client.request("GET", path, session="other-session").status_code == 403
    for query in ("", f"?world_id={world_id}&world_id={world_id}", f"?world_id={world_id}&campaign_id=other"):
        assert hosted.client.request("GET", f"/api/live/plan-view{query}").status_code == 403


def test_plan_context_rechecks_ownership_after_admission(hosted, monkeypatch):
    read = catalog.get_world

    def transfer_after_read(world_id):
        snapshot = read(world_id)
        hosted.records[world_id] = hosted.records[world_id].model_copy(update={"owner_subject": OTHER_OWNER})
        return snapshot

    monkeypatch.setattr(catalog, "get_world", transfer_after_read)
    response = hosted.client.request("GET", "/api/live/plan-view?world_id=managed")
    assert response.status_code == 403
    assert hosted.catalog_reads == ["managed", "managed"]


def test_hosted_plan_inventory_reopens_an_exact_owned_plan(hosted, application_state_dsn, tmp_path):
    catalog.save_world(hosted.records["managed"], expected_revision=0)
    from apps.live_control_server.services.workspace_document_registry import create_world_owned_plan_v2

    plan = create_world_owned_plan_v2(tmp_path, world_id="managed", title="Hosted session plan")
    base = "/api/live/workspace-documents"
    inventory = f"{base}/world-plans?world_id=managed"
    snapshot = f"{base}/{plan.document_id}/snapshot"
    listed = hosted.client.request("GET", inventory)
    assert listed.status_code == 200, listed.text
    assert listed.json() == {
        "world_id": "managed",
        "records": [{"document_id": plan.document_id, "title": plan.title, "revision": plan.revision}],
    }
    read = hosted.client.request("GET", snapshot)
    assert read.status_code == 200, read.text
    assert read.json()["record"]["document_id"] == plan.document_id
    assert read.json()["record"]["world_id"] == "managed"
    for path in (inventory, snapshot):
        assert hosted.client.request("GET", path, session="other-session").status_code == 403
    for path in (inventory + "&scope_mode=world", snapshot + "?view=committed", f"{base}/{plan.document_id}"):
        assert hosted.client.request("GET", path).status_code == 403


@pytest.mark.parametrize("with_artwork", [False, True])
def test_hosted_owner_saves_exact_world_plan(hosted, application_state_dsn, tmp_path, monkeypatch, with_artwork):
    from apps.live_control_server.services.workspace_document_registry import create_world_owned_plan_v2

    plan = create_world_owned_plan_v2(tmp_path, world_id="managed", title="Before")
    editor = "/api/live/tiptap/markdown-write"
    body = {
        "schema_version": "dmb_tiptap_markdown_write_prepare_v2",
        "scope_mode": "world",
        "world_id": "managed",
        "document_id": plan.document_id,
        "title": "After",
        "markdown": "# After\n\nA saved Plan.\n",
        "expected_revision": plan.revision,
    }
    if with_artwork:
        from tests.integration.test_build_images_postgres import saved_image

        artwork = saved_image(access.hosted_world_media_owner("managed"))
        foreign = saved_image(access.hosted_world_media_owner("foreign"))
        body["markdown"] += f"\n![Plan map](dmb-media:{artwork['asset_id']})\n"
        foreign_body = {**body, "markdown": f"![Foreign map](dmb-media:{foreign['asset_id']})"}
        assert hosted.client.request("POST", f"{editor}/prepare", json=foreign_body).status_code == 422
    assert hosted.client.request("POST", f"{editor}/prepare", json=body, session="other-session").status_code == 403
    assert hosted.client.request("POST", f"{editor}/prepare", json={**body, "world_id": "foreign"}).status_code == 403
    prepared = hosted.client.request("POST", f"{editor}/prepare", json=body)
    assert prepared.status_code == 200, prepared.text
    commit = {
        **body,
        "schema_version": "dmb_tiptap_markdown_write_commit_v2",
        "expected_revision": prepared.json()["registry_revision"],
        "writer_confirm_token": prepared.json()["writer_confirm_token"],
    }
    assert hosted.client.request("POST", f"{editor}/commit", json=commit, session="other-session").status_code == 403
    if with_artwork:
        from fastapi import HTTPException
        from apps.live_control_server.services import tiptap_markdown_write

        snapshot_path = f"/api/live/workspace-documents/{plan.document_id}/snapshot"
        before = hosted.client.request("GET", snapshot_path)
        assert before.status_code == 200
        validate_media = tiptap_markdown_write.validate_saved_media_references
        with monkeypatch.context() as patch:
            def transfer_during_validation(markdown, owner):
                validate_media(markdown, owner)

                def reject_previous_owner(*_):
                    raise HTTPException(403, detail="World ownership changed")

                patch.setattr(access, "_owned_world", reject_previous_owner)

            patch.setattr(tiptap_markdown_write, "validate_saved_media_references", transfer_during_validation)
            assert hosted.client.request("POST", f"{editor}/commit", json=commit).status_code == 403
        unchanged = hosted.client.request("GET", snapshot_path)
        assert unchanged.status_code == 200
        assert unchanged.json()["loaded_revision"] == before.json()["loaded_revision"]
        assert unchanged.json()["markdown"] == before.json()["markdown"]
    saved = hosted.client.request("POST", f"{editor}/commit", json=commit)
    assert saved.status_code == 200, saved.text

    from application_state.content import service as content_service

    body_checks = []
    load_body = content_service._snapshot_body

    def count_body(conn, obj):
        body_checks.append(str(obj.work_object_id))
        return load_body(conn, obj)

    snapshot_path = f"/api/live/workspace-documents/{plan.document_id}/snapshot"
    with monkeypatch.context() as count:
        count.setattr(content_service, "_snapshot_body", count_body)
        snapshot = hosted.client.request("GET", snapshot_path)
        assert snapshot.status_code == 200, snapshot.text
        assert body_checks == [plan.document_id]
        body_checks.clear()
        assert hosted.client.request("GET", snapshot_path, session="other-session").status_code == 403
        assert body_checks == []

    assert snapshot.json()["record"]["title"] == "After"
    assert snapshot.json()["markdown"] == body["markdown"]
    path = f"/api/live/workspace-documents/{plan.document_id}/committed-revision"
    committed = hosted.client.request("GET", path)
    assert committed.status_code == 200, committed.text
    assert committed.json()["world_id"] == "managed"
    assert committed.json()["document_id"] == plan.document_id
    assert committed.json()["markdown"] == body["markdown"]
    assert committed.json()["content_sha256"] == saved.json()["normalized_content_sha256"]
    assert committed.headers["cache-control"] == "no-store"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "?world_id=managed").status_code == 403

    if not with_artwork:
        read_snapshot = workspace_documents.get_workspace_document_snapshot
        original_world = hosted.records["managed"]

        def transfer_after_snapshot(*args):
            result = read_snapshot(*args)
            hosted.records["managed"] = original_world.model_copy(update={"owner_subject": OTHER_OWNER})
            return result

        with monkeypatch.context() as transfer:
            transfer.setattr(workspace_documents, "get_workspace_document_snapshot", transfer_after_snapshot)
            denied = hosted.client.request("GET", snapshot_path)
            assert denied.status_code == 403
            assert "A saved Plan." not in denied.text
        hosted.records["managed"] = original_world

    if with_artwork:
        title_only = {**body, "title": "Renamed", "expected_revision": snapshot.json()["loaded_revision"]}
        prepared_title = hosted.client.request("POST", f"{editor}/prepare", json=title_only)
        assert prepared_title.status_code == 200, prepared_title.text
        commit_title = {
            **title_only,
            "schema_version": "dmb_tiptap_markdown_write_commit_v2",
            "writer_confirm_token": prepared_title.json()["writer_confirm_token"],
        }
        read_revision = content_service.repo.get_work_revision
        with monkeypatch.context() as patch:
            def transfer_after_read(*args, **kwargs):
                revision = read_revision(*args, **kwargs)

                def reject_previous_owner(*_):
                    raise HTTPException(403, detail="World ownership changed")

                patch.setattr(access, "_owned_world", reject_previous_owner)
                return revision

            patch.setattr(content_service.repo, "get_work_revision", transfer_after_read)
            assert hosted.client.request("POST", f"{editor}/commit", json=commit_title).status_code == 403
        assert hosted.client.request("GET", snapshot_path).json()["record"]["title"] == "After"


def test_hosted_plan_editor_save_preserves_exact_revisions(hosted, application_state_dsn, monkeypatch):
    from fastapi import HTTPException

    from application_state.content import service as content
    from application_state.storage_observation import observe_storage
    from apps.live_control_server.routes import live as live_routes
    from apps.live_control_server.services import tiptap_markdown_write

    catalog.save_world(hosted.records["managed"], expected_revision=0)
    plan = content.create_world_plan(title="River gate", world_id="managed")
    document_id = str(plan.work_object_id)
    original = "# River gate\n\nThe gate is closed.\n"
    base, first = content.commit_plan(
        document_id, original, expected_revision=plan.object_revision, expected_world_id="managed",
    )
    path = "/api/live/tiptap/markdown-write/plan-save"
    snapshot = f"/api/live/workspace-documents/{document_id}/snapshot"
    committed = f"/api/live/workspace-documents/{document_id}/committed-revision"
    edited = "# River gate\n\nThe gate is open.\n"
    body = {
        "world_id": "managed", "document_id": document_id, "title": plan.title,
        "markdown": edited, "expected_revision": base.object_revision,
    }
    assert hosted.client.request("POST", path, json=body, session="other-session").status_code == 403
    assert hosted.client.request("POST", path, json={**body, "world_id": "foreign"}).status_code == 403
    assert hosted.client.request("POST", path + "?world_id=managed", json=body).status_code == 403
    assert hosted.client.request("POST", path, json={**body, "expected_revision": base.object_revision + 1}).status_code == 409

    observations = []
    save_editor = live_routes.save_plan_editor

    def observe_save(**kwargs):
        with observe_storage() as metrics:
            result = save_editor(**kwargs)
        observations.append(metrics)
        return result

    with monkeypatch.context() as observe:
        observe.setattr(live_routes, "save_plan_editor", observe_save)
        save = hosted.client.request("POST", path, json=body)
    assert save.status_code == 200, save.text
    assert len(observations) == 1
    assert observations[0]["connection"].count == 2
    receipt = save.json()
    assert receipt["registry_revision"] == receipt["committed_revision"] == base.object_revision + 2
    assert receipt["revision_n"] == first.revision_n + 1
    readback = hosted.client.request("GET", committed).json()
    assert (readback["markdown"], readback["work_revision_id"], readback["object_revision"]) == (
        edited, receipt["work_revision_id"], receipt["committed_revision"],
    )
    assert hosted.client.request("POST", path, json=body).status_code == 409

    next_markdown = edited + "\nAn interrupted edit.\n"
    next_save = {**body, "expected_revision": receipt["committed_revision"], "markdown": next_markdown}
    prepare = tiptap_markdown_write._prepare_plan_postgres
    with monkeypatch.context() as transfer:
        def prepare_then_revoke(**kwargs):
            prepared = prepare(**kwargs)

            def deny_previous_owner(*_):
                raise HTTPException(403, detail="World owner changed")

            transfer.setattr(access, "_require_world_owner", deny_previous_owner)
            return prepared

        transfer.setattr(tiptap_markdown_write, "_prepare_plan_postgres", prepare_then_revoke)
        denied = hosted.client.request("POST", path, json=next_save)
        assert denied.status_code == 403, denied.text

    pending = hosted.client.request("GET", snapshot).json()
    assert pending["loaded_revision"] == receipt["committed_revision"] + 1
    assert pending["markdown"] == next_markdown
    assert pending["record"]["content_status"] == "draft"
    existing_revision = hosted.client.request("GET", committed).json()
    assert existing_revision["work_revision_id"] == receipt["work_revision_id"]
    assert existing_revision["markdown"] == edited
    assert existing_revision["has_divergent_working_copy"]


def test_hosted_owner_creates_lists_and_reopens_plan(hosted, application_state_dsn):
    catalog.save_world(hosted.records["managed"], expected_revision=0)
    base = "/api/live/workspace-documents"
    create = f"{base}/world-plans"
    body = {
        "schema_version": "dmb_workspace_document_create_v2",
        "scope_mode": "world",
        "world_id": "managed",
        "title": "New hosted Plan",
    }
    assert hosted.client.request("POST", create, json=body, session="other-session").status_code == 403
    assert hosted.client.request("POST", create, json={**body, "world_id": "foreign"}).status_code == 403
    assert hosted.client.request("POST", create + "?world_id=managed", json=body).status_code == 403
    created = hosted.client.request("POST", create, json=body)
    assert created.status_code == 200, created.text
    record = created.json()
    assert record["world_id"] == "managed"
    assert record["campaign_id"] is None
    assert created.headers["cache-control"] == "no-store"
    listed = hosted.client.request("GET", create + "?world_id=managed")
    assert listed.status_code == 200, listed.text
    assert [row["document_id"] for row in listed.json()["records"]] == [record["document_id"]]
    snapshot = hosted.client.request("GET", f"{base}/{record['document_id']}/snapshot")
    assert snapshot.status_code == 200, snapshot.text
    assert snapshot.json()["record"]["title"] == body["title"]


def test_hosted_play_review_denies_ownership_transfer_during_read(hosted, monkeypatch):
    from uuid import uuid4

    from application_state.play import session_review

    def read_review(**_scope):
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        return {"review": "private-review"}

    monkeypatch.setattr(session_review, "read_review", read_review)
    response = hosted.client.request(
        "GET", f"/api/live/world-play-runs/v2/{uuid4()}/review?world_id=managed",
    )
    assert hosted.records["managed"].owner_subject == OTHER_OWNER
    assert response.status_code == 403, response.text
    assert "private-review" not in response.text


def test_hosted_owner_prepares_exact_saved_plan_for_play(hosted, application_state_dsn, tmp_path, monkeypatch):
    from application_state.content.service import commit_plan
    from apps.live_control_server.services.workspace_document_registry import create_world_owned_plan_v2
    from tests.application_state.play_runtime_helpers import V2_SOURCE_MARKDOWN

    from tests.test_prepared_tables import source

    plan = create_world_owned_plan_v2(tmp_path, world_id="managed", title="Play source")
    commit_plan(plan.document_id, V2_SOURCE_MARKDOWN + "\n\n" + source(), expected_world_id="managed", expected_revision=plan.revision)
    saved = hosted.client.request("GET", f"/api/live/workspace-documents/{plan.document_id}/committed-revision")
    assert saved.status_code == 200, saved.text
    record = saved.json()
    body = {
        "playable_artifact_id": plan.document_id,
        "expected_playable_revision": record["revision_n"],
        "expected_playable_work_revision_id": record["work_revision_id"],
        "expected_playable_content_sha256": record["content_sha256"],
    }
    path = "/api/live/world-play-runs/v2/preparation?world_id=managed"
    assert hosted.client.request("POST", path, json=body, session="other-session").status_code == 403
    assert hosted.client.request("POST", path + "&world_id=managed", json=body).status_code == 403
    assert hosted.client.request("POST", path.replace("managed", "foreign"), json=body).status_code == 403
    result = hosted.client.request("POST", path, json=body)
    assert result.status_code == 200, result.text
    assert {k: result.json()["request"][k] for k in body} == body
    assert result.json()["scenes"]
    assert result.headers["cache-control"] == "no-store"
    from uuid import uuid4

    run_id = str(uuid4())
    base = f"/api/live/world-play-runs/v2/{run_id}"
    run_path = f"{base}?world_id=managed"
    receipt_path = f"{base}/creation?world_id=managed"
    intent = result.json()["request"]
    assert hosted.client.request("PUT", run_path, json=intent, session="other-session").status_code == 403
    assert hosted.client.request("PUT", run_path.replace("managed", "foreign"), json=intent).status_code == 403
    created = hosted.client.request("PUT", run_path, json=intent)
    assert created.status_code == 200, created.text
    receipt = created.json()
    assert receipt["run"]["run_id"] == run_id
    assert receipt["run"]["playable_work_revision_id"] == body["expected_playable_work_revision_id"]
    assert hosted.client.request("PUT", run_path, json=intent).json() == receipt
    assert hosted.client.request("GET", receipt_path).json() == receipt
    assert hosted.client.request("GET", receipt_path, session="other-session").status_code == 403
    assert hosted.client.request("POST", f"{base}/creation:cancel?world_id=managed", json=intent).json() == receipt

    runs = "/api/live/world-play-runs/v2"
    for path in (f"{runs}?world_id=managed", f"{runs}/active?world_id=managed", run_path):
        response = hosted.client.request("GET", path)
        assert response.status_code == 200, response.text
        assert response.headers["cache-control"] == "no-store"
        assert hosted.client.request("GET", path, session="other-session").status_code == 403
        assert hosted.client.request("GET", path + "&world_id=foreign").status_code == 403
    opened = hosted.client.request("GET", run_path).json()
    assert opened["run_id"] == run_id
    assert opened["playable_work_revision_id"] == body["expected_playable_work_revision_id"]
    listed = hosted.client.request("GET", f"{runs}?world_id=managed").json()
    assert [record["run_id"] for record in listed["records"]] == [run_id]
    assert hosted.client.request("GET", f"{runs}?world_id=managed&view=guest-example").status_code == 403
    library = f"{runs}?world_id=managed&view=library"
    response = hosted.client.request("GET", library)
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["items"] == [{
        **{key: opened[key] for key in ("world_id", "run_id", "run_revision", "playable_artifact_id", "created_at")},
        "title": listed["source_titles"][str(plan.document_id)],
    }]
    more = library + f"&before_run_id={run_id}&before_created_at={opened['created_at']}"
    assert hosted.client.request("GET", more).json() == {"items": [], "has_more": False}
    assert hosted.client.request("GET", more, session="other-session").status_code == 403
    assert hosted.client.request("GET", library, session="other-session").status_code == 403
    for extra in ("&world_id=foreign", "&view=library", "&latest_only=true", f"&playable_artifact_id={plan.document_id}"):
        assert hosted.client.request("GET", library + extra).status_code == 403

    from apps.live_control_server.routes import play_runs
    from apps.live_control_server.services import hosted_native_graph_access as access

    selected = f"{runs}?world_id=managed&playable_artifact_id={plan.document_id}"
    chooser = selected + "&view=chooser"
    assert hosted.client.request("GET", chooser).json() == listed
    resume = selected + "&view=resume"
    assert hosted.client.request("GET", resume).json()["run_id"] == run_id
    assert hosted.client.request("GET", resume, session="other-session").status_code == 403
    for target in (library, chooser, resume):
        with monkeypatch.context() as patch:
            read_runs = play_runs.list_world_play_runs

            def revoke_after_read(**kwargs):
                result = read_runs(**kwargs)
                patch.setattr(access.hosted_auth, "hosted_world_access", lambda: {})
                return result

            patch.setattr(play_runs, "list_world_play_runs", revoke_after_read)
            denied = hosted.client.request("GET", target)
            assert denied.status_code == 403
            assert run_id not in denied.text and "Play source" not in denied.text

    assert hosted.client.request("GET", selected).json() == listed
    assert hosted.client.request("GET", selected + "&latest_only=true").json() == listed
    assert hosted.client.request("GET", selected + "&latest_only=true&latest_only=false").status_code == 403
    assert hosted.client.request("GET", run_path + "&latest_only=true").status_code == 403
    absent = hosted.client.request("GET", f"{runs}?world_id=managed&playable_artifact_id={uuid4()}")
    assert absent.json()["records"] == [] and absent.json()["source_titles"] == {}
    assert hosted.client.request("GET", selected, session="other-session").status_code == 403
    assert hosted.client.request("GET", selected + f"&playable_artifact_id={uuid4()}").status_code == 403
    assert hosted.client.request("GET", run_path + f"&playable_artifact_id={plan.document_id}").status_code == 403
    assert hosted.client.request("GET", f"{runs}?world_id=managed&playable_artifact_id=bad").status_code == 422
    active = hosted.client.request("GET", f"{runs}/active?world_id=managed").json()
    assert active["world_id"] == "managed"
    active_path = f"{runs}/active?world_id=managed"
    selection = {"run_id": run_id}
    assert hosted.client.request("PUT", active_path, json=selection, session="other-session").status_code == 403
    assert hosted.client.request("PUT", active_path, json=selection, origin="https://outside.example").status_code == 403
    from application_state.play import service as active_service

    original_owner = hosted.records["managed"]
    lock_active = active_service.repo.lock_active_run

    def transfer_during_selection(*args, **kwargs):
        selection = lock_active(*args, **kwargs)
        hosted.records["managed"] = original_owner.model_copy(update={"owner_subject": OTHER_OWNER})
        return selection

    with monkeypatch.context() as patch:
        patch.setattr(active_service.repo, "lock_active_run", transfer_during_selection)
        denied = hosted.client.request("PUT", active_path, json=selection)
    assert hosted.records["managed"].owner_subject == OTHER_OWNER
    assert denied.status_code == 403, denied.text
    hosted.records["managed"] = original_owner
    assert hosted.client.request("GET", active_path).json()["run_id"] is None
    selected = hosted.client.request("PUT", active_path, json=selection)
    assert selected.status_code == 200, selected.text
    assert selected.json()["run_id"] == run_id
    assert hosted.client.request("GET", active_path).json() == selected.json()


    commit_plan(plan.document_id, V2_SOURCE_MARKDOWN + "\nA newer Plan revision.\n", expected_world_id="managed", expected_revision=record["object_revision"])
    manifest_path = f"{base}/opening?world_id=managed"
    content_path = f"{base}/content?world_id=managed"
    pinned_path = f"/api/live/workspace-documents/{plan.document_id}/committed-revision/{record['revision_n']}"
    for path in (manifest_path, content_path, pinned_path):
        response = hosted.client.request("GET", path)
        assert response.status_code == 200, response.text
        assert response.headers["cache-control"] == "no-store"
        assert hosted.client.request("GET", path, session="other-session").status_code == 403
    review_path = f"{base}/review?world_id=managed"
    review = hosted.client.request("GET", review_path)
    assert review.status_code == 200, review.text
    assert review.headers["cache-control"] == "no-store"
    assert hosted.client.request("GET", review_path, session="other-session").status_code == 403
    assert hosted.client.request("GET", review_path + "&world_id=foreign").status_code == 403
    opening = hosted.client.request("GET", manifest_path).json()
    assert opening["run"] == opened
    manifest = opening["manifest"]
    assert manifest["playable_content_sha256"] == body["expected_playable_content_sha256"]
    pinned = hosted.client.request("GET", pinned_path).json()
    assert pinned["markdown"] == record["markdown"]
    assert pinned["work_revision_id"] == body["expected_playable_work_revision_id"]

    from uuid import UUID

    from application_state.play_scene_edit.service import PlaySceneEditProposalService
    from apps.live_control_server.models.play_scene_edit_proposal import PlaySceneEditProposalRequest
    from apps.live_control_server.services.agent_play_surface_context import resolve_world_play_session_turn_snapshot

    edit = PlaySceneEditProposalRequest(
        run_revision=opened["run_revision"], scene_id=result.json()["scenes"][0]["scene_id"],
        instruction="Clarify what the party sees at the gate.",
        content_basis={
            "edition_revision": 0, "edition_revision_id": None,
            "content_sha256": body["expected_playable_content_sha256"],
        },
    )
    _, context_receipt = resolve_world_play_session_turn_snapshot(
        root=tmp_path, world_id="managed", run_id=run_id,
        run_revision=edit.run_revision, content_basis=edit.content_basis,
    )
    proposal_id = uuid4()
    PlaySceneEditProposalService().reserve(
        world_id="managed", run_id=UUID(run_id), proposal_id=proposal_id,
        request=edit.model_dump(mode="json"), context_receipt=context_receipt,
    )
    proposals = f"{base}/content/proposals"
    listed_proposals = hosted.client.request("GET", proposals + "?world_id=managed")
    assert listed_proposals.status_code == 200, listed_proposals.text
    saved_proposal = hosted.client.request("GET", proposals + f"/{proposal_id}?world_id=managed")
    assert saved_proposal.status_code == 200, saved_proposal.text
    assert saved_proposal.json()["proposal_id"] == str(proposal_id)
    assert saved_proposal.json()["status"] == "pending"
    assert listed_proposals.json()["proposals"] == [saved_proposal.json()]

    assert hosted.client.request("GET", proposals + "?world_id=managed", session="other-session").status_code == 403
    assert hosted.client.request("GET", proposals + f"/{proposal_id}?world_id=managed", session="other-session").status_code == 403

    proposal_path = proposals + f"/{proposal_id}?world_id=managed"
    proposal_body = edit.model_dump(mode="json")
    assert hosted.client.request("POST", proposal_path, json=proposal_body, session="other-session").status_code == 403
    assert hosted.client.request("POST", proposal_path, json=proposal_body, origin=None).status_code == 403
    retry = hosted.client.request("POST", proposal_path, json=proposal_body)
    assert retry.status_code == 200, retry.text
    assert retry.json() == saved_proposal.json()

    from apps.live_control_server import config
    from apps.live_control_server.services import play_scene_edit_proposal
    from tests.test_play_scene_edit_proposal import Generator

    markdown = V2_SOURCE_MARKDOWN + "\n\n" + source()
    start, end = play_scene_edit_proposal.scene_body_range(markdown, edit.scene_id)
    generator = Generator(markdown[start:end] + "\nThe party sees an open gate and a watchful guard.\n")
    monkeypatch.setattr(config, "managed_world_data_root", lambda: tmp_path)
    monkeypatch.setattr(play_scene_edit_proposal.GenerationClient, "from_env", lambda: generator)
    monkeypatch.setattr(play_scene_edit_proposal, "load_dungeonmindbuddy_dotenv", lambda: None)
    monkeypatch.setattr(
        play_scene_edit_proposal, "load_buddy_model_policy",
        lambda **kwargs: {"actions": {"structured_generation": "writer"}, "models": {"writer": "test-model"}},
    )
    fresh_path = proposals + f"/{uuid4()}?world_id=managed"
    assert hosted.client.request("POST", fresh_path, json=proposal_body, origin=None).status_code == 403
    assert hosted.client.request("POST", fresh_path, json=proposal_body, session="other-session").status_code == 403
    assert generator.calls == []
    generated = hosted.client.request("POST", fresh_path, json=proposal_body)
    assert generated.status_code == 200, generated.text
    assert generated.json()["status"] == "ready", generated.text
    assert hosted.client.request("POST", fresh_path, json=proposal_body).json() == generated.json()
    assert len(generator.calls) == 1
    assert hosted.client.request("GET", fresh_path).json() == generated.json()

    original_owner = hosted.records["managed"]
    original_reserve = PlaySceneEditProposalService.reserve

    def revoke_during_reservation(*args, **kwargs):
        hosted.records["managed"] = original_owner.model_copy(update={"owner_subject": OTHER_OWNER})
        return original_reserve(*args, **kwargs)

    denied_id = uuid4()
    with monkeypatch.context() as patch:
        patch.setattr(PlaySceneEditProposalService, "reserve", revoke_during_reservation)
        denied = hosted.client.request(
            "POST", proposals + f"/{denied_id}?world_id=managed", json=proposal_body,
        )
    assert hosted.records["managed"].owner_subject == OTHER_OWNER
    assert denied.status_code == 403, denied.text
    assert len(generator.calls) == 1
    hosted.records["managed"] = original_owner
    assert hosted.client.request("GET", proposals + f"/{denied_id}?world_id=managed").status_code == 404

    original_get = PlaySceneEditProposalService.get

    def revoke_during_replay(store, **scope):
        record = original_get(store, **scope)
        hosted.records["managed"] = original_owner.model_copy(update={"owner_subject": OTHER_OWNER})
        return record

    with monkeypatch.context() as patch:
        patch.setattr(PlaySceneEditProposalService, "get", revoke_during_replay)
        denied = hosted.client.request("POST", fresh_path, json=proposal_body)
    assert hosted.records["managed"].owner_subject == OTHER_OWNER
    assert denied.status_code == 403, denied.text
    assert proposal_body["instruction"] not in denied.text
    hosted.records["managed"] = original_owner

    tables_path = f"{base}/prepared-tables?world_id=managed"
    table_response = hosted.client.request("GET", tables_path)
    assert table_response.status_code == 200, table_response.text
    inventory = table_response.json()
    table = inventory["tables"][0]
    assert table["title"] == "Weather"
    assert hosted.client.request("GET", tables_path, session="other-session").status_code == 403
    roll_path = f"{base}/prepared-tables/commands/{uuid4()}?world_id=managed"
    roll = {
        "expected_run_revision": inventory["run"]["run_revision"],
        **inventory["source"],
        "table_id": table["table_id"],
        "table_sha256": table["table_sha256"],
        "physical_value": 2,
    }
    assert hosted.client.request("PUT", roll_path, json=roll, session="other-session").status_code == 403
    recorded = hosted.client.request("PUT", roll_path, json=roll)
    assert recorded.status_code == 200, recorded.text
    assert recorded.json()["receipt"]["outcome"] == "Dry"
    command_path = f"{base}/content/commands/{uuid4()}?world_id=managed"
    assert hosted.client.request("GET", command_path, session="other-session").status_code == 403
    missing_command = hosted.client.request("GET", command_path)
    assert missing_command.status_code == 404, missing_command.text
    assert hosted.client.request("PUT", roll_path, json=roll).json()["receipt"] == recorded.json()["receipt"]

    receipt_path = f"{base}/prepared-tables/receipts?world_id=managed"
    response = hosted.client.request("GET", receipt_path + "&limit=1")
    assert response.status_code == 200, response.text
    assert response.json() == {"receipts": [recorded.json()["receipt"]], "next_before": None}
    assert hosted.client.request("GET", receipt_path + "&before=1").json()["receipts"] == []
    assert hosted.client.request("GET", receipt_path, session="other-session").status_code == 403
    assert hosted.client.request("GET", receipt_path + "&limit=1&limit=2").status_code == 403
    missing = receipt_path.replace(str(run_id), str(uuid4()))
    assert missing != receipt_path
    assert hosted.client.request("GET", missing).status_code == 404


    session_path = f"/api/live/world-workspace/sessions/{run_id}"
    preview_path = f"{session_path}/deletion?world_id=managed"
    assert hosted.client.request("GET", preview_path, session="other-session").status_code == 403
    assert hosted.client.request("POST", f"{session_path}/delete?world_id=managed", json={"confirmation": "0" * 64}, session="other-session").status_code == 403
    assert hosted.client.request("GET", preview_path).status_code == 409  # immutable roll receipt
    before = hosted.client.request("GET", content_path).json()
    lifecycle = {
        "expected_revision": before["observed_run_revision"],
        "expected_content_revision": before["edition_revision"],
    }
    denied = hosted.client.request("POST", f"{session_path}/trash?world_id=managed", json=lifecycle, session="other-session")
    assert denied.status_code == 403
    from application_state.play import lifecycle as play_lifecycle

    owner = hosted.records["managed"]
    read_content_revision = play_lifecycle.current_world_play_revision

    def transfer_after_lock(*args, **kwargs):
        revision = read_content_revision(*args, **kwargs)
        hosted.records["managed"] = owner.model_copy(update={"owner_subject": OTHER_OWNER})
        return revision

    with monkeypatch.context() as patch:
        patch.setattr(play_lifecycle, "current_world_play_revision", transfer_after_lock)
        denied = hosted.client.request("POST", f"{session_path}/trash?world_id=managed", json=lifecycle)
    assert denied.status_code == 403, denied.text
    hosted.records["managed"] = owner
    moved = hosted.client.request("POST", f"{session_path}/trash?world_id=managed", json=lifecycle)
    assert moved.status_code == 200, moved.text
    assert moved.json()["status"] == "trashed"
    restore = {**lifecycle, "expected_revision": moved.json()["revision"]}
    restored = hosted.client.request("POST", f"{session_path}/restore?world_id=managed", json=restore)
    assert restored.status_code == 200, restored.text
    assert restored.json()["status"] == "active"
    assert hosted.client.request("GET", content_path).json()["markdown"] == before["markdown"]

    evidence_path = "/api/live/world-session-evidence?world_id=managed"
    revision_path = f"/api/live/world-session-evidence/{run_id}/revisions/1?world_id=managed"
    from apps.live_control_server.services.play_run_edition import read_content

    content = read_content(run_id=run_id, world_id="managed")
    basis = {
        "expected_run_revision": content.observed_run_revision,
        "expected_content_sha256": content.content_sha256,
    }
    end_path = f"{base}/review/commands/{uuid4()}?world_id=managed"
    reflections = "The party returned safely after scouting the gate."
    end = {**basis, "action": "end", "expected_revision": 0, "final_thoughts": reflections}
    assert hosted.client.request("PUT", end_path, json=end, origin=None).status_code == 403
    assert hosted.client.request("PUT", end_path, json=end, session="other-session").status_code == 403
    from application_state.play import session_review

    original_owner = hosted.records["managed"]
    lock_review = session_review._locked_state

    def revoke_review_access(*args, **kwargs):
        state = lock_review(*args, **kwargs)
        hosted.records["managed"] = original_owner.model_copy(update={"owner_subject": OTHER_OWNER})
        return state

    with monkeypatch.context() as patch:
        patch.setattr(session_review, "_locked_state", revoke_review_access)
        denied = hosted.client.request("PUT", end_path, json=end)
    assert hosted.records["managed"].owner_subject == OTHER_OWNER
    assert denied.status_code == 403, denied.text
    hosted.records["managed"] = original_owner
    review_path = f"{base}/review?world_id=managed"
    assert hosted.client.request("GET", review_path).json()["review"] is None
    ended = hosted.client.request("PUT", end_path, json=end)
    assert ended.status_code == 200, ended.text
    assert hosted.client.request("PUT", end_path, json=end).json() == ended.json()
    with monkeypatch.context() as patch:
        patch.setattr(session_review, "_locked_state", revoke_review_access)
        denied = hosted.client.request("PUT", end_path, json=end)
    assert denied.status_code == 403, denied.text
    assert reflections not in denied.text
    hosted.records["managed"] = original_owner

    indexed = hosted.client.request("GET", evidence_path)
    assert indexed.status_code == 200, indexed.text
    assert [item["run_id"] for item in indexed.json()["sessions"]] == [run_id]
    saved = hosted.client.request("GET", revision_path)
    assert saved.status_code == 200, saved.text
    assert saved.headers["cache-control"] == "no-store"
    packet = saved.json()
    assert (packet["world_id"], packet["run_id"], packet["review_revision"]) == ("managed", run_id, 1)
    assert [(item["kind"], item["text"]) for item in packet["sources"]] == [
        ("closing_reflections", reflections),
    ]
    denied = hosted.client.request("GET", revision_path, session="other-session")
    assert denied.status_code == 403
    assert reflections not in denied.text

    from application_state.play import service as play_service

    owner = hosted.records["managed"]
    progress_path = f"{base}/progress?world_id=managed"
    current = hosted.client.request("GET", run_path).json()
    progress = {
        **current["progress"],
        "notes_by_element_id": {edit.scene_id: "Private Play note"},
    }
    progress_request = {"expected_run_revision": current["run_revision"], "progress": progress}
    lock_run = play_service.repo.lock_run

    def transfer_after_lock(*args, **kwargs):
        record = lock_run(*args, **kwargs)
        hosted.records["managed"] = owner.model_copy(update={"owner_subject": OTHER_OWNER})
        return record

    with monkeypatch.context() as patch:
        patch.setattr(play_service.repo, "lock_run", transfer_after_lock)
        denied = hosted.client.request("PUT", progress_path, json=progress_request)
    assert hosted.records["managed"].owner_subject == OTHER_OWNER
    assert denied.status_code == 403, denied.text
    hosted.records["managed"] = owner
    assert hosted.client.request("GET", run_path).json()["progress"] == current["progress"]

    saved_progress = hosted.client.request("PUT", progress_path, json=progress_request)
    assert saved_progress.status_code == 200, saved_progress.text
    assert saved_progress.json()["progress"] == progress
    assert hosted.client.request("PUT", progress_path, json=progress_request).json() == saved_progress.json()
    with monkeypatch.context() as patch:
        patch.setattr(play_service.repo, "lock_run", transfer_after_lock)
        denied = hosted.client.request("PUT", progress_path, json=progress_request)
    assert denied.status_code == 403, denied.text
    assert "Private Play note" not in denied.text
    hosted.records["managed"] = owner

    from application_state.play import session_evidence

    owner = hosted.records["managed"]

    def transfer_after_read(read):
        def lookup(**kwargs):
            result = read(**kwargs)
            hosted.records["managed"] = owner.model_copy(update={"owner_subject": OTHER_OWNER})
            return result
        return lookup

    for path, name in ((evidence_path, "recent_session_evidence_index"), (revision_path, "read_session_evidence")):
        hosted.records["managed"] = owner
        with pytest.MonkeyPatch.context() as transfer:
            transfer.setattr(session_evidence, name, transfer_after_read(getattr(session_evidence, name)))
            denied = hosted.client.request("GET", path)
        assert denied.status_code == 403, denied.text
        assert reflections not in denied.text


    hosted.records["managed"] = owner
    save_path = f"{base}/review/commands/{uuid4()}?world_id=managed"
    save = {**basis, "action": "save", "expected_revision": 1, "draft_markdown": "# Session notes"}
    saved = hosted.client.request("PUT", save_path, json=save)
    assert saved.status_code == 200, saved.text
    assert saved.json()["draft_markdown"] == save["draft_markdown"]

    reopen_path = f"{base}/review/commands/{uuid4()}?world_id=managed"
    reopen = {**basis, "action": "reopen", "expected_revision": 2}
    reopened = hosted.client.request("PUT", reopen_path, json=reopen)
    assert reopened.status_code == 200, reopened.text
    assert reopened.json()["status"] == "playing"
    assert reopened.json()["draft_markdown"] == save["draft_markdown"]


    content = read_content(run_id=run_id, world_id="managed")
    from tests.integration.test_build_images_postgres import saved_image

    artwork = saved_image(access.hosted_world_media_owner("managed"))
    foreign_artwork = saved_image(access.hosted_world_media_owner("foreign"))
    edition_path = f"{base}/content/commands/{uuid4()}?world_id=managed"
    edition = {
        "schema_version": "dmb_world_play_run_content_commit_v1",
        "expected_origin": content.origin.model_dump(mode="json"),
        "expected_edition_revision": content.edition_revision,
        "expected_content_sha256": content.content_sha256,
        "markdown": content.markdown + f"\n\n![Gate](dmb-media:{artwork['asset_id']})\n",
    }
    assert hosted.client.request("PUT", edition_path, json=edition, session="other-session").status_code == 403
    assert hosted.client.request("PUT", edition_path, json=edition, origin=None).status_code == 403
    foreign_edition = {
        **edition,
        "markdown": edition["markdown"].replace(str(artwork["asset_id"]), str(foreign_artwork["asset_id"])),
    }
    denied = hosted.client.request("PUT", edition_path, json=foreign_edition)
    assert denied.status_code == 422, denied.text
    from application_state.play import edition_service

    locked_state = edition_service._locked_state

    def revoke_during_edition_read(*args, **kwargs):
        state = locked_state(*args, **kwargs)
        hosted.records["managed"] = owner.model_copy(update={"owner_subject": OTHER_OWNER})
        return state

    with monkeypatch.context() as patch:
        patch.setattr(edition_service, "_locked_state", revoke_during_edition_read)
        denied = hosted.client.request("PUT", edition_path, json=edition)
    assert hosted.records["managed"].owner_subject == OTHER_OWNER
    assert denied.status_code == 403, denied.text
    hosted.records["managed"] = owner
    assert hosted.client.request("GET", content_path).json()["markdown"] == content.markdown
    committed_edition = hosted.client.request("PUT", edition_path, json=edition)
    assert committed_edition.status_code == 200, committed_edition.text
    assert hosted.client.request("PUT", edition_path, json=edition).json() == committed_edition.json()
    with monkeypatch.context() as patch:
        patch.setattr(edition_service, "_locked_state", revoke_during_edition_read)
        denied = hosted.client.request("PUT", edition_path, json=edition)
    assert denied.status_code == 403, denied.text
    assert str(artwork["asset_id"]) not in denied.text
    hosted.records["managed"] = owner
    reopened_edition = hosted.client.request("GET", content_path)
    assert reopened_edition.status_code == 200, reopened_edition.text
    assert reopened_edition.json()["markdown"] == edition["markdown"]
    revision = reopened_edition.json()["edition_revision"]
    revision_response = hosted.client.request("GET", f"{base}/content/revisions/{revision}?world_id=managed")
    assert revision_response.status_code == 200, revision_response.text
    assert revision_response.json()["markdown"] == edition["markdown"]
    command_response = hosted.client.request("GET", edition_path)
    assert command_response.status_code == 200, command_response.text
    assert command_response.json() == committed_edition.json()



def test_hosted_statblock_picker_reads_only_owned_world(hosted, application_state_dsn, tmp_path, monkeypatch):
    from apps.live_control_server.models.threat_draft import CreateWorldThreatDraftRequest
    from apps.live_control_server.routes import threat_drafts, world_mechanics_associations
    from apps.live_control_server.services.threat_draft_store import create_threat_draft

    monkeypatch.setattr(threat_drafts, "statblock_data_root", lambda _root: tmp_path)
    monkeypatch.setattr(world_mechanics_associations, "resolve_managed_world_binding", lambda _world: None)
    for world_id in ("managed", "foreign"):
        create_threat_draft(tmp_path, CreateWorldThreatDraftRequest(
            scope_mode="world", world_id=world_id, campaign_id=None,
            name=f"{world_id} creature", description="An authored creature.",
            threat_kind="creature", created_by="gm",
            generation_intent={"ruleset": {"system": "dnd5e", "edition": "2024"}},
            graph_context_snapshot={"graph_revision_id": None},
        ))
    drafts = "/api/live/threat-drafts?world_id=managed&limit=100&offset=0"
    associations = "/api/live/world-mechanics/associations?world_id=managed"
    picker = "/api/live/threat-drafts?world_id=managed&view=picker"
    revisions = associations + "&view=picker"
    for path in (drafts, associations, picker, revisions):
        result = hosted.client.request("GET", path)
        assert result.status_code == 200, result.text
        assert result.headers["cache-control"] == "no-store"
        assert hosted.client.request("GET", path, session="other-session").status_code == 403
        assert hosted.client.request("GET", path + "&world_id=foreign").status_code == 403
    for path in (drafts, picker):
        assert [row["world_id"] for row in hosted.client.request("GET", path).json()["drafts"]] == ["managed"]
    for extra in ("&offset=0", "&limit=100", "&view=picker", "&campaign_id=foreign"):
        assert hosted.client.request("GET", picker + extra).status_code == 403
        assert hosted.client.request("GET", revisions + extra).status_code == 403

    from apps.live_control_server.services import hosted_native_graph_access as access

    def revoke_after_scan(*args, patch=monkeypatch):
        patch.setattr(access.hosted_auth, "hosted_world_access", lambda: {})
        return [{"name": "must not escape"}]

    with monkeypatch.context() as patch:
        patch.setattr(world_mechanics_associations, "list_associations", lambda world: revoke_after_scan(patch=patch))
        assert hosted.client.request("GET", revisions).status_code == 403

    monkeypatch.setattr(threat_drafts, "world_picker_drafts", revoke_after_scan)
    denied = hosted.client.request("GET", picker)
    assert denied.status_code == 403, denied.text
    assert "must not escape" not in denied.text


@pytest.mark.parametrize("owned_copy", [False, True])
def test_hosted_exact_statblock_read_authorizes_world_and_preserves_portrait(hosted, monkeypatch, owned_copy):
    from uuid import UUID

    from application_state.config import APPLICATION_STATE_DSN_ENV
    from application_state.mechanics_revisions import pdf_portraits, purge
    from application_state.mechanics_revisions.types import PDF_REVIEW_PROVENANCE
    from apps.live_control_server.routes import agent, statblock_candidates
    from apps.live_control_server.services.hosted_native_graph_access import require_build_pdf_access

    draft = "12345678-1234-1234-1234-123456789abc"
    revision = "rev_exact"
    review = "87654321-1234-1234-1234-123456789abc"
    regions = [{"page": 2}]
    calls = []

    def read_exact(_root, **selectors):
        calls.append(selectors)
        return {"resource": {"statblock_id": "sb_owned", "provenance": {"accepted_through": {PDF_REVIEW_PROVENANCE: {
            "world_id": "managed", "review_id": review, "regions": regions,
        }}}}}

    def read_review(world_id, review_id, request):
        assert not owned_copy, "Owned portrait fell back to reading the source review"
        require_build_pdf_access(request, world_id)
        assert str(review_id) == review
        return {"regions": regions, "artwork": {"jpeg_base64": "portrait"}}

    def read_owned(**scope):
        assert scope == {"statblock_id": "sb_owned", "world_id": "managed",
                         "draft_id": UUID(draft), "review_id": UUID(review)}
        return b"owned portrait" if owned_copy else None

    monkeypatch.setenv(APPLICATION_STATE_DSN_ENV, "fixture-only")
    monkeypatch.setattr(pdf_portraits, "read", read_owned)
    monkeypatch.setattr(purge, "find_receipt", lambda **_: None)
    monkeypatch.setattr(statblock_candidates, "statblock_data_root", lambda root: root)
    monkeypatch.setattr(statblock_candidates.saved_versions, "open_version", read_exact)
    monkeypatch.setattr(agent, "get_pdf_statblock_review", read_review)
    path = f"/api/live/threat-drafts/{draft}/mechanics-revisions/{revision}?world_id=managed"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "&world_id=foreign").status_code == 403
    assert hosted.client.request("GET", path + "&other=selector").status_code == 403
    assert calls == []
    response = hosted.client.request("GET", path)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["pdf_portrait"] == ("b3duZWQgcG9ydHJhaXQ=" if owned_copy else "portrait")
    assert calls == [{"world_id": "managed", "draft_id": draft, "revision_id": revision}]


@pytest.mark.parametrize("exact", [False, True])
def test_hosted_statblock_read_rechecks_deletion_after_loading(hosted, monkeypatch, exact):
    from application_state.config import APPLICATION_STATE_DSN_ENV
    from application_state.mechanics_revisions import purge
    from apps.live_control_server.routes import statblock_candidates

    target = "/rev_exact" if exact else ""
    path = f"/api/live/threat-drafts/{uuid4()}/mechanics-revisions{target}?world_id=managed"
    receipt = None
    def read(*_args, **_kwargs):
        nonlocal receipt
        receipt = (object(), True)
        return {"resource": {"definition": "must not escape"}}

    monkeypatch.setenv(APPLICATION_STATE_DSN_ENV, "fixture-only")
    monkeypatch.setattr(purge, "find_receipt", lambda **_: receipt)
    monkeypatch.setattr(statblock_candidates.saved_versions, "open_version" if exact else "list_versions", read)
    response = hosted.client.request("GET", path)
    assert response.status_code == 410, response.text
    assert "must not escape" not in response.text


def test_hosted_ingest_lists_and_reopens_saved_source_in_owned_world(hosted, monkeypatch):
    from uuid import UUID
    from apps.live_control_server.models.saved_recap_runs import (
        SavedRecapRun, SavedRecapRunsResponse, SavedRecapSourceResponse,
    )
    from apps.live_control_server.services import ingest_run_catalog

    source = UUID("12345678-1234-1234-1234-123456789abc")
    scope = {"managed_world_id": "managed", "native_world_id": "world:managed", "binding_version": 1}
    run = SavedRecapRun(
        run_id="recap-run", run_revision=2, run_status="reviewable", source_artifact_id="recap",
        campaign_id="campaign", session_id=None, profile_id=None, created_at=None, updated_at=None,
        source_revision_id=source, source_sha256="a" * 64,
    )
    calls = []

    def list_runs(*, root, **selectors):
        calls.append(selectors)
        return SavedRecapRunsResponse(**scope, runs=[run])

    def read_source(*, root, **selectors):
        calls.append(selectors)
        return SavedRecapSourceResponse(**scope, run=run, source_prose="Frozen recap.")

    monkeypatch.setattr(ingest_run_catalog, "list_saved_recap_runs", list_runs)
    monkeypatch.setattr(ingest_run_catalog, "read_saved_recap_source", read_source)
    base = "/api/live/graph-preview/extraction-runs"
    catalog = f"{base}?managed_world_id=managed&campaign_id=campaign"
    inspection = (
        f"{base}/{run.run_id}/recap-inspection?managed_world_id=managed"
        f"&expected_run_revision=2&source_revision_id={source}"
    )
    for path in (catalog, inspection):
        assert hosted.client.request("GET", path, session="other-session").status_code == 403
        assert hosted.client.request("GET", path + "&unexpected=1").status_code == 403
        assert hosted.client.request("GET", path + "&managed_world_id=managed").status_code == 403
    assert calls == []
    response = hosted.client.request("GET", catalog)
    assert response.status_code == 200, response.text
    assert response.json()["runs"][0]["sourceRevisionId"] == str(source)
    response = hosted.client.request("GET", inspection)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["sourceProse"] == "Frozen recap."
    assert calls == [
        {"managed_world_id": "managed", "campaign_id": "campaign"},
        {"managed_world_id": "managed", "run_id": run.run_id,
         "expected_run_revision": 2, "source_revision_id": source},
    ]


def test_hosted_ingest_candidate_projection_is_owned_and_exact(hosted, monkeypatch):
    from apps.live_control_server.services import exact_run_candidate_projection

    calls = []

    def read_candidate(_root, run_id, world_id):
        calls.append((run_id, world_id))
        return SavedCandidate()

    class SavedCandidate:
        def model_dump(self, *, mode, by_alias):
            return {"runId": "recap-run", "managedWorldId": "managed"}

    monkeypatch.setattr(exact_run_candidate_projection, "build_exact_run_candidate_projection", read_candidate)
    path = "/api/live/graph-preview/extraction-runs/recap-run/candidate-projection?managed_world_id=managed"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "&campaign_id=foreign").status_code == 403
    assert hosted.client.request("GET", path + "&managed_world_id=foreign").status_code == 403
    assert calls == []
    result = hosted.client.request("GET", path)
    assert result.status_code == 200, result.text
    assert result.headers["cache-control"] == "no-store"
    assert result.json() == {"runId": "recap-run", "managedWorldId": "managed"}
    assert calls == [("recap-run", "managed")]

    def transfer_while_serializing(self, *, mode, by_alias):
        world = hosted.records["managed"]
        hosted.records["managed"] = world.model_copy(update={"owner_subject": OTHER_OWNER})
        return {"sourceProse": "Synthetic text withheld after transfer."}

    monkeypatch.setattr(SavedCandidate, "model_dump", transfer_while_serializing)
    revoked = hosted.client.request("GET", path)
    assert revoked.status_code == 403, revoked.text
    assert "sourceProse" not in revoked.json()


def test_hosted_combat_lists_and_reopens_only_owned_encounters(hosted, application_state_dsn, monkeypatch):
    from application_state.combat_encounters.service import create_encounter
    from application_state.combat_encounters.types import CreateCombatEncounterRequest
    from apps.live_control_server.routes import combat_encounters

    monkeypatch.setattr(combat_encounters, "_verified_world", lambda world_id: world_id)
    owned = create_encounter(world_id="managed", request=CreateCombatEncounterRequest(title="Owned encounter"))
    foreign = create_encounter(world_id="foreign", request=CreateCombatEncounterRequest(title="Foreign encounter"))
    base = "/api/live/combat/encounters"
    catalog = f"{base}?world_id=managed"
    detail = f"{base}/{owned.encounter_id}?world_id=managed"
    picker = f"{base}/picker?world_id=managed"
    for path in (catalog, detail, picker):
        assert hosted.client.request("GET", path, session="other-session").status_code == 403
        assert hosted.client.request("GET", path + "&world_id=foreign").status_code == 403
    result = hosted.client.request("GET", catalog)
    assert result.status_code == 200, result.text
    assert result.json() == [owned.model_dump(mode="json", by_alias=True)]
    result = hosted.client.request("GET", picker)
    assert result.status_code == 200, result.text
    assert result.headers["cache-control"] == "no-store"
    assert result.json() == [{
        "encounter_id": str(owned.encounter_id),
        "world_id": "managed",
        "revision": owned.revision,
        "draft": {"title": "Owned encounter"},
    }]
    result = hosted.client.request("GET", detail)
    assert result.status_code == 200, result.text
    assert result.headers["cache-control"] == "no-store"
    assert result.json() == owned.model_dump(mode="json", by_alias=True)
    assert hosted.client.request("GET", f"{base}/{foreign.encounter_id}?world_id=managed").status_code == 404
    assert hosted.client.request("POST", catalog, origin=None, json={"title": "Denied"}).status_code == 403


def test_hosted_combat_create_save_and_reload_require_owned_world_and_origin(
    hosted, application_state_dsn, monkeypatch,
):
    from application_state.combat_encounters.service import create_encounter
    from application_state.combat_encounters.types import CreateCombatEncounterRequest
    from apps.live_control_server.routes import combat_encounters

    monkeypatch.setattr(combat_encounters, "_verified_world", lambda world_id: world_id)
    base = "/api/live/combat/encounters"
    catalog = f"{base}?world_id=managed"
    create = {"title": "Hosted rehearsal"}
    assert hosted.client.request("POST", catalog, origin=None, json=create).status_code == 403
    assert hosted.client.request("POST", catalog, session="other-session", json=create).status_code == 403
    assert hosted.client.request("GET", catalog).json() == []
    result = hosted.client.request("POST", catalog, json=create)
    assert result.status_code == 200, result.text
    created = result.json()
    detail = f"{base}/{created['encounter_id']}?world_id=managed"
    save = {"expected_revision": 1, "draft": {**created["draft"], "title": "Saved rehearsal"}}
    assert hosted.client.request("PUT", detail, origin=None, json=save).status_code == 403
    foreign = create_encounter(world_id="foreign", request=CreateCombatEncounterRequest(title="Foreign"))
    assert hosted.client.request("PUT", f"{base}/{foreign.encounter_id}?world_id=managed", json=save).status_code == 404
    result = hosted.client.request("PUT", detail, json=save)
    assert result.status_code == 200, result.text
    assert result.json()["revision"] == 2
    assert result.json()["draft"]["title"] == "Saved rehearsal"
    assert hosted.client.request("GET", detail).json() == result.json()
    assert hosted.client.request("PUT", detail, json=save).status_code == 409


def test_hosted_combat_saved_revision_selection_and_preview(hosted, monkeypatch):
    from apps.live_control_server.routes import combat_encounters, statblock_candidates
    from application_state.errors import ApplicationStateConflictError

    draft = "12345678-1234-1234-1234-123456789abc"
    history = f"/api/live/threat-drafts/{draft}/mechanics-revisions?world_id=managed&offset=0"
    preview = "/api/live/combat/encounters/saved-mechanics/preview?world_id=managed"
    locator = {
        "provider": "dungeonmind", "contract": "dungeonmind.dungeonbuddy-statblocks",
        "contract_version": "1.0.0", "statblock_id": "sb_example", "revision_id": "rev_example",
        "definition_digest": "sha256:" + "a" * 64,
    }
    body = {"draft_id": draft, "locator": locator}
    calls = []

    def list_versions(_root, **selectors):
        calls.append(selectors)
        return {"original": locator, "operations": []}

    def read_preview(*, world_id, draft_id, locator):
        calls.append((world_id, str(draft_id), locator.revision_id))
        raise ApplicationStateConflictError("No exact proof for that revision")

    monkeypatch.setattr(statblock_candidates, "statblock_data_root", lambda root: root)
    monkeypatch.setattr(statblock_candidates.saved_versions, "list_versions", list_versions)
    monkeypatch.setattr(combat_encounters, "_verified_world", lambda world_id: world_id)
    monkeypatch.setattr(combat_encounters.combat_mechanics, "preview_saved_override", read_preview)
    assert hosted.client.request("GET", history, session="other-session").status_code == 403
    assert hosted.client.request("GET", history + "&offset=1").status_code == 403
    assert hosted.client.request("POST", preview, origin=None, json=body).status_code == 403
    assert hosted.client.request("POST", preview, session="other-session", json=body).status_code == 403
    assert calls == []
    listed = hosted.client.request("GET", history)
    assert listed.status_code == 200, listed.text
    assert listed.headers["cache-control"] == "no-store"
    assert listed.json()["original"] == locator
    refused = hosted.client.request("POST", preview, json=body)
    assert refused.status_code == 409, refused.text
    assert calls == [
        {"world_id": "managed", "draft_id": draft, "limit": 50, "offset": 0},
        ("managed", draft, "rev_example"),
    ]


def test_hosted_combat_adoption_applies_and_reopens_exact_receipt(
    adoption_case, hosted, monkeypatch,
):
    p = adoption_case
    hosted.records["elderwyld"] = _record("elderwyld", OWNER, p.binding.native_world_id)
    monkeypatch.setenv(HOSTED_WORLD_ACCESS_ENV, json.dumps({"elderwyld": [OWNER, OTHER_OWNER]}))
    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(p.root))
    history = p.adopt_url
    operation = p.intent["operation_id"]
    inspect = history.replace("mechanics-adoptions?", f"mechanics-adoptions/{operation}?")
    assert hosted.client.request("POST", history, origin=None, json=p.intent).status_code == 403
    assert hosted.client.request("POST", history, session="other-session", json=p.intent).status_code == 403
    assert hosted.client.request("GET", history).json()["receipts"] == []
    result = hosted.client.request("POST", history, json=p.intent)
    assert result.status_code == 200, result.text
    outcome = result.json()
    assert outcome["receipt"]["operation_id"] == operation
    assert outcome["receipt"]["committed_revision"] == 3
    assert outcome["encounter"]["draft"]["entities"][0]["mechanics_snapshot"]["locator"] == p.locator
    assert hosted.client.request("GET", p.encounter_url).json() == outcome["encounter"]
    assert hosted.client.request("GET", inspect, session="other-session").status_code == 403
    assert hosted.client.request("GET", inspect).json() == outcome
    assert hosted.client.request("GET", history).json()["receipts"] == [outcome["receipt"]]
    assert hosted.client.request("GET", history + f"&before_operation_id={operation}").json()["receipts"] == []
    assert hosted.client.request("POST", p.cancel_url, json=p.intent).json() == outcome


@pytest.mark.parametrize("preview_kind", ["accepted-mechanics", "world-mechanics"])
def test_hosted_combat_adds_actor_from_exact_preview(combat, hosted, monkeypatch, preview_kind):
    from apps.live_control_server.routes import combat_encounters
    from tests.test_combat_direct_mechanics import body as direct_body
    from tests.test_combat_exact_world_mechanics import body as linked_body

    p = combat
    record = _record("elderwyld", OWNER, p.binding.native_world_id)
    hosted.records["elderwyld"] = record.model_copy(update={
        "native_graph_binding": record.native_graph_binding.model_copy(
            update={"binding_version": p.binding.binding_version},
        ),
    })
    monkeypatch.setenv(HOSTED_WORLD_ACCESS_ENV, json.dumps({"elderwyld": [OWNER, OTHER_OWNER]}))
    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(p.root))
    monkeypatch.setattr(combat_encounters, "_verified_world", lambda world_id: world_id)
    path = f"/api/live/combat/encounters/{preview_kind}/preview?world_id=elderwyld"
    if preview_kind == "accepted-mechanics":
        selection = {"draft_id": p.draft.draft_id, "draft_version": p.draft.version}
        build_save = direct_body
    else:
        selection = p.selection
        build_save = linked_body
    assert hosted.client.request("POST", path, origin=None, json=selection).status_code == 403
    assert hosted.client.request("POST", path, session="other-session", json=selection).status_code == 403
    assert hosted.client.request("POST", path + "&world_id=foreign", json=selection).status_code == 403
    result = hosted.client.request("POST", path, json=selection)
    assert result.status_code == 200, result.text
    assert result.headers["cache-control"] == "no-store"
    snapshot = result.json()
    assert snapshot["locator"]["revision_id"] == p.revision.revision_id
    saved = hosted.client.request("PUT", p.url, json=build_save(p, snapshot, count=1))
    assert saved.status_code == 200, saved.text
    assert saved.json()["draft"]["entities"][0]["mechanics_snapshot"] == snapshot
    assert hosted.client.request("GET", p.url).json() == saved.json()


def test_hosted_conversation_starts_and_reopens_in_exact_world(hosted, application_state_dsn, monkeypatch):
    from apps.live_control_server.routes import agent, conversation_library

    monkeypatch.setattr(agent, "_verified_world_id", lambda world_id: world_id)
    monkeypatch.setattr(conversation_library, "_verified_world_id", lambda world_id, **_: world_id)
    base = "/api/live/agent/worlds/managed/conversation"
    command = str(uuid4())
    body = {
        "command_id": command, "expected_pointer_revision": 0,
        "expected_active_conversation_id": None,
    }
    assert hosted.client.request("GET", base, session=None).status_code == 401
    assert hosted.client.request("GET", base, session="other-session").status_code == 403
    assert hosted.client.request("POST", base + "/new", origin=None, json=body).status_code == 403
    assert hosted.client.request("POST", base + "/new", session="other-session", json=body).status_code == 403
    response = hosted.client.request("POST", base + "/new", json=body)
    assert response.status_code == 200, response.text
    created = response.json()
    attempt_path = f"{base}s/{created['conversation_id']}/turns/{uuid4()}/retry-attempts?limit=50"
    missing = hosted.client.request("GET", attempt_path)
    assert missing.status_code == 404, missing.text
    denied = hosted.client.request("GET", attempt_path, session="other-session")
    assert denied.status_code == 403, denied.text
    retry_context = f"{base}s/{created['conversation_id']}/retry-context"
    retry_query = f"?turn_ids={uuid4()}"
    assert hosted.client.request("GET", retry_context + retry_query, session="other-session").status_code == 403
    missing_turn = hosted.client.request("GET", retry_context + retry_query)
    assert missing_turn.status_code == 404, missing_turn.text
    assert missing_turn.headers["cache-control"] == "no-store"
    assert created["world_id"] == "managed"
    assert created["conversation_id"] == created["active_conversation_id"]
    reopened = hosted.client.request("GET", base)
    assert reopened.status_code == 200, reopened.text
    assert reopened.headers["cache-control"] == "no-store"
    assert reopened.json()["conversation_id"] == created["conversation_id"]
    status = hosted.client.request("GET", base + f"/commands/{command}?expected_pointer_revision=0&expected_active_conversation_id=null")
    assert status.status_code == 200, status.text
    for path in (base + "s", base + "s/active/messages", base + f"s/{created['conversation_id']}/messages"):
        response = hosted.client.request("GET", path)
        assert response.status_code == 200, response.text
        assert response.headers["cache-control"] == "no-store"
        assert hosted.client.request("GET", path, session="other-session").status_code == 403


def test_hosted_conversation_delete_checks_world_and_current_owner(
    hosted, application_state_dsn, monkeypatch,
):
    from apps.live_control_server.routes import agent, conversation_library
    from application_state.agent_conversation import repository

    monkeypatch.setattr(agent, "_verified_world_id", lambda world: world)
    monkeypatch.setattr(conversation_library, "_verified_world_id", lambda world: world)
    base = "/api/live/agent/worlds/managed/conversation"
    created = hosted.client.request("POST", f"{base}/new", json={
        "command_id": str(uuid4()), "expected_pointer_revision": 0,
        "expected_active_conversation_id": None,
    })
    assert created.status_code == 200, created.text
    current = created.json()
    cid = current["conversation_id"]
    path = f"{base}s/{cid}"
    command = {
        "world_id": "managed", "conversation_id": cid, "command_id": str(uuid4()),
        "expected_pointer_revision": current["pointer_revision"],
        "expected_active_conversation_id": cid,
    }
    trash = hosted.client.request("POST", f"{path}/trash", json=command)
    assert trash.status_code == 200, trash.text
    command |= {
        "command_id": str(uuid4()), "expected_pointer_revision": trash.json()["pointer_revision"],
        "expected_active_conversation_id": None,
    }
    assert hosted.client.request(
        "POST", f"{path}/delete", json=command, session="other-session",
    ).status_code == 403
    assert hosted.client.request("POST", f"{path}/delete", json=command, origin=None).status_code == 403
    assert hosted.client.request(
        "POST", f"{path}/delete", json=command | {"conversation_id": str(uuid4())},
    ).status_code == 422

    owner = hosted.records["managed"]
    lock = repository.lock_conversation

    def transfer(*args, **kwargs):
        target = lock(*args, **kwargs)
        hosted.records["managed"] = owner.model_copy(update={"owner_subject": OTHER_OWNER})
        return target

    with monkeypatch.context() as patch:
        patch.setattr(repository, "lock_conversation", transfer)
        assert hosted.client.request("POST", f"{path}/delete", json=command).status_code == 403
    hosted.records["managed"] = owner
    assert hosted.client.request("GET", f"{path}/messages").status_code == 200
    deleted = hosted.client.request("POST", f"{path}/delete", json=command)
    assert deleted.status_code == 200, deleted.text
    assert deleted.json()["command_kind"] == "delete"
    assert deleted.headers["cache-control"] == "no-store"
    assert hosted.client.request("POST", f"{path}/delete", json=command).json() == deleted.json()
    assert hosted.client.request("GET", f"{path}/messages").status_code == 404
    assert hosted.client.request("GET", f"{path}/turns").status_code == 404


@pytest.mark.parametrize("transfer_at", ["target", "active"])
def test_hosted_resume_switches_to_archived_conversation(hosted, application_state_dsn, monkeypatch, transfer_at):
    from apps.live_control_server.routes import agent, conversation_library

    monkeypatch.setattr(agent, "_verified_world_id", lambda world: world)
    monkeypatch.setattr(conversation_library, "_verified_world_id", lambda world: world)
    base = "/api/live/agent/worlds/managed/conversation"

    def start(pointer, active):
        response = hosted.client.request("POST", f"{base}/new", json={
            "command_id": str(uuid4()), "expected_pointer_revision": pointer,
            "expected_active_conversation_id": active,
        })
        assert response.status_code == 200, response.text
        return response.json()

    original = start(0, None)
    current = start(original["pointer_revision"], original["conversation_id"])
    path = f"{base}s/{original['conversation_id']}/resume"
    command = {
        "world_id": "managed", "conversation_id": original["conversation_id"],
        "command_id": str(uuid4()), "expected_pointer_revision": current["pointer_revision"],
        "expected_active_conversation_id": current["conversation_id"],
    }
    assert hosted.client.request("POST", path, json=command, session="other-session").status_code == 403
    assert hosted.client.request("POST", path, json=command, origin=None).status_code == 403
    assert hosted.client.request("POST", path + "?extra=1", json=command).status_code == 403
    mismatch = command | {"conversation_id": current["conversation_id"]}
    assert hosted.client.request("POST", path, json=mismatch).status_code == 422
    from application_state.agent_conversation import repository

    lock_conversation = repository.lock_conversation

    def transfer_during_lock(*args, **kwargs):
        result = lock_conversation(*args, **kwargs)
        selected = original if transfer_at == "target" else current
        if str(result.conversation_id) == selected["conversation_id"]:
            hosted.records["managed"] = hosted.records["managed"].model_copy(update={"owner_subject": OTHER_OWNER})
        return result

    owner_record = hosted.records["managed"]
    with monkeypatch.context() as scoped:
        scoped.setattr(repository, "lock_conversation", transfer_during_lock)
        assert hosted.client.request("POST", path, json=command).status_code == 403
    hosted.records["managed"] = owner_record
    assert hosted.client.request("GET", base).json()["conversation_id"] == current["conversation_id"]
    resumed = hosted.client.request("POST", path, json=command)
    assert resumed.status_code == 200, resumed.text
    assert resumed.json()["active_conversation_id"] == original["conversation_id"]
    assert hosted.client.request("POST", path, json=command).json() == resumed.json()
    assert hosted.client.request("GET", base).json()["conversation_id"] == original["conversation_id"]


@pytest.mark.parametrize("operation", ["archive", "trash", "restore"])
def test_hosted_conversation_lifecycle_authorizes_exact_owner(hosted, monkeypatch, operation):
    from datetime import datetime, timezone
    from apps.live_control_server.routes import conversation_library
    from application_state.agent_conversation.types import ConversationCommandReceipt

    monkeypatch.setattr(conversation_library, "_verified_world_id", lambda world: world)
    conversation_id = str(uuid4())
    command = {
        "world_id": "managed", "conversation_id": conversation_id, "command_id": str(uuid4()),
        "expected_pointer_revision": 4, "expected_active_conversation_id": None,
    }
    calls = []
    owner_record = hosted.records["managed"]

    def change(body, *, authorize_write, restore=None):
        calls.append(body.command_id)
        authorize_write()
        return ConversationCommandReceipt(
            world_id=body.world_id, conversation_id=body.conversation_id,
            command_id=body.command_id, command_kind="archive" if restore is None else ("restore" if restore else "trash"),
            active_conversation_id=None, pointer_revision=5, recorded_at=datetime.now(timezone.utc),
        )

    method = "archive_conversation" if operation == "archive" else "set_conversation_trash"
    service = SimpleNamespace(**{method: change})
    monkeypatch.setattr(conversation_library, "_conversation_service", lambda request: service)
    path = f"/api/live/agent/worlds/managed/conversations/{conversation_id}/{operation}"
    assert hosted.client.request("POST", path, session=None, json=command).status_code == 401
    assert hosted.client.request("POST", path, session="other-session", json=command).status_code == 403
    assert hosted.client.request("POST", path, origin=None, json=command).status_code == 403
    assert hosted.client.request("POST", path, json=command | {"world_id": "foreign"}).status_code == 403
    assert hosted.client.request("POST", path, json=command | {"conversation_id": str(uuid4())}).status_code == 422
    assert calls == []

    def transfer_then_change(*args, **kwargs):
        hosted.records["managed"] = owner_record.model_copy(update={"owner_subject": OTHER_OWNER})
        return change(*args, **kwargs)

    setattr(service, method, transfer_then_change)
    assert hosted.client.request("POST", path, json=command).status_code == 403
    hosted.records["managed"] = owner_record
    setattr(service, method, change)
    result = hosted.client.request("POST", path, json=command)
    assert result.status_code == 200, result.text
    assert result.headers["cache-control"] == "no-store"
    assert result.json()["command_kind"] == operation
    assert result.json()["conversation_id"] == conversation_id


def test_hosted_citation_read_binds_world_and_saved_turn(hosted, monkeypatch):
    from unittest.mock import Mock

    from apps.live_control_server.routes import agent
    from apps.live_control_server.services import agent_native_source_sections

    turn_id = uuid4()
    conversation_service = object()
    opened = Mock()
    opened.return_value.model_dump.return_value = {"text": "Saved passage"}
    monkeypatch.setattr(agent, "_verified_world_id", lambda world_id: world_id)
    monkeypatch.setattr(agent, "_conversation_service", lambda request: conversation_service)
    monkeypatch.setattr(agent_native_source_sections, "open_native_source_section", opened)
    path = f"/api/live/agent/worlds/managed/conversation/turns/{turn_id}/native-source-sections/0"
    assert hosted.client.request("GET", path, session=None).status_code == 401
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "?source_id=other").status_code == 422
    opened.assert_not_called()
    response = hosted.client.request("GET", path)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {"text": "Saved passage"}
    opened.assert_called_once_with(
        world_id="managed", turn_id=turn_id, citation_index=0, service=conversation_service,
    )
    with monkeypatch.context() as changed:
        changed.setattr(catalog, "get_world_owner", lambda world_id: None)
        assert hosted.client.request("GET", path).status_code == 403

    def unavailable(world_id):
        raise ApplicationStateUnavailableError('internal ownership read failure')

    with monkeypatch.context() as changed:
        changed.setattr(catalog, "get_world_owner", unavailable)
        refused = hosted.client.request("GET", path)
        assert refused.status_code == 503
        assert 'internal ownership read failure' not in refused.text
    assert opened.call_count == 1


def test_hosted_chat_turn_reaches_executor_with_exact_world_principal(hosted, monkeypatch):
    from unittest.mock import Mock

    from apps.live_control_server.routes import agent

    execute = Mock()
    execute.return_value.model_dump.return_value = {"status": "completed"}
    monkeypatch.setattr(agent, "execute_agent_turn", execute)
    monkeypatch.setattr(agent, "_conversation_service", lambda request: None)
    path = "/api/live/agent/turn"
    body = {
        "schema": "dmb_agent_turn_request_v1",
        "client_thread_id": "thread", "turn_id": "turn",
        "surface": {"surface_id": "build", "instance_id": "build"},
        "owner_scope": {"kind": "world", "world_id": "managed"},
        "primary_work": None, "client_work_state": "none",
        "graph_request": {"mode": "none"}, "graph_selection": None,
        "message": "Open the saved source",
    }
    assert hosted.client.request("POST", path, session=None, json=body).status_code == 401
    assert hosted.client.request("POST", path, session="other-session", json=body).status_code == 403
    assert hosted.client.request("POST", path, origin=None, json=body).status_code == 403
    assert hosted.client.request("POST", path, json={**body, "owner_scope": None}).status_code == 403
    execute.assert_not_called()
    response = hosted.client.request("POST", path, json=body)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {"status": "completed"}
    assert execute.call_count == 1
    principal = execute.call_args.kwargs["native_principal"]
    assert principal.managed_world_id == "managed"
    assert principal.subject == execute.call_args.kwargs["operator_subject"]

    from application_state.agent_conversation import AgentConversationService

    service = AgentConversationService()
    monkeypatch.setattr(agent, "_conversation_service", lambda request: service)
    reference = dict(conversation_id=str(uuid4()), turn_id=str(uuid4()), revision=4)
    body["continuation"] = reference
    assert hosted.client.request("POST", path, session="other-session", json=body).status_code == 403
    assert execute.call_count == 1
    assert hosted.client.request("POST", path, json=body).status_code == 200
    scoped = execute.call_args.kwargs["conversation_service"]
    assert scoped.continuation.client_turn_id == body["turn_id"]
    assert str(scoped.continuation.turn_id) == reference["turn_id"]
    assert service.continuation is None
    assert "continuation" not in execute.call_args.args[0].model_dump()


def test_hosted_native_excerpt_passes_exact_world_principal(hosted, monkeypatch):
    from unittest.mock import Mock

    from apps.live_control_server.routes import agent
    from apps.live_control_server.services import agent_native_source_sections

    opened = Mock()
    opened.return_value.model_dump.return_value = {"content": "Saved excerpt"}
    monkeypatch.setattr(agent, "_verified_world_id", lambda world_id: world_id)
    monkeypatch.setattr(agent, "_conversation_service", lambda request: None)
    monkeypatch.setattr(agent_native_source_sections, "open_native_body_excerpt", opened)
    turn_id = uuid4()
    path = f"/api/live/agent/worlds/managed/conversation/turns/{turn_id}/native-body-excerpts/0"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    opened.assert_not_called()
    response = hosted.client.request("GET", path)
    assert response.status_code == 200, response.text
    assert response.json() == {"content": "Saved excerpt"}
    assert response.headers["cache-control"] == "no-store"
    params = opened.call_args.kwargs
    assert params["world_id"] == params["principal"].managed_world_id == "managed"
    assert params["turn_id"] == turn_id


def test_hosted_saved_trace_requires_exact_world(hosted, monkeypatch):
    from unittest.mock import Mock

    from apps.live_control_server.routes import agent

    service = Mock()
    service.list_context_trace_attempts.return_value = []
    monkeypatch.setattr(agent, "_verified_world_id", lambda world_id: world_id)
    monkeypatch.setattr(agent, "_conversation_service", lambda request: service)
    turn_id = uuid4()
    path = f"/api/live/agent/worlds/managed/conversation/turns/{turn_id}/context-trace"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "?world_id=foreign").status_code == 403
    service.list_context_trace_attempts.assert_not_called()
    response = hosted.client.request("GET", path)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    service.list_context_trace_attempts.assert_called_once_with(world_id="managed", turn_id=turn_id, include_exchange=True)


def test_hosted_build_suggestion_requires_exact_owner_and_selectors(hosted, monkeypatch):
    from unittest.mock import Mock
    from apps.live_control_server.routes import agent, build_proposal_reviews

    service, record = Mock(), Mock()
    service.read_suggestion.return_value = record, None
    record.model_dump.return_value = {"proposal": "Private page"}
    monkeypatch.setattr(build_proposal_reviews, "BuildProposalReviewService", lambda: service)
    monkeypatch.setattr(agent, "_verified_world_id", lambda world_id: world_id)
    conversation, turn, action = uuid4(), uuid4(), uuid4()
    path = (f"/api/live/agent/worlds/managed/build-proposals/{action}/suggestion"
            f"?conversation_id={conversation}&turn_id={turn}&document_id=gate&revision=3&pointer_revision=4")
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "&revision=4").status_code == 422
    assert hosted.client.request("GET", path + "&extra=5").status_code == 422
    service.read_suggestion.assert_not_called()
    response = hosted.client.request("GET", path)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    service.read_suggestion.assert_called_once_with("managed", action, conversation_id=conversation, turn_id=turn,
                                                    document_id="gate", revision=3, pointer_revision=4)

    def transfer_during_read(*args, **kwargs):
        hosted.records["managed"] = hosted.records["managed"].model_copy(update={"owner_subject": OTHER_OWNER})
        return record, None

    service.read_suggestion.side_effect = transfer_during_read
    denied = hosted.client.request("GET", path)
    assert denied.status_code == 403 and "Private page" not in denied.text


def test_hosted_build_proposal_history_is_world_scoped(hosted, monkeypatch):
    from unittest.mock import Mock

    from application_state.build_proposal import service
    from apps.live_control_server.routes import agent

    proposal_service = Mock()
    proposal_service.list.return_value = []
    monkeypatch.setattr(service, "BuildProposalService", lambda: proposal_service)
    monkeypatch.setattr(agent, "_verified_world_id", lambda world_id: world_id)
    conversation_id = uuid4()
    path = f"/api/live/agent/worlds/managed/build-proposals?conversation_id={conversation_id}"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "&conversation_id=" + str(uuid4())).status_code == 422
    proposal_service.list.assert_not_called()
    response = hosted.client.request("GET", path)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["records"] == []
    proposal_service.list.assert_called_once_with("managed", conversation_id)


@pytest.mark.parametrize("purpose", ["draft", "plan_authoring", "saved_scene", "build_authoring"])
def test_hosted_draft_reply_requires_world_owner_and_write_origin(hosted, monkeypatch, purpose):
    from unittest.mock import Mock
    from apps.live_control_server.routes import agent

    deliver = Mock(return_value=True)
    monkeypatch.setattr(agent, "deliver_draft", deliver)
    path = "/api/live/agent/worlds/managed/conversation/draft-reply"
    body = dict(request_id=str(uuid4()), client_turn_id="ask", turn_id=str(uuid4()),
                attempt=1, surface_id="build", instance_id="page", draft=None)
    if purpose != "draft":
        body.update(surface_id="build" if purpose == "build_authoring" else "plan", purpose=purpose)
    assert hosted.client.request("POST", path, origin=None, json=body).status_code == 403
    assert hosted.client.request("POST", path, session="other-session", json=body).status_code == 403
    deliver.assert_not_called()
    response = hosted.client.request("POST", path, json=body)
    assert response.status_code == 204, response.text
    deliver.assert_called_once()
    subject, world, received = deliver.call_args.args
    assert subject.startswith("hosted_dms:") and world == "managed"
    assert received.model_dump(mode="json", exclude_unset=True) == body
    assert received.purpose == purpose and received.authoring is None and received.saved_scene is None


@pytest.mark.parametrize("number", [1, 2])
def test_hosted_conversation_draft_routes_require_world_owner_and_write_origin(hosted, monkeypatch, number):
    from unittest.mock import Mock
    from apps.live_control_server.routes import agent

    service = Mock()
    service.open_conversation_draft.return_value = {"revision": 1, "markdown": "Saved"}
    service.edit_conversation_draft.return_value = {"revision": 2, "markdown": "Edited"}
    monkeypatch.setattr(agent, "_conversation_service", lambda _: service)
    monkeypatch.setattr(agent, "_verified_world_id", lambda value: value)
    conversation_id, turn_id = uuid4(), uuid4()
    path = f"/api/live/agent/worlds/managed/conversations/{conversation_id}/drafts/{turn_id}"
    if number != 1:
        path += f"?draft_number={number}"
    body = {"expected_revision": 1, "markdown": "Edited"}
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("PUT", path, origin=None, json=body).status_code == 403
    assert hosted.client.request("PUT", path, session="other-session", json=body).status_code == 403
    assert not service.mock_calls
    opened = hosted.client.request("GET", path)
    assert opened.status_code == 200, opened.text
    assert opened.headers["cache-control"] == "no-store"
    saved = hosted.client.request("PUT", path, json=body)
    assert saved.status_code == 200, saved.text
    service.open_conversation_draft.assert_called_once_with("managed", conversation_id, turn_id, draft_number=number)
    service.edit_conversation_draft.assert_called_once_with(
        "managed", conversation_id, turn_id, draft_number=number, expected_revision=1, markdown="Edited",
    )


def test_hosted_variant_review_requires_world_owner_and_write_origin(hosted, monkeypatch):
    from unittest.mock import Mock
    from apps.live_control_server.routes import agent
    from apps.live_control_server.services import conversation_variant_save

    service = Mock()
    service.open_conversation_variant_review.return_value = {"revision": 1}
    save = Mock(return_value={"revision_id": "rev_variant"})
    monkeypatch.setattr(conversation_variant_save, "save_variant", save)
    monkeypatch.setattr(agent, "_conversation_service", lambda _: service)
    monkeypatch.setattr(agent, "_verified_world_id", lambda value: value)
    conversation_id, turn_id, review_id = uuid4(), uuid4(), uuid4()
    path = f"/api/live/agent/worlds/managed/conversations/{conversation_id}/drafts/{turn_id}/variant-reviews/{review_id}"
    confirm = f"{path}/confirm"

    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("POST", confirm, origin=None).status_code == 403
    assert hosted.client.request("POST", confirm, session="other-session").status_code == 403
    assert not service.mock_calls
    save.assert_not_called()
    assert hosted.client.request("GET", path).status_code == 200
    assert hosted.client.request("POST", confirm).status_code == 200
    service.open_conversation_variant_review.assert_called_once_with(
        "managed", conversation_id, turn_id, review_id=review_id,
    )
    save.assert_called_once_with(
        service, "managed", conversation_id, turn_id,
        conversation_variant_save.ConfirmConversationVariant(review_id=review_id),
    )


def test_hosted_image_history_passes_exact_owner(hosted, monkeypatch):
    from unittest.mock import Mock

    from apps.live_control_server.routes import media_images

    service = Mock()
    service.list.return_value = []
    monkeypatch.setattr(media_images, "BuildImageService", lambda: service)
    conversation_id = uuid4()
    path = f"/api/live/media/images/preparations/list?world_id=managed&conversation_id={conversation_id}"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "&world_id=foreign").status_code == 403
    service.list.assert_not_called()
    response = hosted.client.request("GET", path)
    assert response.status_code == 200, response.text
    assert response.json() == {"items": []}
    assert response.headers["cache-control"] == "no-store"
    world, conversation, subject = service.list.call_args.args
    assert (world, conversation) == ("managed", conversation_id)
    assert subject.startswith("hosted_dms:")


def test_hosted_connected_page_reads_exact_world_operation(hosted, monkeypatch, tmp_path):
    from unittest.mock import Mock

    from apps.live_control_server.routes import workspace_documents

    read = Mock(return_value={"phase": "complete"})
    monkeypatch.setattr(workspace_documents, "_managed_world_root", lambda: tmp_path)
    monkeypatch.setattr(workspace_documents, "get_connected_page", read)
    operation = uuid4()
    path = f"/api/live/connected-pages/{operation}?world_id=managed"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "&world_id=foreign").status_code == 403
    read.assert_not_called()
    response = hosted.client.request("GET", path)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    assert read.call_args.args == (tmp_path, operation, "managed")
    assert read.call_args.kwargs["principal"].subject == f"hosted_dms:{OWNER}"


def test_hosted_complete_object_reads_exact_pinned_world(hosted, monkeypatch):
    entity = _create_entity(hosted)
    scope = _inspection_payload(hosted, entity)["scope"]
    projection = {
        "schema": "dmb_world_graph_object_projection_request_v1",
        "worldId": scope["managed_world_id"],
        "campaignId": hosted.lane.run.campaign_id,
        "revisionPin": scope["revision_id"],
        "nodeId": entity,
        "scopeMode": "world",
        "admissibility": "gm",
    }
    body = {"scope": scope, "request": projection}
    path = access.COMPLETE_OBJECT_PATH
    response = hosted.client.request("POST", path, json=body)
    assert response.status_code == 200, response.text
    assert "Synthetic hosted person" in response.text
    denied = hosted.client.request("POST", path, session="other-session", json=body)
    assert denied.status_code == 403, denied.text
    for change in ({"worldId": "other-world"}, {"revisionPin": "other-revision"}):
        denied = hosted.client.request(
            "POST", path, json={**body, "request": {**projection, **change}}
        )
        assert denied.status_code == 403, denied.text

    inspect_object = inspection_service.complete_object

    def transfer_during_read(*args):
        result = inspect_object(*args)
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        return result

    monkeypatch.setattr(inspection_service, "complete_object", transfer_during_read)
    denied = hosted.client.request("POST", path, json=body)
    assert hosted.records["managed"].owner_subject == OTHER_OWNER
    assert denied.status_code == 403, denied.text
    assert "Synthetic hosted person" not in denied.text


def test_hosted_creature_catalog_and_association_read_are_world_scoped(hosted, monkeypatch):
    from unittest.mock import Mock

    from apps.live_control_server.routes import world_mechanics_associations as routes

    catalog = Mock(return_value=SimpleNamespace(response=lambda: {"world_id": "managed", "items": []}))
    find = Mock(return_value=None)
    monkeypatch.setattr(routes.creatures, "catalog", catalog)
    monkeypatch.setattr(routes, "resolve_managed_world_binding", lambda world: world)
    monkeypatch.setattr(routes.state, "find_request", find)
    request_id = uuid4()
    base = "/api/live/world-mechanics/associations"
    for suffix in ("creatures", f"requests/{request_id}"):
        path = f"{base}/{suffix}?world_id=managed"
        assert hosted.client.request("GET", path, session="other-session").status_code == 403
        assert hosted.client.request("GET", path + "&world_id=foreign").status_code == 403
        response = hosted.client.request("GET", path)
        assert response.status_code == 200, response.text
        assert response.headers["cache-control"] == "no-store"
    catalog.assert_called_once_with("managed")
    find.assert_called_once_with(world_id="managed", request_id=request_id)

    owner_record = hosted.records["managed"]

    def transfer_after_lookup(result):
        def lookup(*_args, **_kwargs):
            hosted.records["managed"] = owner_record.model_copy(update={"owner_subject": OTHER_OWNER})
            return result
        return lookup

    selected = Mock(return_value=[])
    monkeypatch.setattr(routes.state, "list_current", selected)
    path = base + "?world_id=managed&node_id=ent%3Aone"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    for extra in ("&node_id=other", "&view=picker", "&world_id=foreign"):
        assert hosted.client.request("GET", path + extra).status_code == 403
    assert hosted.client.request("GET", path).json() == []
    selected.assert_called_once_with(world_id="managed", node_ids={"ent:one"})
    selected.side_effect = transfer_after_lookup([])
    assert hosted.client.request("GET", path).status_code == 403

    catalog.side_effect = transfer_after_lookup(catalog.return_value)
    find.side_effect = transfer_after_lookup(find.return_value)
    for suffix in ("creatures", f"requests/{request_id}"):
        hosted.records["managed"] = owner_record
        response = hosted.client.request("GET", f"{base}/{suffix}?world_id=managed")
        assert response.status_code == 403, response.text


def test_hosted_deletes_exact_statblock_and_retries_cleanup(prepared, hosted):
    from unittest.mock import Mock

    from apps.live_control_server.services import statblock_permanent_deletion, threat_draft_store

    fixture = prepared
    world = "elderwyld"
    hosted.records[world] = _record(world, OWNER, fixture.view.native_world_id)
    from apps.live_control_server.services import hosted_auth

    with pytest.MonkeyPatch.context() as patch:
        patch.setenv(hosted_auth.HOSTED_WORLD_ACCESS_ENV, json.dumps({world: [OWNER]}))
        provider = Mock()
        patch.setattr(statblock_permanent_deletion, "build_statblock_v1_client", lambda: provider)
        draft_id = fixture.draft.draft_id
        version = fixture.draft.version
        base = f"/api/live/threat-drafts/{draft_id}/saved-statblock?world_id={world}"
        path = f"{base}&expected_version={version}"
        assert hosted.client.request("DELETE", path, session="other-session").status_code == 403
        assert hosted.client.request("DELETE", path, origin=None).status_code == 403
        assert hosted.client.request("DELETE", f"{base}&expected_version={version + 1}").status_code == 409
        before, _ = threat_draft_store.list_threat_drafts(fixture.root, world_id=world)
        assert len(before) == 1
        owner_record = hosted.records[world]
        load_draft = threat_draft_store._read_draft_file

        def transfer_during_lookup(*args):
            draft = load_draft(*args)
            hosted.records[world] = owner_record.model_copy(update={"owner_subject": OTHER_OWNER})
            return draft

        with patch.context() as transfer:
            transfer.setattr(threat_draft_store, "_read_draft_file", transfer_during_lookup)
            denied = hosted.client.request("DELETE", path)
        assert denied.status_code == 403, denied.text
        visible, _ = threat_draft_store.list_threat_drafts(fixture.root, world_id=world)
        assert visible == before
        hosted.records[world] = owner_record
        provider.purge_statblock_revisions.assert_not_called()
        from application_state.errors import ApplicationStateUnavailableError

        with patch.context() as failure:
            failure.setattr(statblock_permanent_deletion.purge, "remove_current_combat_copies", Mock(
                side_effect=ApplicationStateUnavailableError("Combat cleanup interruption"),
            ))
            assert hosted.client.request("DELETE", path).status_code == 503

        read_base = f"/api/live/threat-drafts/{draft_id}/mechanics-revisions"
        reads = (f"{read_base}?world_id={world}", f"{read_base}/{fixture.revision.revision_id}?world_id={world}")
        for read in reads:
            pending = hosted.client.request("GET", read)
            assert pending.status_code == 409, pending.text

        assert threat_draft_store.get_threat_draft(fixture.root, draft_id) == fixture.draft
        fence = threat_draft_store.threat_drafts_root(fixture.root) / threat_draft_store.PURGE_FENCES_NAME
        fence.unlink()
        provider.purge_statblock_revisions.side_effect = lambda *_: (
            fence.is_file() or pytest.fail("Provider retry dispatched before restoring the deletion fence")
        )
        deleted = hosted.client.request("DELETE", path)
        assert deleted.status_code == 204, deleted.text
        assert hosted.client.request("DELETE", path).status_code == 204
        for read in reads:
            gone = hosted.client.request("GET", read)
            assert gone.status_code == 410, gone.text
            assert "permanently deleted" in gone.json()["detail"]
            assert hosted.client.request("GET", read, session="other-session").status_code == 403
        assert provider.purge_statblock_revisions.call_count == 2
        assert provider.purge_statblock_revisions.call_args.args == (
            fixture.revision.statblock_id, fixture.revision.revision_id,
        )
        assert threat_draft_store.list_threat_drafts(fixture.root, world_id=world) == ([], 0)
        with pytest.raises(threat_draft_store.ThreatDraftStoreError, match="not found"):
            threat_draft_store.get_threat_draft(fixture.root, draft_id)


def test_hosted_portrait_revision_recovers_exact_save(revision_case, hosted, monkeypatch):
    import json

    from tests.integration.test_build_images_postgres import ready, saved_image

    fixture = revision_case
    world = "elderwyld"
    hosted.records[world] = _record(world, OWNER, fixture.view.native_world_id)
    monkeypatch.setenv(HOSTED_WORLD_ACCESS_ENV, json.dumps({world: [OWNER]}))
    asset = ready(saved_image(f"hosted_world:{world}"))
    body = {**fixture.request, "portrait_asset_id": str(asset["asset_id"])}
    assert hosted.client.request("POST", fixture.url, json=body, origin=None).status_code == 403
    fixture.manual.timeout = True
    unknown = hosted.client.request("POST", fixture.url, json=body)
    assert unknown.status_code == 200, unknown.text
    assert unknown.json()["state"] == "outcome_unknown"
    operation = fixture.url.replace("mechanics-revisions", "mechanics-revision-operations") + "/" + body["operation_id"]
    status = hosted.client.request("GET", f"{operation}?world_id={world}")
    assert status.status_code == 200, status.text
    assert status.json()["operation"]["state"] == "outcome_unknown"
    assert hosted.client.request("POST", f"{operation}:recover?world_id={world}", origin=None).status_code == 403
    recovered = hosted.client.request("POST", f"{operation}:recover?world_id={world}")
    assert recovered.status_code == 200, recovered.text
    result = recovered.json()
    assert result["state"] == "committed"
    assert fixture.manual.appends == 1
    revision_id = result["result"]["revision_id"]
    opened = hosted.client.request("GET", f"{fixture.url}/{revision_id}?world_id={world}")
    assert opened.status_code == 200, opened.text
    assert opened.json()["resource"]["provenance"]["accepted_through"]["buddy_portrait_asset_id"] == str(asset["asset_id"])

    original_validate = fixture.manual.validate_definition

    def transfer_during_validation(request):
        result = original_validate(request)
        hosted.records[world] = hosted.records[world].model_copy(update={"owner_subject": OTHER_OWNER})
        return result

    monkeypatch.setattr(fixture.manual, "validate_definition", transfer_during_validation)
    from apps.live_control_server.services.statblock_saved_revision import operations

    operation_id = uuid4()
    denied = hosted.client.request("POST", fixture.url, json={**body, "operation_id": str(operation_id)})
    assert denied.status_code == 403, denied.text
    assert fixture.manual.appends == 1
    assert operations.read(world_id=world, draft_id=fixture.draft.draft_id, operation_id=operation_id) is None


@pytest.mark.parametrize("transfer", [False, True])
def test_hosted_generated_artwork_is_readable_in_its_world(hosted, application_state_dsn, monkeypatch, transfer):
    from io import BytesIO
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from PIL import Image
    from application_state import media
    from apps.live_control_server.routes import media_images

    output = BytesIO()
    Image.new("RGB", (2, 2)).save(output, format="PNG")
    payload = output.getvalue()
    async def generate(*_args):
        if transfer:
            hosted.records["managed"] = hosted.records["managed"].model_copy(
                update={"owner_subject": OTHER_OWNER},
            )
        return SimpleNamespace(
            images=[SimpleNamespace(content=payload, media_type="image/png")],
            observation=SimpleNamespace(model_dump=lambda **kwargs: {"provider": "fixture"}),
        )

    provider = SimpleNamespace(
        generate_image=AsyncMock(side_effect=generate), aclose=AsyncMock(),
    )
    monkeypatch.setattr(media_images, "_fal_key", lambda: "fixture")
    monkeypatch.setattr(media_images, "_image_client", lambda: provider)
    path = "/api/live/media/images/generate?world_id=managed"
    body = {"prompt": "A gate at dusk", "model": "flux-2-pro"}
    assert hosted.client.request("POST", path, json=body, session="other-session").status_code == 403
    assert hosted.client.request("POST", path, json=body, origin=None).status_code == 403
    assert hosted.client.request("POST", path.replace("managed", "foreign"), json=body).status_code == 403
    provider.generate_image.assert_not_called()
    if transfer:
        from unittest.mock import Mock

        stage = Mock(wraps=media.stage_image)
        monkeypatch.setattr(media, "stage_image", stage)
        response = hosted.client.request("POST", path, json=body)
        assert response.status_code == 403, response.text
        provider.generate_image.assert_awaited_once()
        stage.assert_not_called()
        return
    response = hosted.client.request("POST", path, json=body)
    assert response.status_code == 200, response.text
    asset_id = response.json()["images"][0]["asset_id"]
    assert media.get_asset(asset_id, access.hosted_world_media_owner("managed"))["state"] == "staged"
    original = hosted.client.request("GET", f"/api/live/media/images/{asset_id}/original")
    assert original.status_code == 200, original.text
    assert original.content == payload
    provider.generate_image.assert_awaited_once()


def test_hosted_image_capabilities_require_owner(hosted, monkeypatch):
    from apps.live_control_server.routes import media_images
    monkeypatch.setattr(media_images, "assert_at_head", lambda: None)
    path = "/api/live/media/images/capabilities?world_id=managed"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "&world_id=foreign").status_code == 403
    response = hosted.client.request("GET", path)
    assert response.status_code == 200, response.text
    assert isinstance(response.json()["models"], list)
    assert response.headers["cache-control"] == "no-store"


def test_hosted_pdf_event_review_binds_both_steps_to_world_owner(hosted, monkeypatch):
    from apps.live_control_server.routes import pdf_adventure_events

    calls = []
    revoked = False
    owner_record = hosted.records["managed"]

    def observe(world_id, body, principal, *, authorize_write):
        if revoked:
            hosted.records["managed"] = hosted.records["managed"].model_copy(
                update={"owner_subject": OTHER_OWNER},
            )
        authorize_write()
        calls.append((world_id, principal.subject, principal.managed_world_id))
        return {"accepted": True}

    monkeypatch.setattr(pdf_adventure_events.service, "prepare", observe)
    monkeypatch.setattr(pdf_adventure_events.service, "confirm", observe)
    draft = {
        "operation_id": "00000000-0000-4000-8000-000000000002",
        "name": "Event", "description": "Reviewed description.",
        "region": {"source_revision_id": "rev:pdf", "content_sha256": "a" * 64, "page": 1,
                   "left": 0, "top": 0, "right": 1, "bottom": 1},
    }
    for action, body in (("prepare", draft), ("confirm", {"token": "fixture", "draft": draft, "prepared": {}})):
        path = f"/api/live/worlds/managed/pdf-adventure-events/{action}"
        assert hosted.client.request("POST", path, json=body, session="other-session").status_code == 403
        assert hosted.client.request("POST", path.replace("/managed/", "/foreign/"), json=body).status_code == 403
        assert hosted.client.request("POST", path, json=body, origin="https://outside.invalid").status_code == 403
        result = hosted.client.request("POST", path, json=body)
        assert result.status_code == 200, result.text
        revoked = True
        result = hosted.client.request("POST", path, json=body)
        assert result.status_code == 403, result.text
        hosted.records["managed"] = owner_record
        revoked = False
    assert calls == [("managed", "hosted_dms:synthetic-owner-alpha", "managed")] * 2


def test_hosted_build_source_admission_checks_saved_document_world(hosted, monkeypatch):
    from apps.live_control_server.routes import workspace_documents

    async def owned_document(subject, document_id):
        access._owned_world(subject, "managed")
        return "managed"

    calls = []

    def admit(_root, document_id, *, expected_revision, expected_body_sha256, authorize_world):
        authorize_world("foreign" if expected_revision == 2 else "managed")
        calls.append(document_id)
        raise workspace_documents.NativeWorldSourceAdmissionError(
            "fixture", "fixture reached", status_code=409,
        )

    monkeypatch.setattr(access, "_owned_build_page", owned_document)
    monkeypatch.setattr(workspace_documents, "admit_native_world_source", admit)
    document_id = "00000000-0000-4000-8000-000000000001"
    path = f"/api/live/workspace-documents/{document_id}/native-world-source"
    body = {"expected_revision": 1, "expected_body_sha256": "a" * 64}
    assert hosted.client.request("POST", path, json=body, session="other-session").status_code == 403
    assert hosted.client.request("POST", path + "?expected_revision=1", json=body).status_code == 403
    assert hosted.client.request("POST", path, json={**body, "expected_revision": 2}).status_code == 403
    assert calls == []
    result = hosted.client.request("POST", path, json=body)
    assert result.status_code == 409, result.text
    assert calls == [document_id]


@pytest.mark.parametrize("kind", ["pdf", "text"])
@pytest.mark.parametrize("transfer", [False, True])
def test_hosted_source_withdrawal_binds_exact_world_revision(hosted, monkeypatch, kind, transfer):
    from unittest.mock import Mock

    from apps.live_control_server.integrations.dungeonmind import native_world_source_admission
    from apps.live_control_server.routes import agent
    from apps.live_control_server.services import native_source_inspection

    repo = Mock()
    repo.get_native_pdf_source.return_value = (SimpleNamespace(
        source_artifact_id="artifact", status="active", visibility=SimpleNamespace(kind="public"),
    ),)
    catalog = Mock(return_value={
        "scope": {"native_world_id": "space"},
        "catalogue": {"sources": [{
            "source_artifact": {"source_artifact_id": "artifact"},
            "source_revision": {"source_revision_id": "revision"},
        }]},
    })
    monkeypatch.setattr(native_world_source_admission, "_repository", lambda: repo)
    monkeypatch.setattr(native_world_source_admission, "_source_world_binding", lambda root, world: SimpleNamespace(native_world_id="space"))
    monkeypatch.setattr(native_source_inspection, "catalog", catalog)
    monkeypatch.setattr(agent, "_verified_world_id", lambda world: world)
    path = "/api/live/agent/worlds/managed/build-source-withdrawals"
    body = {"kind": kind, "revision_id": "revision"}
    assert hosted.client.request("POST", path, json=body, origin=None).status_code == 403
    assert hosted.client.request("POST", path, json=body, session="other-session").status_code == 403
    catalog.assert_not_called()
    assert not repo.mock_calls
    if transfer:
        lookup = repo.get_native_pdf_source if kind == "pdf" else catalog

        def transfer_ownership(*_args):
            hosted.records["managed"] = hosted.records["managed"].model_copy(
                update={"owner_subject": OTHER_OWNER},
            )
            return lookup.return_value

        lookup.side_effect = transfer_ownership
        response = hosted.client.request("POST", path, json=body)
        assert response.status_code == 403, response.text
        repo.withdraw_native_source.assert_not_called()
        return

    response = hosted.client.request("POST", path, json=body)
    assert response.status_code == 204, response.text
    repo.withdraw_native_source.assert_called_once_with(
        space_id="space", source_artifact_id="artifact", source_revision_id="revision",
    )
    if kind == "text":
        scope, principal = catalog.call_args.args
        assert scope.managed_world_id == principal.managed_world_id == "managed"


def test_hosted_prompt_reads_require_owner_and_captured_trace(hosted, monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import Mock
    from apps.live_control_server.routes import agent

    reads = Mock(return_value=[])
    monkeypatch.setattr(agent, "_verified_world_id", lambda world: world)
    monkeypatch.setattr(agent, "_conversation_service", lambda _: SimpleNamespace(list_context_trace_attempts=reads))
    turn, trace, attempt = uuid4(), uuid4(), uuid4()
    base = f"/api/live/agent/worlds/managed/conversation/turns/{turn}/context-trace"
    single = f"{base}/{trace}/prompt/{attempt}"
    batch = f"{base}/prompts"
    body = {"prompts": [{"trace_id": str(trace), "provider_attempt_id": str(attempt)}]}
    assert hosted.client.request("GET", single, session="other-session").status_code == 403
    assert hosted.client.request("POST", batch, session="other-session", json=body).status_code == 403
    assert hosted.client.request("POST", batch, origin=None, json=body).status_code == 403
    reads.assert_not_called()
    response = hosted.client.request("GET", single)
    assert response.status_code == 404, response.text
    response = hosted.client.request("POST", batch, json=body)
    assert response.status_code == 200, response.text
    assert response.json()["results"] == [{"unavailable": "prompt_not_captured"}]
    assert response.headers["cache-control"] == "no-store"


def test_hosted_conversation_name_read_requires_world_owner(hosted, monkeypatch):
    from unittest.mock import Mock
    from apps.live_control_server.routes import conversation_library

    read = Mock(return_value={"title": "Saved conversation"})
    monkeypatch.setattr(conversation_library.library, "get_name", read)
    conversation = uuid4()
    path = f"/api/live/agent/worlds/managed/conversations/{conversation}/name"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    read.assert_not_called()
    response = hosted.client.request("GET", path)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    read.assert_called_once_with("managed", conversation)


def test_hosted_conversation_rename_requires_current_world_owner_and_name_revision(
    hosted, application_state_dsn, monkeypatch,
):
    from fastapi import HTTPException
    from apps.live_control_server.routes import agent, conversation_library

    monkeypatch.setattr(agent, "_verified_world_id", lambda world: world)
    monkeypatch.setattr(conversation_library, "_verified_world_id", lambda world: world)
    base = "/api/live/agent/worlds/managed/conversation"
    created = hosted.client.request("POST", base + "/new", json={
        "command_id": str(uuid4()), "expected_pointer_revision": 0,
        "expected_active_conversation_id": None,
    })
    assert created.status_code == 200, created.text
    path = f"{base}s/{created.json()['conversation_id']}/name"
    change = {"title": "A visible title", "expected_revision": 0}
    assert hosted.client.request("PUT", path, json=change, session="other-session").status_code == 403
    assert hosted.client.request("PUT", path, json=change, origin=None).status_code == 403

    require_access = conversation_library.require_conversation_access
    checks = 0

    def revoke_before_write(*args, **kwargs):
        nonlocal checks
        checks += 1
        if checks == 2:
            raise HTTPException(403)
        return require_access(*args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(conversation_library, "require_conversation_access", revoke_before_write)
        assert hosted.client.request("PUT", path, json=change).status_code == 403
    assert checks == 2
    assert hosted.client.request("GET", path).json()["name_revision"] == 0

    renamed = hosted.client.request("PUT", path, json=change)
    assert renamed.status_code == 200, renamed.text
    assert renamed.headers["cache-control"] == "no-store"
    assert renamed.json()["name_revision"] == 1
    assert hosted.client.request("GET", path).json()["title"] == change["title"]
    assert hosted.client.request("PUT", path, json=change | {"title": "Stale write"}).status_code == 409
    assert hosted.client.request("GET", path).json()["title"] == change["title"]


def test_hosted_prepared_image_association_uses_world_asset_owner(hosted, monkeypatch):
    from unittest.mock import ANY, Mock

    from apps.live_control_server.routes import media_images
    from apps.live_control_server.services import build_document_proposal

    service = Mock()
    service.get.return_value.reservation.basis.world_id = "managed"
    service.associate.return_value.model_dump.return_value = {"revision": 2}
    monkeypatch.setattr(media_images, "BuildImageService", lambda: service)
    monkeypatch.setattr(build_document_proposal, "_source", Mock())
    action, asset = uuid4(), uuid4()
    path = f"/api/live/media/images/preparations/{action}/asset?world_id=managed"
    body = {"asset_id": str(asset), "expected_revision": 1}
    assert hosted.client.request("POST", path, json=body, session="other-session").status_code == 403
    assert hosted.client.request("POST", path, json=body, origin=None).status_code == 403
    service.get.assert_not_called()
    service.get.return_value.reservation.basis.world_id = "foreign"
    foreign = hosted.client.request("POST", path, json=body)
    assert foreign.status_code == 404, foreign.text
    service.associate.assert_not_called()
    service.get.return_value.reservation.basis.world_id = "managed"
    response = hosted.client.request("POST", path, json=body)
    assert response.status_code == 200, response.text
    _, owner = service.get.call_args.args
    assert owner.startswith("hosted_dms:")
    service.associate.assert_called_once_with(
        action, asset, owner, 1, asset_owner="hosted_world:managed", authorize_world=ANY,
    )

    def transfer_during_lookup(*_args, authorize_world, **_kwargs):
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        authorize_world("managed")
        pytest.fail("revoked owner passed the association check")

    service.associate.side_effect = transfer_during_lookup
    response = hosted.client.request("POST", path, json=body)
    assert response.status_code == 403, response.text


@pytest.mark.parametrize("transfer", [False, True])
def test_hosted_persists_and_reopens_exact_mechanics_association(prepared, hosted, monkeypatch, transfer):
    from apps.live_control_server.services import statblock_saved_revision, world_creature_selection

    fixture = prepared
    world = "elderwyld"
    hosted.records[world] = _record(world, OWNER, fixture.view.native_world_id)
    monkeypatch.setenv(HOSTED_WORLD_ACCESS_ENV, json.dumps({world: [OWNER]}))
    monkeypatch.setattr(world_creature_selection.native, "binding", lambda world_id: vars(fixture.binding).copy())
    base = "/api/live/world-mechanics/associations"
    path = f"{base}?world_id={world}"
    assert hosted.client.request("POST", path, json=fixture.body, origin=None).status_code == 403
    if transfer:
        from application_state.world_mechanics import service as association_state

        original_replay = association_state._replay
        lookup_count = 0

        def transfer_during_locked_lookup(conn, world_id, request):
            nonlocal lookup_count
            result = original_replay(conn, world_id, request)
            lookup_count += 1
            if lookup_count == 2:
                hosted.records[world] = hosted.records[world].model_copy(update={"owner_subject": OTHER_OWNER})
            return result

        monkeypatch.setattr(association_state, "_replay", transfer_during_locked_lookup)
        denied = hosted.client.request("POST", path, json=fixture.body)
        assert denied.status_code == 403, denied.text
        assert lookup_count == 2
        assert association_state.find_request(world_id=world, request_id=fixture.body["request_id"]) is None
        return

    first = hosted.client.request("POST", path, json=fixture.body)
    assert first.status_code == 200, first.text
    record = first.json()["association"]
    assert record["actor"] == f"hosted_dms:{OWNER}"
    assert record["proof"]["locator"] == fixture.body["locator"]
    assert first.json()["replayed"] is False
    assert fixture.dms.calls == 1
    monkeypatch.setattr(statblock_saved_revision, "get_threat_draft", lambda *args: pytest.fail("Replay read external state"))
    retry = hosted.client.request("POST", path, json=fixture.body)
    assert retry.json() == {"association": record, "replayed": True}
    assert fixture.dms.calls == 1
    status = f"{base}/requests/{fixture.body['request_id']}?world_id={world}"
    assert hosted.client.request("GET", status).json() == record
    assert hosted.client.request("GET", status, session="other-session").status_code == 403


def test_hosted_play_progress_binds_world_run_and_origin(hosted, monkeypatch):
    from unittest.mock import Mock

    from apps.live_control_server.routes import play_runs

    write = Mock(side_effect=play_runs.PlayRunRegistryError("stale revision", status_code=409))
    monkeypatch.setattr(play_runs, "replace_world_play_run_progress", write)
    run_id = str(uuid4())
    path = f"/api/live/world-play-runs/v2/{run_id}/progress?world_id=managed"
    body = {"expected_run_revision": 2, "progress": {
        "current_scene_id": None, "current_beat_id": None, "resolved_beat_ids": [],
        "selections": {}, "notes_by_element_id": {},
    }}
    assert hosted.client.request("PUT", path, session="other-session", json=body).status_code == 403
    assert hosted.client.request("PUT", path, origin="https://outside.example", json=body).status_code == 403
    assert hosted.client.request("PUT", path + "&world_id=foreign", json=body).status_code == 403
    write.assert_not_called()

    response = hosted.client.request("PUT", path, json=body)
    assert response.status_code == 409, response.text
    write.assert_called_once()
    assert write.call_args.kwargs["world_id"] == "managed"
    assert write.call_args.kwargs["run_id"] == run_id
    assert write.call_args.kwargs["expected_run_revision"] == 2


def test_hosted_published_recap_requires_owned_world(hosted, monkeypatch):
    from unittest.mock import Mock

    from apps.live_control_server.services import native_source_inspection

    read = Mock(return_value={"source": {"status": "available"}})
    monkeypatch.setattr(native_source_inspection, "published_recap", read)
    path = "/api/live/native-source-inspection/published-recap"
    body = {"managed_world_id": "managed", "campaign_id": "campaign", "session_id": "session"}
    assert hosted.client.request("POST", path, session="other-session", json=body).status_code == 403
    assert hosted.client.request("POST", path, origin=None, json=body).status_code == 403
    read.assert_not_called()
    response = hosted.client.request("POST", path, json=body)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    selector, principal = read.call_args.args
    assert selector.managed_world_id == principal.managed_world_id == "managed"
    assert (selector.campaign_id, selector.session_id) == ("campaign", "session")

    def transfer_during_read(*_args):
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        return {"source": {"text": "Private published recap"}}

    read.side_effect = transfer_during_read
    denied = hosted.client.request("POST", path, json=body)
    assert hosted.records["managed"].owner_subject == OTHER_OWNER
    assert denied.status_code == 403, denied.text
    assert "Private published recap" not in denied.text


def test_hosted_recap_objects_checks_source_pin_and_admitted_evidence(hosted, monkeypatch):
    from apps.live_control_server.services import native_graph_inspection as graph, native_source_inspection as source

    pin = {"managed_world_id": "managed", "native_world_id": "native-managed", "binding_version": 1,
           "revision_id": "rev-1", "scope_mode": "world", "campaign_id": None}
    recap = {"scope": pin, "source": {"source_artifact_id": "source", "source_revision_id": "source-rev"},
             "evidence_ref_ids": ["recap-evidence"]}
    def assertion(identity, evidence):
        return {"subject_entity_id": identity, "predicate": "dnd5e:name",
                "value": {"kind": "literal", "value": identity.title()},
                "metadata": {"evidence_ref_ids": [evidence]}}

    def pinned_recap(request, principal, expected_pin):
        assert expected_pin.model_dump(mode="json") == pin
        return recap

    monkeypatch.setattr(source, "_published_recap_at_pin", pinned_recap)
    def catalog(scope, principal):
        assert scope.scope_mode == "campaign" and scope.campaign_id == "campaign"
        return {"catalogue": {"entities": [{"entity_id": "included"}, {"entity_id": "unrelated"}],
                              "completeness": {"status": "complete"}},
                "assertions": [assertion("included", "recap-evidence"), assertion("unrelated", "different-evidence")]}

    details = []
    def complete(body, principal):
        details.append(body.request.node_id)
        return {"found": True}

    monkeypatch.setattr(graph, "catalog", catalog)
    monkeypatch.setattr(graph, "complete_object", complete)
    path = "/api/live/native-source-inspection/published-recap/objects"
    payload = {"managed_world_id": "managed", "campaign_id": "campaign", "session_id": "session-1",
               "scope": pin, **recap["source"]}
    assert hosted.client.request("POST", path, json=payload, session="other-session").status_code == 403
    assert hosted.client.request("POST", path, json={**payload, "source_revision_id": "other"}).status_code == 409
    assert hosted.client.request("POST", path, json={**payload, "entity_id": "unrelated"}).status_code == 409
    assert not details
    listing = hosted.client.request("POST", path, json=payload)
    assert listing.status_code == 200, listing.text
    assert listing.json()["objects"] == [{"id": "included", "label": "Included", "ambiguous": False}]
    selected = hosted.client.request("POST", path, json={**payload, "entity_id": "included"})
    assert selected.status_code == 200, selected.text
    assert selected.json() == {"kind": "complete", "detail": {"found": True}}
    assert details == ["included"]


def test_hosted_turn_evidence_checks_owner_and_exact_selectors(hosted, monkeypatch):
    from apps.live_control_server.routes import agent
    from apps.live_control_server.services import agent_source_passages as passages

    turn_id = uuid4()
    calls = []

    def read(*, world_id, turn_id, claim_id, anchor_id, service):
        calls.append((world_id, turn_id, claim_id, anchor_id))
        raise passages.SourcePassageOpenError("source_passage_not_found", 404)

    monkeypatch.setattr(agent, "_verified_world_id", lambda world: world)
    monkeypatch.setattr(passages, "open_saved_turn_graph_evidence", read)
    path = f"/api/live/agent/worlds/managed/conversation/turns/{turn_id}/graph-evidence?claim_id=claim&anchor_id=anchor"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "&anchor_id=foreign").status_code in (403, 422)
    assert not calls
    result = hosted.client.request("GET", path)
    assert result.status_code == 404, result.text
    assert calls == [("managed", turn_id, "claim", "anchor")]


    def recap(*, continuation, **coords):
        calls.append((coords["anchor_id"], continuation))
        raise passages.SourcePassageOpenError("source_passage_not_found", 404)

    monkeypatch.setattr(passages, "open_saved_turn_related_recap", recap)
    assert hosted.client.request("GET", path + "&continuation=invalid").status_code == 422
    recap_path = path.replace("anchor_id=anchor", "anchor_id=dm-context-anchor%3Av2%3Arecap")
    recap_path += "&continuation=recap-page%3Av2%3Asecond"
    result = hosted.client.request("GET", recap_path)
    assert result.status_code == 404, result.text
    assert calls[-1] == ("dm-context-anchor:v2:recap", "recap-page:v2:second")

def test_saved_turn_evidence_withholds_mismatched_native_readback(monkeypatch):
    from unittest.mock import Mock

    from apps.live_control_server.services import agent_source_passages as passages
    from apps.live_control_server.services import agent_turn_service, managed_world_graph_projection

    turn_id = uuid4()
    turn = SimpleNamespace(world_id="managed", turn_id=turn_id, status="completed")
    service = SimpleNamespace(inspect_turn=Mock(return_value=turn))
    target = SimpleNamespace(
        claim_id="claim", anchor_id="anchor", managed_world_id="managed",
        native_world_id="native", binding_version=3, graph_revision="saved-revision",
        source_revision_id="source-revision", source_artifact_id="artifact", evidence_ref_id="reference",
    )
    binding = SimpleNamespace(native_world_id=target.native_world_id, binding_version=3)
    snapshot = SimpleNamespace(world_id=target.native_world_id, revision_id=target.graph_revision)
    result = SimpleNamespace(
        anchor_id=target.anchor_id, source_artifact_id=target.source_artifact_id,
        evidence_ref_id=target.evidence_ref_id, snapshot=snapshot,
    )
    opened = SimpleNamespace(
        result=result, graph_revision=target.graph_revision, source_revision_id=target.source_revision_id,
        source_artifact_id=target.source_artifact_id, evidence_ref_id=target.evidence_ref_id,
    )
    read = Mock(return_value=opened)
    monkeypatch.setattr(agent_turn_service, "_evidence_anchor_open_targets", lambda _: [target])
    monkeypatch.setattr(managed_world_graph_projection, "resolve_managed_world_binding", lambda _: binding)
    from apps.live_control_server.integrations.dungeonmind import world_graph_reads as retained_reads
    monkeypatch.setattr(retained_reads, "direct_services_from_config", lambda _: object())
    monkeypatch.setattr(retained_reads, "read_source_anchor_direct_v2", read)

    selectors = dict(world_id="managed", turn_id=turn_id, claim_id="claim", anchor_id="anchor", service=service)
    assert passages.open_saved_turn_graph_evidence(**selectors) is result
    assert read.call_args.args[1].revision_pin == target.graph_revision
    opened.source_revision_id = "different-revision"
    with pytest.raises(passages.SourcePassageOpenError, match="source_passage_binding_invalid"):
        passages.open_saved_turn_graph_evidence(**selectors)


def test_hosted_action_evidence_checks_owner_and_exact_selectors(hosted, monkeypatch):
    from apps.live_control_server.routes import agent
    from apps.live_control_server.services import agent_source_passages as passages

    action_id = uuid4()
    calls = []

    def read(**coordinates):
        calls.append(coordinates)
        raise passages.SourcePassageOpenError("source_passage_not_found", 404)

    monkeypatch.setattr(agent, "_verified_world_id", lambda world: world)
    monkeypatch.setattr(passages, "open_saved_plan_action_graph_evidence", read)
    path = f"/api/live/agent/worlds/managed/plan-proposals/{action_id}/graph-evidence?claim_id=claim&anchor_id=anchor"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "&continuation=invalid").status_code == 422
    assert not calls
    response = hosted.client.request("GET", path)
    assert response.status_code == 404, response.text
    assert calls == [dict(world_id="managed", action_id=action_id, claim_id="claim", anchor_id="anchor")]


def test_saved_action_evidence_resolves_target_from_exact_plan_action(monkeypatch):
    from unittest.mock import Mock

    from application_state.plan_action_dialogue.service import PlanActionDialogueService
    from apps.live_control_server.models.agent_turn import AgentEvidenceAnchorOpenTargetV1
    from apps.live_control_server.services import agent_source_passages as passages
    from apps.live_control_server.services import plan_action_consultation

    action_id = uuid4()
    action = object()
    target = AgentEvidenceAnchorOpenTargetV1(
        claim_id="claim", anchor_id="anchor", managed_world_id="managed",
        native_world_id="native", binding_version=3, graph_revision="saved-revision",
        source_revision_id="source-revision", source_artifact_id="artifact", evidence_ref_id="reference",
    )
    read = Mock(return_value=action)
    project = Mock(return_value=[target.model_dump(by_alias=True)])
    open_anchor = Mock()
    monkeypatch.setattr(PlanActionDialogueService, "read_prompt_action", read)
    monkeypatch.setattr(plan_action_consultation, "project_plan_action_source_targets", project)
    monkeypatch.setattr(passages, "_open_pinned_evidence_anchor", open_anchor)
    selectors = dict(world_id="managed", action_id=action_id, anchor_id="anchor")

    assert passages.open_saved_plan_action_graph_evidence(**selectors, claim_id="claim") is open_anchor.return_value
    read.assert_called_once_with(world_id="managed", action_id=action_id)
    project.assert_called_once_with(action)
    open_anchor.assert_called_once_with(target)
    with pytest.raises(passages.SourcePassageOpenError, match="source_passage_not_found"):
        passages.open_saved_plan_action_graph_evidence(**selectors, claim_id="other")
    open_anchor.assert_called_once_with(target)


@pytest.mark.parametrize("mutation", ["revision", "native_world", "artifact", "source_revision", "hash", "anchor", "binding", "binding_during_read", "unavailable"])
def test_saved_turn_related_recap_binds_continuation_to_saved_revision(monkeypatch, mutation):
    from unittest.mock import Mock

    from apps.live_control_server.services import agent_source_passages as passages
    from apps.live_control_server.services import agent_turn_service, managed_world_graph_projection

    turn_id = uuid4()
    turn = SimpleNamespace(world_id="managed", turn_id=turn_id, status="completed")
    service = SimpleNamespace(inspect_turn=Mock(return_value=turn))
    target = SimpleNamespace(
        kind="related_recap_context", claim_id="claim", context_anchor_id="dm-context-anchor:v2:recap",
        managed_world_id="managed", native_world_id="native", binding_version=3, graph_revision="saved-revision",
        source_revision_id="source-revision", source_artifact_id="artifact", content_sha256="a" * 64,
    )
    binding = SimpleNamespace(native_world_id="native", binding_version=3)
    descriptor = SimpleNamespace(
        source_artifact_id=target.source_artifact_id, source_revision_id=target.source_revision_id,
        content_sha256=target.content_sha256, context_anchor_id=target.context_anchor_id,
    )
    snapshot = SimpleNamespace(world_id=target.native_world_id, revision_id=target.graph_revision)
    result = SimpleNamespace(context=descriptor, snapshot=snapshot)
    read = Mock(return_value=result)
    monkeypatch.setattr(agent_turn_service, "project_plan_turn_context", lambda *args, **kwargs: SimpleNamespace(source_open_targets=[target]))
    monkeypatch.setattr(managed_world_graph_projection, "resolve_managed_world_binding", lambda _: binding)
    from apps.live_control_server.integrations.dungeonmind import world_graph_reads as retained_reads
    monkeypatch.setattr(retained_reads, "direct_services_from_config", lambda _: object())
    monkeypatch.setattr(retained_reads, "read_recap_context_direct_v2", read)
    continuation = "recap-page:v2:" + "b" * 64 + ":26"
    selectors = dict(
        world_id="managed", turn_id=turn_id, claim_id="claim", anchor_id=target.context_anchor_id,
        service=service, continuation=continuation,
    )

    assert passages.open_saved_turn_related_recap(**selectors) is result
    request = read.call_args.args[1]
    assert (request.revision_pin, request.continuation) == (target.graph_revision, continuation)
    assert (request.world_id, request.context_anchor_id, request.max_chars) == (target.native_world_id, target.context_anchor_id, 12000)
    if mutation == "revision":
        snapshot.revision_id = "different-revision"
    elif mutation == "native_world":
        snapshot.world_id = "different-world"
    elif mutation == "artifact":
        descriptor.source_artifact_id = "different-artifact"
    elif mutation == "source_revision":
        descriptor.source_revision_id = "different-source-revision"
    elif mutation == "hash":
        descriptor.content_sha256 = "f" * 64
    elif mutation == "anchor":
        descriptor.context_anchor_id = "dm-context-anchor:v2:foreign"
    elif mutation == "binding":
        binding.binding_version += 1
    elif mutation == "binding_during_read":
        changed = SimpleNamespace(native_world_id=binding.native_world_id, binding_version=binding.binding_version + 1)
        monkeypatch.setattr(managed_world_graph_projection, "resolve_managed_world_binding", Mock(side_effect=[binding, changed]))
    else:
        read.side_effect = RuntimeError("Authority unavailable")
    expected = "source_passage_unavailable" if mutation == "unavailable" else "source_passage_binding_invalid"
    with pytest.raises(passages.SourcePassageOpenError, match=expected):
        passages.open_saved_turn_related_recap(**selectors)
    assert read.call_count == (1 if mutation == "binding" else 2)


def test_hosted_plan_terminal_diagnostic_reads_owned_action(hosted, monkeypatch):
    from unittest.mock import Mock

    from apps.live_control_server.routes import live
    from apps.live_control_server.services import plan_action_terminal_diagnostic

    read = Mock(return_value={"availability": "unavailable"})
    monkeypatch.setattr(plan_action_terminal_diagnostic, "terminal_diagnostic", read)
    monkeypatch.setattr(live, "get_world_container", lambda world: world)
    action = uuid4()
    path = f"/api/live/world-plan-edit/actions/{action}/terminal-diagnostic?world_id=managed"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "&world_id=foreign").status_code == 403
    read.assert_not_called()
    response = hosted.client.request("GET", path)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    read.assert_called_once_with("managed", action)

    def transfer_during_read(*_args):
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        return {"diagnostic": "Private saved diagnostic"}

    read.side_effect = transfer_during_read
    denied = hosted.client.request("GET", path)
    assert hosted.records["managed"].owner_subject == OTHER_OWNER
    assert denied.status_code == 403, denied.text
    assert "Private saved diagnostic" not in denied.text


def test_hosted_saved_work_plan_reads_exact_turn(hosted, monkeypatch):
    from unittest.mock import Mock

    from apps.live_control_server.routes import conversation_library, conversation_work_plans

    read = Mock(return_value={"status": "review"})
    monkeypatch.setattr(conversation_work_plans.work_plan, "read", read)
    monkeypatch.setattr(conversation_library, "_verified_world_id", lambda world: world)
    conversation, turn = uuid4(), uuid4()
    path = f"/api/live/agent/worlds/managed/conversations/{conversation}/work-plans/{turn}"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "?world_id=foreign").status_code == 403
    read.assert_not_called()
    response = hosted.client.request("GET", path)
    assert response.status_code == 200, response.text
    read.assert_called_once_with("managed", conversation, turn)

    def transfer_during_read(*_args):
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        return {"status": "private work plan"}

    read.side_effect = transfer_during_read
    denied = hosted.client.request("GET", path)
    assert denied.status_code == 403, denied.text
    assert "private work plan" not in denied.text


def test_hosted_saved_work_plan_writes_exact_turn(hosted, monkeypatch):
    from unittest.mock import Mock
    from apps.live_control_server.routes import conversation_library, conversation_work_plans

    save = Mock(return_value={"status": "saved"})
    resume = Mock(return_value={"status": "recorded"})
    monkeypatch.setattr(conversation_work_plans.work_plan, "save", save)
    monkeypatch.setattr(conversation_work_plans.work_plan, "continue_step", resume)
    monkeypatch.setattr(conversation_library, "_verified_world_id", lambda world: world)
    conversation, turn, step, command = uuid4(), uuid4(), uuid4(), uuid4()
    path = f"/api/live/agent/worlds/managed/conversations/{conversation}/work-plans/{turn}"
    for method, route, body, service in (
        ("PUT", path, {"expected_revision": 0, "steps": [{"step_id": str(step), "text": "Review", "selected": True}]}, save),
        ("POST", path + "/continue", {"expected_revision": 1, "step_id": str(step), "command_id": str(command)}, resume),
    ):
        assert hosted.client.request(method, route, json=body, session="other-session").status_code == 403
        assert hosted.client.request(method, route, json=body, origin=None).status_code == 403
        service.assert_not_called()
        response = hosted.client.request(method, route, json=body)
        assert response.status_code == 200, response.text
        assert service.call_args.args[:3] == ("managed", conversation, turn)
        original_owner = hosted.records["managed"]

        def transfer_before_write(*_args, authorize_world):
            hosted.records["managed"] = original_owner.model_copy(
                update={"owner_subject": OTHER_OWNER},
            )
            authorize_world()
            pytest.fail("Work plan write continued after ownership changed")

        service.side_effect = transfer_before_write
        denied = hosted.client.request(method, route, json=body)
        assert hosted.records["managed"].owner_subject == OTHER_OWNER
        assert denied.status_code == 403, denied.text
        hosted.records["managed"] = original_owner

def test_hosted_authoring_identities_require_owned_world(hosted):
    path = "/api/live/native-graph-inspection/authoring-identities"
    scope = {"managed_world_id": "managed", "scope_mode": "world", "campaign_id": None}
    assert hosted.client.request("POST", path, json=scope, session="other-session").status_code == 403
    assert hosted.client.request("POST", path, json=scope, origin=None).status_code == 403
    assert hosted.client.request("POST", path, json={**scope, "scope_mode": "campaign", "campaign_id": "other"}).status_code == 403
    response = hosted.client.request("POST", path, json=scope)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["scope"]["managed_world_id"] == "managed"
    assert isinstance(response.json()["identities"], list)


def test_hosted_relationship_request_uses_owned_world(hosted, monkeypatch):
    from apps.live_control_server.routes import graph_authoring

    calls = []
    def build(root, request, principal):
        calls.append((request.world_id, principal.subject))
        return SimpleNamespace(model_dump=lambda **kwargs: {"worldId": request.world_id})

    monkeypatch.setattr(graph_authoring, "relationship_request", build)
    endpoint = {"node_id": None, "label": "Edge", "kind": "location"}
    body = {
        "world_id": "managed", "document_source": {"documentId": str(uuid4()), "revision": 1,
                                                     "contentSha256": "a" * 64},
        "source": endpoint, "target": {**endpoint, "label": "Mireward"},
        "quote": "Edge is near Mireward.", "predicate": "located_in", "label": "Location", "context": "Recap",
    }
    path = "/api/live/graph-authoring/document-relationship/request"
    assert hosted.client.request("POST", path, json=body, session="other-session").status_code == 403
    assert hosted.client.request("POST", path, json=body, origin=None).status_code == 403
    assert not calls
    response = hosted.client.request("POST", path, json=body)
    assert response.status_code == 200, response.text
    assert calls == [("managed", f"hosted_dms:{OWNER}")]

    def transfer_after_relationship_read(*args):
        result = build(*args)
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        return result

    monkeypatch.setattr(graph_authoring, "relationship_request", transfer_after_relationship_read)
    denied = hosted.client.request("POST", path, json=body)
    assert hosted.records["managed"].owner_subject == OTHER_OWNER
    assert denied.status_code == 403, denied.text
    assert "worldId" not in denied.text


def test_hosted_manual_knowledge_checks_build_source_and_actor(hosted, monkeypatch):
    from apps.live_control_server.routes import graph_authoring
    from apps.live_control_server.services import graph_run_registry, source_artifact_registry, graph_object_authoring_prepare
    from tests.test_graph_object_authoring_prepare import object_proposal

    async def owned_page(subject, document_id):
        assert (subject, document_id) == (OWNER, "build-doc")
        return "managed"

    def dispatch(body, *, authenticated_actor, authorize_world=None):
        assert callable(authorize_world)
        calls.append((body.source_run_id, authenticated_actor))
        raise graph_authoring.GraphObjectAuthoringError("Reached authoring.", code="probe", status_code=409)

    monkeypatch.setenv("DMB_GRAPH_REVIEW_PREPARE_BINDING_KEY", "hosted-manual-history-test-key")
    from apps.live_control_server.services import managed_world_graph_projection
    monkeypatch.setattr(managed_world_graph_projection, "resolve_managed_world_binding", lambda world: SimpleNamespace(
        managed_world_id=world, native_world_id="native-managed", binding_version=1,
    ))
    token = graph_object_authoring_prepare.sign_publication_intent({
        "campaign_id": "managed", "source_run_id": "owned", "world_id": "native-managed",
        "actor": f"hosted_dms:{OWNER}", "publication_binding": {
            "managed_world_id": "managed", "native_world_id": "native-managed", "binding_version": 1,
        },
    })
    calls = []
    monkeypatch.setattr(access, "_owned_build_page", owned_page)
    monkeypatch.setattr(graph_run_registry, "get_extraction_run", lambda run: SimpleNamespace(
        source_artifact_id=run, source_domain="worldbuilding",
    ))
    monkeypatch.setattr(source_artifact_registry, "get_source_artifact", lambda artifact: SimpleNamespace(
        source_domain="worldbuilding", workspace_document_id="build-doc",
        world_id="managed" if artifact == "owned" else "foreign",
    ))
    assert not hasattr(graph_object_authoring_prepare, "prepare_graph_object_authoring_write")
    monkeypatch.setattr(graph_authoring, "recover_classic_graph_review_receipt", dispatch)
    payload = {"worldId": "managed", "campaignId": "managed", "sourceRunId": "owned", "proposals": [object_proposal()]}
    for phase in ("prepare", "commit"):
        path = f"/api/live/graph-authoring/{phase}"
        body = {**payload, "confirmToken": token, "currentOverlayToken": "overlay"} if phase == "commit" else payload
        assert hosted.client.request("POST", path, json=body, session="other-session").status_code == 403
        assert hosted.client.request("POST", path, json={**body, "sourceRunId": "foreign"}).status_code == 403
        response = hosted.client.request("POST", path, json=body)
        assert response.status_code == (410 if phase == "prepare" else 409), response.text
        if phase == "prepare":
            assert response.json()["detail"]["code"] == "classic_manual_prepare_retired"
    assert calls == [("owned", f"hosted_dms:{OWNER}")]

    malformed = {**payload, "proposals": "invalid"}
    # The existing hosted resolver validates the packet before route dispatch
    # and maps malformed authority scope to denial, not local FastAPI422.
    assert hosted.client.request("POST", "/api/live/graph-authoring/prepare", json=malformed).status_code == 403
    assert hosted.client.request("POST", "/api/live/graph-authoring/prepare", json=malformed, session="other-session").status_code == 403

    def transfer_before_receipt(_body, *, authenticated_actor, authorize_world):
        assert authenticated_actor == f"hosted_dms:{OWNER}"
        hosted.records["managed"] = hosted.records["managed"].model_copy(update={"owner_subject": OTHER_OWNER})
        return graph_authoring.GraphObjectAuthoringCommitResponse(committed=True, campaign_id="managed", published_revision_id="private-receipt")
    monkeypatch.setattr(graph_authoring, "recover_classic_graph_review_receipt", transfer_before_receipt)
    response = hosted.client.request("POST", "/api/live/graph-authoring/commit", json={**payload, "confirmToken": token, "currentOverlayToken": "overlay"})
    assert response.status_code == 403
    assert "private-receipt" not in response.text


def test_hosted_build_review_binds_world_and_action(hosted, monkeypatch):
    from unittest.mock import Mock

    from application_state.errors import ApplicationStateNotFoundError
    from apps.live_control_server.routes import agent, build_proposal_reviews

    service = Mock()
    service.get.side_effect = ApplicationStateNotFoundError("Proposal not found")
    service.execute.side_effect = ApplicationStateNotFoundError("Proposal not found")
    monkeypatch.setattr(build_proposal_reviews, "BuildProposalReviewService", lambda **kwargs: service)
    graph_service = Mock()
    graph_service.get.side_effect = ApplicationStateNotFoundError("Graph proposal not found")
    monkeypatch.setattr(build_proposal_reviews, "BuildGraphReferenceReviewService", lambda: graph_service)
    monkeypatch.setattr(agent, "_verified_world_id", lambda world: world)
    action = uuid4()
    path = f"/api/live/agent/worlds/managed/build-proposals/{action}/review"
    body = {"operation": "open", "expected_revision": 0}
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("POST", path, json=body, origin=None).status_code == 403
    assert hosted.client.request("POST", path + "?world_id=foreign", json=body).status_code == 403
    service.get.assert_not_called()
    service.execute.assert_not_called()
    service.original_editor_json.assert_not_called()
    assert hosted.client.request("GET", path).status_code == 404
    service.get.assert_called_once_with("managed", action)
    assert hosted.client.request("POST", path, json=body).status_code == 404
    world, saved_action, command = service.execute.call_args.args
    assert (world, saved_action, command.operation) == ("managed", action, "open")

    owner_record = hosted.records["managed"]

    def transfer_during_read(*_args):
        hosted.records["managed"] = owner_record.model_copy(update={"owner_subject": OTHER_OWNER})
        return {"review": "Private Build proposal"}

    service.get.side_effect = transfer_during_read
    denied = hosted.client.request("GET", path)
    assert denied.status_code == 403, denied.text
    assert "Private Build proposal" not in denied.text
    hosted.records["managed"] = owner_record

    def transfer_before_write(*_args, authorize_world):
        hosted.records["managed"] = owner_record.model_copy(update={"owner_subject": OTHER_OWNER})
        authorize_world()
        pytest.fail("Build review write continued after ownership changed")

    service.execute.side_effect = transfer_before_write
    denied = hosted.client.request("POST", path, json=body)
    assert hosted.records["managed"].owner_subject == OTHER_OWNER
    assert denied.status_code == 403, denied.text


def test_hosted_command_resolution_binds_world_actor_and_pointer(hosted, monkeypatch):
    from unittest.mock import Mock

    from application_state.errors import ApplicationStateConflictError
    from apps.live_control_server.routes import agent

    service = Mock()
    service.resolve_new_conversation.side_effect = ApplicationStateConflictError("fixture")
    service.get_command_resolution.return_value = None
    monkeypatch.setattr(agent, "_conversation_service", lambda _: service)
    command, operation = str(uuid4()), str(uuid4())
    path = f"/api/live/agent/worlds/managed/conversation/commands/{command}"
    original = {"world_id": "managed", "command_id": command, "expected_pointer_revision": 2,
                "expected_active_conversation_id": None}
    body = {"original_command": original, "resolution_operation_id": operation,
            "expected_current_pointer_revision": 3, "expected_current_active_conversation_id": None}
    assert hosted.client.request("POST", path + "/resolve", json=body, session="other-session").status_code == 403
    assert hosted.client.request("POST", path + "/resolve", json={**body, "original_command": {
        **original, "command_id": str(uuid4()),
    }}).status_code == 422
    service.resolve_new_conversation.assert_not_called()
    response = hosted.client.request("POST", path + "/resolve", json=body)
    assert response.status_code == 409, response.text
    assert service.resolve_new_conversation.call_args.kwargs["actor"] == "hosted_dms:synthetic-owner-alpha"

    query = "?original_pointer_revision=2&original_active_conversation_id=null&current_pointer_revision=3&current_active_conversation_id=null"
    receipt = path + f"/resolutions/{operation}" + query
    assert hosted.client.request("GET", receipt, session="other-session").status_code == 403
    assert hosted.client.request("GET", receipt + "&current_pointer_revision=4").status_code == 422
    service.get_command_resolution.assert_not_called()
    response = hosted.client.request("GET", receipt)
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "absent"
    assert service.get_command_resolution.call_args.args[0].expected_current_pointer_revision == 3

    def transfer_during_read(*_args):
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        return None

    service.get_command_resolution.side_effect = transfer_during_read
    denied = hosted.client.request("GET", receipt)
    assert hosted.records["managed"].owner_subject == OTHER_OWNER
    assert denied.status_code == 403, denied.text


def test_hosted_recap_name_review_requires_world_owner_and_origin(hosted, monkeypatch):
    from unittest.mock import Mock

    from apps.live_control_server.routes import recap_ingest
    from apps.live_control_server.services import recap_name_review

    scope = SimpleNamespace(managed_world_id="managed", campaign_id="campaign")
    monkeypatch.setattr(recap_ingest, "_request_recap_context", lambda _: scope)
    review = Mock(return_value=(None, None, {"schema": "dmb_recap_name_review_v1"}))
    monkeypatch.setattr(recap_name_review, "prepare_name_review", review)
    path = "/api/live/recap-name-review"
    body = {"operation": "generate_recap_memory", "managed_world_id": "managed",
            "campaign_id": "campaign", "session": 22, "raw_text": "A keeper scouts Mireward."}
    assert hosted.client.request("POST", path, json=body, session="other-session").status_code == 403
    assert hosted.client.request("POST", path, json=body, origin="https://outside.example").status_code == 403
    assert hosted.client.request("POST", path + "?world_id=foreign", json=body).status_code == 403
    review.assert_not_called()
    response = hosted.client.request("POST", path, json=body)
    assert response.status_code == 200, response.text
    review.assert_called_once_with(body["raw_text"], scope, session_id="session-22")

    def transfer_during_review(*_args, **_kwargs):
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        return None, None, {"name": "Private recap name"}

    review.side_effect = transfer_during_review
    denied = hosted.client.request("POST", path, json=body)
    assert hosted.records["managed"].owner_subject == OTHER_OWNER
    assert denied.status_code == 403, denied.text
    assert "Private recap name" not in denied.text


def test_hosted_threat_hydration_requires_exact_owned_world(hosted, monkeypatch):
    from apps.live_control_server.routes import threat_query_hydration

    calls = []

    def hydrate(body, *, root, managed_world):
        assert managed_world
        calls.append((body.world_id, body.revision_pin))
        return SimpleNamespace(model_dump=lambda **_: {"worldId": body.world_id})

    monkeypatch.setattr(threat_query_hydration, "query_threats_with_hydration", hydrate)
    path = "/api/live/threats/query-hydration"
    body = {"worldId": "managed", "scopeMode": "world", "campaignId": None,
            "revisionPin": "rev:exact", "queryText": "Threat"}
    assert hosted.client.request("POST", path, json=body, session="other-session").status_code == 403
    assert hosted.client.request("POST", path, json={**body, "worldId": "foreign"}).status_code == 403
    assert hosted.client.request("POST", path, json={
        **body, "scopeMode": "campaign", "campaignId": "campaign",
    }).status_code == 403
    assert calls == []
    result = hosted.client.request("POST", path, json=body)
    assert result.status_code == 200, result.text
    assert result.json() == {"worldId": "managed"}
    assert calls == [("managed", "rev:exact")]


@pytest.mark.parametrize("change", ["owner", "binding"])
def test_hosted_saved_recap_run_uses_frozen_world_binding(hosted, monkeypatch, change):
    from apps.live_control_server.models.extract_promote import ExactRunReviewPackage
    from apps.live_control_server.routes import extract_promote
    from apps.live_control_server.services import graph_run_registry, source_artifact_registry

    owned = access._owned_world("synthetic-owner-alpha", "managed")
    binding = owned.native_graph_binding
    scope = {"managed_world_id": "managed", "native_world_id": binding.native_world_id,
             "binding_version": binding.binding_version, "campaign_id": "campaign"}
    run = SimpleNamespace(
        run_id="saved", source_domain="recap", source_artifact_id="source", campaign_id="campaign",
        lineage={"world_campaign_ingest_context": scope},
        model_dump=lambda **_: {"run_id": "saved", "source_domain": "recap"},
    )
    artifact = SimpleNamespace(
        source_domain="recap", world_id=binding.native_world_id, campaign_id="campaign",
        workspace_document_id="document", workspace_document_revision=1,
        content_sha256="a" * 64, source_artifact_id="source",
    )

    async def owned_document(subject, document_id):
        assert subject == "synthetic-owner-alpha"
        return "managed" if document_id == "document" else "foreign"

    monkeypatch.setattr(access, "_owned_build_page", owned_document)
    monkeypatch.setattr(graph_run_registry, "get_extraction_run", lambda _: run)
    monkeypatch.setattr(source_artifact_registry, "get_source_artifact", lambda _: artifact)
    path = "/api/live/graph-preview/extraction-runs/saved"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "?managed_world_id=managed").status_code == 403
    result = hosted.client.request("GET", path)
    assert result.status_code == 200, result.text
    assert result.headers["cache-control"] == "no-store"
    assert result.json()["run_id"] == "saved"
    context_path = path + "/build-context"
    assert hosted.client.request("GET", context_path, session="other-session").status_code == 403
    context = hosted.client.request("GET", context_path)
    assert context.status_code == 200, context.text
    assert context.json()["document_id"] == "document"
    artifact.workspace_document_id = "other-document"
    assert hosted.client.request("GET", context_path).status_code == 403
    artifact.workspace_document_id = "document"

    calls = []

    def review(run_id):
        calls.append(run_id)
        return ExactRunReviewPackage(
            run_id=run_id, source_domain="recap", source_artifact_id="source",
            source_revision_id="revision", source_prose="Saved recap.",
        )

    monkeypatch.setattr(extract_promote, "get_exact_run_review_package", review)
    review_path = "/api/live/extract-promote/runs/saved/review-package"
    assert hosted.client.request("GET", review_path, session="other-session").status_code == 403
    assert calls == []
    response = hosted.client.request("GET", review_path)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["sourceProse"] == "Saved recap."
    scope["binding_version"] += 1
    assert hosted.client.request("GET", review_path).status_code == 403
    assert calls == ["saved"]
    assert hosted.client.request("GET", path).status_code == 403

    scope["binding_version"] -= 1

    def change_authority_while_building_response(**_kwargs):
        record = hosted.records["managed"]
        if change == "owner":
            update = {"owner_subject": OTHER_OWNER}
        else:
            replacement = binding.model_copy(update={"binding_version": binding.binding_version + 1})
            update = {"native_graph_binding": replacement}
        hosted.records["managed"] = record.model_copy(update=update)
        return {"run_id": "saved", "title": "Private recap metadata"}

    def transfer_during_review(run_id):
        package = review(run_id)
        change_authority_while_building_response()
        return package

    monkeypatch.setattr(extract_promote, "get_exact_run_review_package", transfer_during_review)
    denied = hosted.client.request("GET", review_path)
    assert denied.status_code == 403, denied.text
    assert "Saved recap." not in denied.text
    hosted.records["managed"] = owned

    run.model_dump = change_authority_while_building_response
    denied = hosted.client.request("GET", path)
    assert denied.status_code == 403, denied.text
    assert "Private recap metadata" not in denied.text
    hosted.records["managed"] = owned
    denied = hosted.client.request("GET", context_path)
    assert denied.status_code == 403, denied.text
    assert "Private recap metadata" not in denied.text



def test_hosted_evidence_correction_requires_exact_owned_parent(hosted, monkeypatch):
    from unittest.mock import Mock

    from apps.live_control_server.routes import extract_promote

    digest = "a" * 64

    async def owned(subject, run_id):
        assert run_id == "saved-run"
        access._owned_world(subject, "managed")
        return "managed", SimpleNamespace(source_artifact_id="source", content_sha256=digest)

    correct = Mock(side_effect=extract_promote.ExtractPromoteError("fixture", code="fixture", status_code=409))
    monkeypatch.setattr(access, "_owned_worldbuilding_extraction", owned)
    monkeypatch.setattr(extract_promote, "correct_exact_run_evidence", correct)
    path = "/api/live/extract-promote/runs/saved-run/evidence-corrections"
    body = {
        "parentRunId": "saved-run", "expectedParentRevision": 1, "worldId": "managed",
        "sourceArtifactId": "source", "sourceSha256": digest, "spanIndexSha256": digest,
        "parentCandidateSha256": digest,
        "corrections": [{"assertionId": "assertion", "evidenceIndex": 0, "expectedRefSha256": digest,
                         "parts": [{"sourceSpanRefId": "span",
                                    "quoteAssignments": [{"originalQuoteIndex": 0, "replacementQuote": "Fixture"}]}]}],
    }
    assert hosted.client.request("POST", path, json=body, session="other-session").status_code == 403
    assert hosted.client.request("POST", path, json={**body, "parentRunId": "other"}).status_code == 403
    assert hosted.client.request("POST", path, json={**body, "sourceArtifactId": "other"}).status_code == 403
    correct.assert_not_called()
    response = hosted.client.request("POST", path, json=body)
    assert response.status_code == 409, response.text
    assert correct.call_args.args[0].parent_run_id == "saved-run"

    persisted = Mock()

    def transfer_before_write(_request, *, authorize_write):
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        authorize_write()
        persisted()

    correct.side_effect = transfer_before_write
    denied = hosted.client.request("POST", path, json=body)
    assert denied.status_code == 403, denied.text
    persisted.assert_not_called()


def test_hosted_frozen_source_spans_checks_owned_run_before_read(hosted, monkeypatch):
    from unittest.mock import Mock

    from apps.live_control_server.routes import extract_promote
    from apps.live_control_server.services import graph_run_registry, source_artifact_registry, workspace_document_registry

    source = SimpleNamespace(
        source_domain="worldbuilding", workspace_document_id=str(uuid4()), world_id="managed",
    )
    monkeypatch.setattr(graph_run_registry, "get_extraction_run",
                        lambda _: SimpleNamespace(source_domain="worldbuilding", source_artifact_id="source"))
    monkeypatch.setattr(source_artifact_registry, "get_source_artifact", lambda _: source)
    monkeypatch.setattr(workspace_document_registry, "get_workspace_document",
                        lambda *_: SimpleNamespace(kind="worldbuilding_source", world_id="managed"))
    read = Mock(side_effect=extract_promote.ExtractPromoteError("fixture", code="fixture", status_code=409))
    monkeypatch.setattr(extract_promote, "get_worldbuilding_frozen_spans", read)
    path = "/api/live/extract-promote/runs/saved-run/frozen-source-spans"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    source.world_id = "foreign"
    assert hosted.client.request("GET", path).status_code == 403
    read.assert_not_called()
    source.world_id = "managed"
    response = hosted.client.request("GET", path)
    assert response.status_code == 409, response.text
    read.assert_called_once_with("saved-run")

    def transfer_during_projection(**_kwargs):
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        return {"spans": [{"paragraphText": "Private frozen source"}]}

    read.side_effect = None
    read.return_value = SimpleNamespace(world_id="managed", model_dump=transfer_during_projection)
    denied = hosted.client.request("GET", path)
    assert denied.status_code == 403, denied.text
    assert "Private frozen source" not in denied.text


def test_hosted_plan_options_recheck_owner_after_read(hosted, monkeypatch):
    from apps.live_control_server.routes import workspace_documents

    def transfer_during_read(world_id):
        hosted.records[world_id] = hosted.records[world_id].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        row = SimpleNamespace(document_id="one", title="Private title", revision=1)
        return SimpleNamespace(world_id=world_id, records=[row])

    monkeypatch.setattr(workspace_documents, "get_world_plan_options", transfer_during_read)
    denied = hosted.client.request("GET", "/api/live/workspace-documents/world-plans?world_id=managed")
    assert denied.status_code == 403, denied.text
    assert "Private title" not in denied.text


@pytest.mark.parametrize("path", [access.BUILD_PAGE_INVENTORY_PATH, "/api/live/workspace-documents/world-plans/page"])
def test_document_inventory_owner_projection(hosted, monkeypatch, path):
    def forbidden(*args):
        pytest.fail("inventory authorization loaded full World metadata")

    monkeypatch.setattr(catalog, "get_world", forbidden)
    monkeypatch.setattr(workspace_documents, "list_workspace_documents", lambda *a, **kw: [])
    monkeypatch.setattr(workspace_documents, "list_world_owned_plans_v2",
                        lambda *a, **kw: SimpleNamespace(world_id="managed", records=[]))
    hosted.catalog_reads.clear()
    result = hosted.client.request("GET", path + "?world_id=managed&title_query=Warehouse")
    assert result.status_code == 200, result.text
    assert result.headers["cache-control"] == "no-store"
    assert hosted.catalog_reads == ["managed"] * 3


@pytest.mark.parametrize("committed", [True, False])
def test_draft_adventure_title_refuses_existing_body(monkeypatch, committed):
    from contextlib import nullcontext
    from application_state.content import service
    from application_state.errors import ApplicationStateConflictError

    record = SimpleNamespace(kind="plan", world_id="managed", status="active", object_revision=2,
                             current_revision_id=uuid4() if committed else None)
    monkeypatch.setattr(service, "checked_unit_of_work", nullcontext)
    monkeypatch.setattr(service.repo, "lock_work_object", lambda *_: record)
    monkeypatch.setattr(service.repo, "get_working_copy", lambda *_: object())
    with pytest.raises(ApplicationStateConflictError, match="no longer an empty draft"):
        service.update_plan_metadata(str(uuid4()), title="After", expected_revision=2, draft_title_only=True)


def test_hosted_draft_adventure_title(hosted, monkeypatch):
    from apps.live_control_server.routes import workspace_documents as routes
    from apps.live_control_server.services import workspace_document_registry as registry

    document_id = "81234567-1111-4111-8111-111111111111"
    record = registry.WorldOwnedPlanRecordV2(
        document_id=document_id, world_id="managed", title="Before",
        created_at="2026-01-01T00:00:00Z", updated_at="2026-01-01T00:00:00Z",
    )
    calls = []

    def update(root, key, **kwargs):
        assert kwargs["draft_title_only"]
        kwargs["authorize_world"](record.world_id)
        calls.append((key, kwargs["title"], kwargs["expected_revision"]))
        return record.model_copy(update={"title": kwargs["title"], "revision": 2})

    monkeypatch.setattr(routes, "get_workspace_document", lambda *_: record)
    monkeypatch.setattr(registry, "get_workspace_document", lambda *_: record)
    monkeypatch.setattr(routes, "update_workspace_document_metadata", update)
    path = f"/api/live/workspace-documents/{document_id}"
    body = {"world_id": "managed", "title": "After", "expected_revision": 1}
    assert hosted.client.request("PATCH", path, session="other-session", json=body).status_code == 403
    for change in ({"world_id": "foreign"}, {"expected_revision": 0}, {"title": " "}, {"target_session": 1}):
        assert hosted.client.request("PATCH", path, json={**body, **change}).status_code == 403
    record.content_status = "committed"
    assert hosted.client.request("PATCH", path, json=body).status_code == 403
    record.content_status = "draft"
    assert not calls
    result = hosted.client.request("PATCH", path, json=body)
    assert result.status_code == 200, result.text
    assert result.json()["title"] == "After"
    assert calls == [(document_id, "After", 1)]


def test_hosted_plan_inventory_page_authorizes_world_and_cursor(hosted, monkeypatch):
    from apps.live_control_server.routes import workspace_documents

    calls = []

    def inventory(_root, *, world_id, limit, before, title_query=None):
        calls.append((world_id, limit, before, title_query))
        return SimpleNamespace(world_id=world_id, records=[])

    monkeypatch.setattr(workspace_documents, "list_world_owned_plans_v2", inventory)
    path = "/api/live/workspace-documents/world-plans/page?world_id=managed"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path.replace("=managed", "=foreign")).status_code == 403
    assert hosted.client.request("GET", path + "&before_document_id=missing-time").status_code == 403
    assert hosted.client.request("GET", path + "&limit=2&limit=3").status_code == 403
    assert calls == []
    result = hosted.client.request("GET", path + "&limit=2")
    assert result.status_code == 200, result.text
    assert calls == [("managed", 3, None, None)]
    assert hosted.client.request("GET", path + "&title_query=Warehouse&limit=2").status_code == 200
    assert calls[-1] == ("managed", 3, None, "Warehouse")
    assert hosted.client.request("GET", path + "&title_query=one&title_query=two").status_code == 403

    def transfer_during_inventory(*args, **kwargs):
        result = inventory(*args, **kwargs)
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        return result

    monkeypatch.setattr(workspace_documents, "list_world_owned_plans_v2", transfer_during_inventory)
    denied = hosted.client.request("GET", path + "&limit=2")
    assert denied.status_code == 403, denied.text
    assert calls == [("managed", 3, None, None), ("managed", 3, None, "Warehouse"), ("managed", 3, None, None)]


def test_hosted_worldbuilding_review_context_binds_exact_source(hosted, monkeypatch):
    from apps.live_control_server.services import native_recap_preparation

    async def owned_extraction(subject, run_id):
        assert subject == "synthetic-owner-alpha"
        assert run_id == "saved-run"
        return "managed", SimpleNamespace(source_artifact_id="saved-source", content_sha256="a" * 64)

    monkeypatch.setattr(access, "_owned_worldbuilding_extraction", owned_extraction)
    calls = []

    def review(body, principal):
        calls.append((body.run_id, principal.managed_world_id))
        return {"context": "verified"}

    monkeypatch.setattr(native_recap_preparation, "worldbuilding_review_context", review)
    path = "/api/live/extract-promote/native-worldbuilding-context"
    body = {"managed_world_id": "managed", "run_id": "saved-run",
            "source_artifact_id": "saved-source", "source_sha256": "a" * 64}
    assert hosted.client.request("POST", path, json={**body, "source_sha256": "b" * 64}).status_code == 403
    assert hosted.client.request("POST", path, json={**body, "managed_world_id": "foreign"}).status_code == 403
    assert hosted.client.request("POST", path + "?world_id=managed", json=body).status_code == 403
    assert calls == []
    result = hosted.client.request("POST", path, json=body)
    assert result.status_code == 200, result.text
    assert result.json() == {"context": "verified"}
    assert calls == [("saved-run", "managed")]


def test_hosted_extraction_coverage_requires_owned_document_and_matching_result(hosted, monkeypatch):
    from apps.live_control_server.models.worldbuilding_publication_coverage import WorldbuildingPublicationCoverage
    from apps.live_control_server.services import (
        graph_run_registry, source_artifact_registry, workspace_document_registry,
        worldbuilding_publication_coverage,
    )

    document_id = "00000000-0000-4000-8000-000000000001"
    monkeypatch.setattr(workspace_document_registry, "get_workspace_document",
                        lambda *_: SimpleNamespace(kind="worldbuilding_source", world_id="managed"))
    monkeypatch.setattr(graph_run_registry, "get_extraction_run",
                        lambda run_id: SimpleNamespace(source_artifact_id=run_id, source_domain="worldbuilding"))
    monkeypatch.setattr(source_artifact_registry, "get_source_artifact",
                        lambda artifact: SimpleNamespace(source_domain="worldbuilding",
                            workspace_document_id=document_id, world_id="foreign" if artifact == "foreign" else "managed"))
    calls = []

    def read(run_id):
        calls.append(run_id)
        world_id = "foreign" if run_id == "mismatch" else "managed"
        return WorldbuildingPublicationCoverage(
            run_id=run_id, managed_world_id=world_id, native_world_id="native",
            revision_id="rev:head", source_artifact_id="artifact", source_revision_id="source",
            status="not_published", scanned_revision_count=1,
        )

    monkeypatch.setattr(worldbuilding_publication_coverage, "get_worldbuilding_publication_coverage", read)
    base = "/api/live/extract-promote/runs"
    path = f"{base}/owned/worldbuilding-publication-coverage"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", f"{base}/foreign/worldbuilding-publication-coverage").status_code == 403
    assert hosted.client.request("GET", path + "?world_id=foreign").status_code >= 400
    assert calls == []
    result = hosted.client.request("GET", path)
    assert result.status_code == 200, result.text
    assert result.json()["managedWorldId"] == "managed"
    assert hosted.client.request("GET", f"{base}/mismatch/worldbuilding-publication-coverage").status_code == 403
    assert calls == ["owned", "mismatch"]


def test_hosted_worldbuilding_plan_prepare_checks_exact_run(hosted, monkeypatch):
    """Retirement keeps both the original owner gate and a late transfer fence."""
    from apps.live_control_server.services import worldbuilding_graph_publication as service

    async def owned_extraction(subject, run_id):
        world = "managed" if run_id == "owned" else "foreign"
        access._owned_world(subject, world)
        return world, SimpleNamespace(source_artifact_id="saved-source")
    monkeypatch.setattr(access, "_owned_worldbuilding_extraction", owned_extraction)
    monkeypatch.setattr(service, "prepare_worldbuilding",
                        lambda *a, **k: pytest.fail("Retired classic preparation dispatched"))
    path = "/api/live/extract-promote/worldbuilding/prepare"
    body = {"runId": "owned", "expectedParentRevisionId": "rev:head",
            "dispositions": [{"assertionId": "candidate", "decision": "defer"}]}
    assert hosted.client.request("POST", path, json=body, session="other-session").status_code == 403
    assert hosted.client.request("POST", path, json={**body, "runId": "foreign"}).status_code == 403
    response = hosted.client.request("POST", path, json=body)
    assert response.status_code == 410, response.text
    assert response.json()["code"] == "classic_worldbuilding_prepare_retired"

    async def transfer_after_gate(subject, run_id):
        access._owned_world(subject, "managed")
        hosted.records["managed"] = hosted.records["managed"].model_copy(update={"owner_subject": OTHER_OWNER})
        return "managed", SimpleNamespace(source_artifact_id="saved-source")
    monkeypatch.setattr(access, "_owned_worldbuilding_extraction", transfer_after_gate)
    denied = hosted.client.request("POST", path, json=body)
    assert denied.status_code == 403, denied.text


def _hosted_original_worldbuilding_plan(hosted, monkeypatch):
    from tests.test_cutover_worldbuilding_authority_port import (
        _immutable_worldbuilding_plan, _reseal_immutable_worldbuilding_plan,
    )
    from apps.live_control_server.services import managed_world_graph_projection
    record = access._owned_world(OWNER, "managed")
    current = record.native_graph_binding
    plan = _immutable_worldbuilding_plan(monkeypatch)
    plan.world_id = current.native_world_id
    plan.publication_binding.managed_world_id = "managed"
    plan.publication_binding.native_world_id = current.native_world_id
    plan.publication_binding.binding_version = current.binding_version
    plan = _reseal_immutable_worldbuilding_plan(plan)
    def binding(world):
        record = hosted.records[world]
        current = record.native_graph_binding
        return SimpleNamespace(managed_world_id=record.world_id, native_world_id=current.native_world_id,
                               binding_version=current.binding_version)
    monkeypatch.setattr(managed_world_graph_projection, "resolve_managed_world_binding", binding)
    return plan


def test_hosted_worldbuilding_plan_confirm_checks_native_and_managed_ids(hosted, monkeypatch):
    from apps.live_control_server.routes import extract_promote
    plan = _hosted_original_worldbuilding_plan(hosted, monkeypatch)
    payload = plan.model_dump(mode="json", by_alias=True)
    calls = []
    def forbidden(*args, **kwargs):
        pytest.fail("historical Worldbuilding confirm opened run/artifact/Page")
    monkeypatch.setattr(access, "_owned_worldbuilding_extraction", forbidden)
    def confirm(body, *, authorize_write):
        authorize_write()
        calls.append(body.plan.world_id)
        raise extract_promote.ExtractPromoteError("fixture reached", code="fixture", status_code=409)
    monkeypatch.setattr(extract_promote, "confirm_worldbuilding", confirm)
    path = "/api/live/extract-promote/worldbuilding/confirm"
    assert hosted.client.request("POST", path, json={"plan": payload}, session="other-session").status_code == 403
    assert hosted.client.request("POST", path, json={"plan": {**payload, "worldId": "another-native"}}).status_code == 403
    assert calls == []
    result = hosted.client.request("POST", path, json={"plan": payload})
    assert result.status_code == 409, result.text
    assert calls == [plan.world_id]
    def confirm_after_transfer(body, *, authorize_write):
        hosted.records["managed"] = hosted.records["managed"].model_copy(update={"owner_subject": OTHER_OWNER})
        authorize_write()
        pytest.fail("private receipt disclosed after transfer")
    monkeypatch.setattr(extract_promote, "confirm_worldbuilding", confirm_after_transfer)
    denied = hosted.client.request("POST", path, json={"plan": payload})
    assert denied.status_code == 403, denied.text
    assert calls == [plan.world_id]


@pytest.mark.parametrize("late", [False, True])
def test_hosted_worldbuilding_current_binding_version_fences_receipt(hosted, monkeypatch, late):
    from apps.live_control_server.routes import extract_promote
    plan = _hosted_original_worldbuilding_plan(hosted, monkeypatch)
    def change_version():
        record = hosted.records["managed"]
        hosted.records["managed"] = record.model_copy(update={"native_graph_binding":
            record.native_graph_binding.model_copy(update={"binding_version": plan.publication_binding.binding_version + 1})})
    calls = []
    def confirm(body, *, authorize_write):
        authorize_write()
        calls.append("receipt")
        change_version()
        return SimpleNamespace(model_dump=lambda **_: {"private": "original-receipt"})
    monkeypatch.setattr(extract_promote, "confirm_worldbuilding", confirm)
    monkeypatch.setattr(access, "_owned_worldbuilding_extraction",
                        lambda *a, **k: pytest.fail("historical confirm opened mutable source"))
    if not late:
        change_version()
    response = hosted.client.request("POST", "/api/live/extract-promote/worldbuilding/confirm",
                                     json={"plan": plan.model_dump(mode="json", by_alias=True)})
    assert response.status_code == 403, response.text
    assert "original-receipt" not in response.text
    assert calls == (["receipt"] if late else [])


def test_hosted_native_publication_uses_world_owner_for_both_steps(hosted, monkeypatch):
    from apps.live_control_server.services import native_recap_preparation

    calls = []

    def prepare(body, principal):
        calls.append(("prepare", body.managed_world_id, principal.subject))
        return {"prepared": True}

    def confirm(body, principal):
        calls.append(("confirm", body.envelope.review.managed_world_id, principal.subject))
        return {"confirmed": True}

    monkeypatch.setattr(native_recap_preparation, "prepare", prepare)
    monkeypatch.setattr(native_recap_preparation, "confirm", confirm)
    review = {
        "managed_world_id": "managed", "run_id": "run", "expected_run_revision": 2,
        "candidate_sha256": "a" * 64, "expected_parent_revision_id": "rev:head",
        "expected_source_authority_epoch": 1, "selections": [],
        "workspace_document_id": "document", "workspace_document_revision": 1,
    }
    confirmation = {
        "envelope": {
            "purpose": "dmb_native_worldbuilding_confirm_v1", "producer": "dungeonbuddy:reviewed-worldbuilding",
            "principal": "hosted_dms:synthetic-owner-alpha", "binding": {"scope": "fixture"},
            "parent_context": {"source_epoch": 1}, "review": review, "prepared_change_id": "fixture",
            "prepared_digest": "b" * 64, "expires_at": "2030-01-01T00:00:00Z",
        },
        "prepared": {}, "token": "fixture",
    }
    for step, body in (("prepare", review), ("confirm", confirmation)):
        path = f"/api/live/extract-promote/native-{step}"
        assert hosted.client.request("POST", path, json=body, session="other-session").status_code == 403
        assert hosted.client.request("POST", path, json=body, origin="https://outside.invalid").status_code == 403
        result = hosted.client.request("POST", path, json=body)
        assert result.status_code == 200, result.text
    assert calls == [(step, "managed", "hosted_dms:synthetic-owner-alpha") for step in ("prepare", "confirm")]

    def prepare_after_transfer(_body, _principal):
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        return {"private": "Signed review contents"}

    monkeypatch.setattr(native_recap_preparation, "prepare", prepare_after_transfer)
    denied = hosted.client.request("POST", "/api/live/extract-promote/native-prepare", json=review)
    assert denied.status_code == 403, denied.text
    assert "Signed review contents" not in denied.text


def test_hosted_recap_candidate_correction_checks_world_and_parent(hosted, monkeypatch):
    from apps.live_control_server.routes import extract_promote
    from apps.live_control_server.services import exact_run_candidate_projection

    monkeypatch.setattr(exact_run_candidate_projection, "build_exact_run_candidate_projection", lambda *_: None)
    calls = []

    def correct(body, *, authorize_write):
        authorize_write()
        calls.append(body.parent_run_id)
        raise extract_promote.ExtractPromoteError("fixture reached", code="fixture", status_code=409)

    monkeypatch.setattr(extract_promote, "correct_recap_candidate", correct)
    path = "/api/live/extract-promote/runs/saved/recap-candidate-corrections?managed_world_id=managed"
    body = {"parentRunId": "saved", "parentCandidateSha256": "a" * 64, "omittedEdgeIds": ["edge"]}
    assert hosted.client.request("POST", path, json=body, session="other-session").status_code == 403
    assert hosted.client.request("POST", path.replace("=managed", "=foreign"), json=body).status_code == 403
    assert hosted.client.request("POST", path, json={**body, "parentRunId": "other"}).status_code == 422
    assert calls == []
    response = hosted.client.request("POST", path, json=body)
    assert response.status_code == 409, response.text
    assert calls == ["saved"]

    origin = hosted.records["managed"]
    for replacement in (
        origin.model_copy(update={"owner_subject": OTHER_OWNER}),
        origin.model_copy(update={"native_graph_binding": origin.native_graph_binding.model_copy(
            update={"binding_version": origin.native_graph_binding.binding_version + 1},
        )}),
    ):
        hosted.records["managed"] = origin

        def correct_after_change(_body, *, authorize_write):
            hosted.records["managed"] = replacement
            authorize_write()
            calls.append("persisted")

        monkeypatch.setattr(extract_promote, "correct_recap_candidate", correct_after_change)
        denied = hosted.client.request("POST", path, json=body)
        assert denied.status_code == 403, denied.text
        assert calls == ["saved"]


def test_hosted_recap_semantic_decision_uses_world_owner(hosted, monkeypatch):
    from apps.live_control_server.routes import extract_promote
    from apps.live_control_server.services import exact_run_candidate_projection

    monkeypatch.setattr(exact_run_candidate_projection, "build_exact_run_candidate_projection", lambda *_: None)
    calls = []

    def decide(run_id, request, *, reviewer_id, authorize_write):
        authorize_write()
        calls.append((run_id, request.decision, reviewer_id))
        raise extract_promote.ExtractPromoteError("fixture reached", code="fixture", status_code=409)

    monkeypatch.setattr(extract_promote, "decide_recap_semantic_disposition", decide)
    path = "/api/live/extract-promote/runs/saved/semantic-disposition?managed_world_id=managed"
    body = {"expectedRevision": 1, "candidateSha256": "a" * 64, "decision": "accepted",
            "reviewDecisionRef": "review"}
    assert hosted.client.request("POST", path, json=body, session="other-session").status_code == 403
    assert hosted.client.request("POST", path.replace("=managed", "=foreign"), json=body).status_code == 403
    assert calls == []
    response = hosted.client.request("POST", path, json=body)
    assert response.status_code == 409, response.text
    assert calls == [("saved", "accepted", "hosted_dms:synthetic-owner-alpha")]

    def decide_after_transfer(_run_id, _request, *, reviewer_id, authorize_write):
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        authorize_write()
        calls.append(reviewer_id)

    monkeypatch.setattr(extract_promote, "decide_recap_semantic_disposition", decide_after_transfer)
    denied = hosted.client.request("POST", path, json=body)
    assert denied.status_code == 403, denied.text
    assert calls == [("saved", "accepted", "hosted_dms:synthetic-owner-alpha")]


def test_hosted_historical_recap_projection_retirement_preserves_owner_and_validation(hosted, monkeypatch):
    from application_state.source import service as source
    from apps.live_control_server.services import historical_recap_world_projection as historical
    from apps.live_control_server.services import graph_run_registry
    from apps.live_control_server.integrations.dungeonmind import world_graph_reads

    def forbidden(*_args, **_kwargs):
        pytest.fail("Retired projection must not load run/source/Core authority")

    monkeypatch.setattr(historical, "build_historical_recap_world_projection", forbidden)
    monkeypatch.setattr(historical, "get_extraction_run", forbidden)
    monkeypatch.setattr(graph_run_registry, "get_extraction_run", forbidden)
    monkeypatch.setattr(source, "get_source_markdown", forbidden)
    monkeypatch.setattr(historical, "direct_services_from_config", forbidden)
    monkeypatch.setattr(historical, "project_world_graph", forbidden)
    monkeypatch.setattr(world_graph_reads, "direct_services_from_config", forbidden)
    path = "/api/live/graph-preview/extraction-runs/saved/recap-projection"
    assert hosted.client.request("GET", path, session=None).status_code == 401
    assert hosted.client.request("GET", path).status_code == 403
    assert hosted.client.request("GET", path + "?managed_world_id=managed", session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "?managed_world_id=foreign").status_code == 403
    # Hosted middleware rejects malformed selectors before handler validation (local 422).
    assert hosted.client.request("GET", path + "?managed_world_id=managed&session_id=session-99").status_code == 403
    assert hosted.client.request("GET", path + "?managed_world_id=managed&managed_world_id=managed").status_code == 403
    response = hosted.client.request("GET", path + "?managed_world_id=managed")
    assert response.status_code == 410, response.text
    assert response.json()["detail"]["code"] == "exact_run_graph_retired"
    hosted.records["managed"] = hosted.records["managed"].model_copy(update={"owner_subject": OTHER_OWNER})
    assert hosted.client.request("GET", path + "?managed_world_id=managed").status_code == 403


def test_hosted_saved_passage_requires_owner(hosted, monkeypatch):
    from unittest.mock import Mock

    from application_state.agent_conversation import revision_commit
    from apps.live_control_server.routes import agent

    service = Mock()
    read = Mock(return_value={"start_line": 3})
    monkeypatch.setattr(agent, "_verified_world_id", lambda world: world)
    monkeypatch.setattr(agent, "_conversation_service", lambda request: service)
    monkeypatch.setattr(revision_commit, "passage_location", read)
    turn = uuid4()
    path = f"/api/live/agent/worlds/managed/conversation/turns/{turn}/saved-passage"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "?world_id=foreign").status_code == 403
    read.assert_not_called()
    response = hosted.client.request("GET", path)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    read.assert_called_once_with(service, "managed", turn)


def test_hosted_connected_page_origin_reads_exact_saved_turn(hosted, monkeypatch):
    from unittest.mock import Mock

    from apps.live_control_server.routes import agent
    from apps.live_control_server.services import agent_connected_page_origin

    service = Mock()
    read = Mock(return_value={"kind": "saved_page_excerpt"})
    monkeypatch.setattr(agent, "_verified_world_id", lambda world: world)
    monkeypatch.setattr(agent, "_conversation_service", lambda request: service)
    monkeypatch.setattr(agent_connected_page_origin, "open_origin", read)
    turn = uuid4()
    path = f"/api/live/agent/worlds/managed/conversation/turns/{turn}/connected-page-origin"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "?world_id=foreign").status_code == 403
    read.assert_not_called()
    response = hosted.client.request("GET", path)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    read.assert_called_once_with(service, "managed", turn)
def test_hosted_recap_selection_requires_world_owner_and_origin(hosted, monkeypatch):
    from apps.live_control_server.services import ingest_selection_context

    run_id = str(uuid4())
    calls = []

    def select(run, request, *, operator_subject):
        calls.append((run, request.expected_world_id, operator_subject))
        return {"run_id": run}

    monkeypatch.setattr(ingest_selection_context, "resolve_ingest_selection_context", select)
    path = f"/api/live/extract-promote/runs/{run_id}/selection-context"
    body = {
        "schema": "dmb_ingest_native_review_request_v2", "expected_run_revision": 1,
        "expected_candidate_sha256": "a" * 64, "expected_source_sha256": "b" * 64,
        "expected_span_index_sha256": "c" * 64, "expected_world_id": "managed",
        "node_ids": ["node"], "edge_ids": [], "inspect_source_support": True,
    }
    assert hosted.client.request("POST", path, json=body, session="other-session").status_code == 403
    assert hosted.client.request("POST", path, json=body, origin=None).status_code == 403
    assert not calls
    result = hosted.client.request("POST", path, json=body)
    assert result.status_code == 200, result.text
    assert calls == [(run_id, "managed", f"hosted_dms:{OWNER}")]

    def transfer(*args, **kwargs):
        packet = select(*args, **kwargs)
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        return packet

    monkeypatch.setattr(ingest_selection_context, "resolve_ingest_selection_context", transfer)
    denied = hosted.client.request("POST", path, json=body)
    assert denied.status_code == 403, denied.text
    assert run_id not in denied.text


def test_hosted_recap_correction_checks_exact_parent_in_owned_world(hosted, monkeypatch):
    from apps.live_control_server.routes import extract_promote
    from apps.live_control_server.services import exact_run_candidate_projection as projection

    checks, writes = [], []

    def verify(root, run_id, world_id):
        checks.append((run_id, world_id))
        if run_id != "owned-run":
            raise projection.CandidateProjectionError("Wrong World.")

    def correct(payload, *, authorize_write):
        authorize_write()
        writes.append(payload.parent_run_id)
        raise extract_promote.ExtractPromoteError("Correction reached.", code="probe_reached", status_code=409)

    monkeypatch.setattr(projection, "build_exact_run_candidate_projection", verify)
    monkeypatch.setattr(extract_promote, "correct_recap_run_evidence", correct)
    prefix = "/api/live/extract-promote/runs/"
    suffix = "/recap-evidence-corrections?managed_world_id=managed"
    body = {
        "parentRunId": "owned-run", "parentCandidateSha256": "a" * 64,
        "corrections": [{"assertionId": "claim", "evidenceIndex": 0, "sourceSpanRefId": "span",
                         "quoteIndex": 0, "originalQuote": "old", "replacementQuote": "new"}],
    }
    path = prefix + "owned-run" + suffix
    assert hosted.client.request("POST", path, json=body, session="other-session").status_code == 403
    assert hosted.client.request("POST", path, json=body, origin=None).status_code == 403
    assert not checks
    denied = hosted.client.request("POST", prefix + "foreign-run" + suffix, json={**body, "parentRunId": "foreign-run"})
    assert denied.status_code == 403, denied.text
    accepted = hosted.client.request("POST", path, json=body)
    assert accepted.status_code == 409, accepted.text
    assert checks == [("foreign-run", "managed"), ("owned-run", "managed")]
    assert writes == ["owned-run"]

    def transfer_before_write(payload, *, authorize_write):
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        correct(payload, authorize_write=authorize_write)

    monkeypatch.setattr(extract_promote, "correct_recap_run_evidence", transfer_before_write)
    lost_access = hosted.client.request("POST", path, json=body)
    assert lost_access.status_code == 403, lost_access.text
    assert writes == ["owned-run"]


def test_hosted_image_preparation_binds_world_and_owner(hosted, monkeypatch):
    from unittest.mock import Mock

    from apps.live_control_server.routes import media_images

    service = Mock()
    record = service.get.return_value
    record.reservation.basis.world_id = "managed"
    record.model_dump.return_value = {"prompt": "A gate at dusk"}
    monkeypatch.setattr(media_images, "BuildImageService", lambda: service)
    action = uuid4()
    path = f"/api/live/media/images/preparations/{action}?world_id=managed"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "&world_id=foreign").status_code == 403
    service.get.assert_not_called()
    response = hosted.client.request("GET", path)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    identifier, owner = service.get.call_args.args
    assert identifier == action
    assert owner.startswith("hosted_dms:")
    record.reservation.basis.world_id = "foreign"
    denied = hosted.client.request("GET", path)
    assert denied.status_code == 404
    assert "A gate at dusk" not in denied.text


def test_hosted_retry_attempts_recheck_world_owner_before_disclosure(hosted, monkeypatch):
    from apps.live_control_server.routes import conversation_library

    path = f"/api/live/agent/worlds/managed/conversations/{uuid4()}/turns/{uuid4()}/retry-attempts"

    def read(*args, **kwargs):
        return {"attempts": ["saved metadata"]}

    monkeypatch.setattr(conversation_library.library, "read_retry_attempts", read)
    result = hosted.client.request("GET", path)
    assert result.status_code == 200, result.text
    assert result.json()["attempts"] == ["saved metadata"]

    def transfer(*args, **kwargs):
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        return read(*args, **kwargs)

    monkeypatch.setattr(conversation_library.library, "read_retry_attempts", transfer)
    denied = hosted.client.request("GET", path)
    assert denied.status_code == 403, denied.text
    assert "saved metadata" not in denied.text


@pytest.mark.parametrize("source", [False, True])
def test_hosted_historical_passages_bind_saved_turn(hosted, monkeypatch, source):
    from unittest.mock import Mock

    from application_state.errors import ApplicationStateNotFoundError
    from apps.live_control_server.routes import agent

    service = Mock()
    read = service.read_historical_source_passage if source else service.inspect_rules_passage
    read.side_effect = ApplicationStateNotFoundError("Passage unavailable")
    monkeypatch.setattr(agent, "_verified_world_id", lambda world_id: world_id)
    monkeypatch.setattr(agent, "_conversation_service", lambda request: service)
    turn, conversation, support = uuid4(), uuid4(), uuid4()
    digest = "a" * 64
    base = f"/api/live/agent/worlds/managed/conversation/turns/{turn}"
    if source:
        path = f"{base}/context-trace/{uuid4()}/source-passages/{support}"
        query = f"?conversation_id={conversation}&attempt=1&source_read_id={uuid4()}&content_sha256={digest}"
    else:
        path = f"{base}/rules-passages/{support}"
        query = f"?conversation_id={conversation}&attempt=1&support_sha256={digest}"
    assert hosted.client.request("GET", path + query, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + query + "&world_id=foreign").status_code == 403
    assert hosted.client.request("GET", path).status_code == 422
    read.assert_not_called()
    response = hosted.client.request("GET", path + query)
    assert response.status_code == 404, response.text
    assert response.headers["cache-control"] == "no-store"
    reference, = read.call_args.args
    assert (reference.world_id, reference.turn_id, reference.conversation_id) == ("managed", turn, conversation)


def test_hosted_saved_replay_binds_trace_before_read(hosted, monkeypatch):
    from unittest.mock import Mock

    from apps.live_control_server.routes import agent
    from apps.live_control_server.services import agent_replay_identities

    read = Mock(return_value={"identities": []})
    monkeypatch.setattr(agent_replay_identities, "replay_identities", read)
    monkeypatch.setattr(agent, "_verified_world_id", lambda world: world)
    monkeypatch.setattr(agent, "_conversation_service", lambda request: None)
    turn, trace = uuid4(), uuid4()
    path = f"/api/live/agent/worlds/managed/conversation/turns/{turn}/context-trace/{trace}/identities"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "?world_id=foreign").status_code == 403
    assert hosted.client.request("GET", path + "?label=foreign").status_code == 422
    read.assert_not_called()
    response = hosted.client.request("GET", path)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    params = read.call_args.kwargs
    assert params["world_id"] == params["principal"].managed_world_id == "managed"
    assert (params["turn_id"], params["trace_id"]) == (turn, trace)


def test_saved_related_page_citation_returns_only_the_recorded_utf8_passage():
    from hashlib import sha256
    from types import SimpleNamespace
    from unittest.mock import Mock

    from application_state.agent_conversation.build_related_pages import (
        PageReference, RelatedPageClaim, RelatedPagePassage, RelatedPageRead,
    )
    from application_state.agent_conversation.native_completion import SurfaceNativeCompletionV1
    from application_state.agent_conversation.types import Turn
    from apps.live_control_server.services.build_related_pages import open_page

    prefix, excerpt = "Préface\n\n", "The old bath house."
    other_excerpt = "A separate clue."
    before_other = prefix + excerpt + "\n\n"
    markdown = before_other + other_excerpt + "\n\nUnrelated notes."
    page = PageReference(world_id="world", document_id=uuid4(), registry_revision=3,
                         title="Edge", visibility="internal",
                         content_sha256=sha256(markdown.encode()).hexdigest())
    read = RelatedPageRead(event_id=uuid4(), sequence=0, read_id=uuid4(),
                           selection_event_id=uuid4(), page=page, markdown=markdown)
    passage = RelatedPagePassage(start_byte=len(prefix.encode()),
                                 end_byte=len((prefix + excerpt).encode()),
                                 content_sha256=sha256(excerpt.encode()).hexdigest())
    claim = RelatedPageClaim(kind="related_page_claim", read_id=read.read_id, page=page,
                             text="There is a bath house.", passages=[passage])
    other_passage = RelatedPagePassage(start_byte=len(before_other.encode()),
                                       end_byte=len((before_other + other_excerpt).encode()),
                                       content_sha256=sha256(other_excerpt.encode()).hexdigest())
    other_claim = claim.model_copy(update={"passages": [other_passage]})
    turn = Turn.model_construct(world_id="world", turn_id=uuid4(), status="completed",
                                completion=SurfaceNativeCompletionV1.model_construct(answer_segments=[claim, other_claim]),
                                graph_context_execution=SimpleNamespace(events=[read]))
    service = Mock()
    service.inspect_turn.return_value = turn

    result = open_page(service, "world", turn.turn_id, read.read_id, segment_index=0)
    assert result["excerpts"] == [excerpt]
    assert result["passages"] == [passage.model_dump(mode="json")]
    assert "markdown" not in result
    second = open_page(service, "world", turn.turn_id, read.read_id, segment_index=1)
    assert second["excerpts"] == [other_excerpt]
    assert second["passages"] == [other_passage.model_dump(mode="json")]
    with pytest.raises(ValueError, match="another World"):
        open_page(service, "other-world", turn.turn_id, read.read_id, segment_index=0)
    with pytest.raises(ValueError, match="segment is absent"):
        open_page(service, "world", turn.turn_id, read.read_id, segment_index=2)
    claim.passages.clear()
    with pytest.raises(ValueError, match="exact recorded passage"):
        open_page(service, "world", turn.turn_id, read.read_id, segment_index=0)
    claim.passages.append(passage.model_copy(update={"content_sha256": "0" * 64}))
    with pytest.raises(ValueError, match="differs from the recorded passage"):
        open_page(service, "world", turn.turn_id, read.read_id, segment_index=0)


def test_hosted_related_page_read_binds_saved_turn(hosted, monkeypatch):
    from unittest.mock import Mock

    from apps.live_control_server.routes import agent
    from apps.live_control_server.services import build_related_pages

    read = Mock(return_value={"page": "Saved passage"})
    monkeypatch.setattr(build_related_pages, "open_page", read)
    monkeypatch.setattr(agent, "_verified_world_id", lambda world: world)
    service = object()
    monkeypatch.setattr(agent, "_conversation_service", lambda request: service)
    turn, read_id = uuid4(), uuid4()
    path = f"/api/live/agent/worlds/managed/conversation/turns/{turn}/related-pages/{read_id}"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "?world_id=foreign").status_code == 403
    assert hosted.client.request("GET", path + "?revision=foreign").status_code == 422
    read.assert_not_called()
    response = hosted.client.request("GET", path)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    read.assert_called_once_with(service, "managed", turn, read_id)

    read.reset_mock()
    assert hosted.client.request("GET", path + "?segment_index=0", session="other-session").status_code == 403
    for selector in ("00", "-1", "16384", "0&segment_index=1"):
        assert hosted.client.request("GET", path + f"?segment_index={selector}").status_code == 422
    read.assert_not_called()
    exact_passage = hosted.client.request("GET", path + "?segment_index=0")
    assert exact_passage.status_code == 200, exact_passage.text
    assert exact_passage.headers["cache-control"] == "no-store"
    read.assert_called_once_with(service, "managed", turn, read_id, segment_index=0)

    def transfer_during_read(*_args):
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        return {"page": "withheld authored passage"}

    read.side_effect = transfer_during_read
    denied = hosted.client.request("GET", path)
    assert denied.status_code == 403, denied.text
    assert "withheld authored passage" not in denied.text


def test_hosted_trash_inventory_requires_world_owner(hosted, monkeypatch):
    from unittest.mock import Mock

    from apps.live_control_server.routes import workspace_lifecycle

    root = object()
    inventory = Mock(return_value={"world_id": "managed", "documents": [], "sessions": []})
    monkeypatch.setattr(workspace_lifecycle, "_root", lambda: root)
    monkeypatch.setattr(workspace_lifecycle, "list_world_workspace_trash", inventory)
    path = "/api/live/world-workspace/trash?world_id=managed"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "&world_id=foreign").status_code == 403
    inventory.assert_not_called()
    response = hosted.client.request("GET", path)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    inventory.assert_called_once_with(root, world_id="managed")

    def transfer(*args, **kwargs):
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        return {"documents": ["withheld"]}

    inventory.side_effect = transfer
    denied = hosted.client.request("GET", path)
    assert denied.status_code == 403, denied.text
    assert "withheld" not in denied.text

def test_hosted_document_trash_and_restore_preserve_identity(hosted, application_state_dsn, monkeypatch):
    from application_state.content import pages

    monkeypatch.setattr(pages, "get_world", hosted.get_world)
    created = hosted.client.request("POST", "/api/live/workspace-documents", json={
        "title": "Recoverable page", "kind": "worldbuilding_source",
        "authority_state": "draft", "visibility_state": "internal",
        "source_domain": "worldbuilding", "document_class": "lore",
        "world_id": "managed", "campaign_id": "managed",
    })
    assert created.status_code == 200, created.text
    record = created.json()
    base = f"/api/live/world-workspace/documents/{record['document_id']}"
    move = f"{base}/trash?world_id=managed"
    body = {"expected_revision": record["revision"]}
    assert hosted.client.request("POST", move, json=body, session="other-session").status_code == 403
    assert hosted.client.request("POST", move, json=body, origin=None).status_code == 403
    owner = hosted.records["managed"]
    read_state = pages._state

    def transfer_at_lock(*args, **kwargs):
        state = read_state(*args, **kwargs)
        if kwargs.get("lock"):
            hosted.records["managed"] = owner.model_copy(update={"owner_subject": OTHER_OWNER})
        return state

    with monkeypatch.context() as patch:
        patch.setattr(pages, "_state", transfer_at_lock)
        denied = hosted.client.request("POST", move, json=body)
    assert denied.status_code == 403, denied.text
    hosted.records["managed"] = owner
    moved = hosted.client.request("POST", move, json=body)
    assert moved.status_code == 200, moved.text
    assert moved.json()["status"] == "trashed"
    restore = f"{base}/restore?world_id=managed"
    assert hosted.client.request("POST", restore, json=body).status_code == 409
    restored = hosted.client.request("POST", restore, json={"expected_revision": moved.json()["revision"]})
    assert restored.status_code == 200, restored.text
    assert restored.json()["status"] == "active"
    assert restored.json()["id"] == record["document_id"]


def test_hosted_rules_lookup_requires_owned_world(hosted):
    path = "/api/live/rules/catalog?world_id=managed"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "&world_id=foreign").status_code == 403
    response = hosted.client.request("GET", path)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    assert any(source["available"] for source in response.json()["sources"])


@pytest.mark.parametrize(
    ("path", "reader"),
    [
        ("/catalog?world_id=managed", "catalog"),
        (f"/query?world_id=managed&corpus={'a' * 64}&question=Cover&limit=4", "query_rules"),
        (f"/passages/{'b' * 64}?world_id=managed&corpus={'a' * 64}", "inspect_passage"),
    ],
)
def test_hosted_rules_lookup_rechecks_owner_after_read(hosted, monkeypatch, path, reader):
    from apps.live_control_server.services import rules_lookup

    def transfer_during_read(*_args):
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        return {"content": "withheld rules evidence"}

    monkeypatch.setattr(rules_lookup, reader, transfer_during_read)
    response = hosted.client.request("GET", "/api/live/rules" + path)
    assert response.status_code == 403, response.text
    assert "withheld rules evidence" not in response.text


def test_hosted_related_recaps_bind_pinned_world(hosted, monkeypatch):
    from unittest.mock import Mock

    from apps.live_control_server.services import native_graph_inspection

    read = Mock(return_value={"targets": []})
    monkeypatch.setattr(native_graph_inspection, "related_recaps", read)
    path = "/api/live/native-graph-inspection/related-recaps"
    scope = _inspection_payload(hosted)["scope"]
    body = {"scope": scope, "assertion_id": "assertion:1"}
    assert hosted.client.request("POST", path, session="other-session", json=body).status_code == 403
    assert hosted.client.request("POST", path, origin=None, json=body).status_code == 403
    read.assert_not_called()
    response = hosted.client.request("POST", path, json=body)
    assert response.status_code == 200, response.text
    pin, principal, assertion = read.call_args.args
    assert pin.managed_world_id == principal.managed_world_id == "managed"
    assert pin.revision_id == scope["revision_id"]
    assert assertion == "assertion:1"

    record = hosted.records["managed"]

    def change_binding(*_):
        hosted.records["managed"] = record.model_copy(
            update={
                "native_graph_binding": record.native_graph_binding.model_copy(
                    update={"binding_version": scope["binding_version"] + 1},
                ),
            },
        )
        return {"targets": ["withheld"]}

    read.side_effect = change_binding
    conflict = hosted.client.request("POST", path, json=body)
    assert conflict.status_code == 409, conflict.text
    assert "withheld" not in conflict.text


def test_hosted_readiness_requires_the_owned_world(hosted):
    path = "/api/live/agent/readiness?surface=build&world_graph=true"
    selected = f"{path}&world_id=managed"
    response = hosted.client.request("GET", selected)
    assert response.status_code == 200, response.text
    assert response.json()["surface"] == "build"
    for denied_path in (path, f"{path}&world_id=foreign", f"{selected}&world_id=foreign"):
        denied = hosted.client.request("GET", denied_path)
        assert denied.status_code == 403, denied.text
    denied = hosted.client.request("GET", selected, session="other-session")
    assert denied.status_code == 403, denied.text


def test_hosted_image_catalog_denies_foreign_world_before_provider_read(hosted, monkeypatch):
    from unittest.mock import Mock
    from apps.live_control_server.routes import media_images
    provider = Mock(side_effect=AssertionError("Provider must not be contacted"))
    monkeypatch.setattr(media_images, "_image_client", provider)
    monkeypatch.setattr(media_images, "_fal_key", lambda: "")
    path = "/api/live/media/images/catalog?world_id=managed"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "&world_id=foreign").status_code == 403
    assert hosted.client.request("GET", path + "&unexpected=value").status_code == 403
    response = hosted.client.request("GET", path)
    assert response.status_code == 503, response.text
    assert "fal credential" in response.text
    provider.assert_not_called()


def test_hosted_image_library_reads_only_selected_world_owner(hosted, monkeypatch):
    from unittest.mock import Mock
    from apps.live_control_server.routes import media_images
    read = Mock(return_value=[])
    monkeypatch.setattr(media_images.media, "list_assets", read)
    path = "/api/live/media/images/library?world_id=managed"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "&world_id=foreign").status_code == 403
    read.assert_not_called()
    response = hosted.client.request("GET", path)
    assert response.status_code == 200, response.text
    assert response.json() == {"items": []}
    assert response.headers["cache-control"] == "no-store"
    read.assert_called_once_with("hosted_world:managed", before=None)


def test_hosted_discussion_retry_read_binds_world_and_revision(hosted, monkeypatch):
    from application_state.agent_conversation import retry

    calls = []

    def read(world, conversation, turn, revision):
        calls.append((world, str(conversation), str(turn), revision))
        return {"state": "retained"}

    monkeypatch.setattr(retry, "read_discussion_retry_input", read)
    conversation = "00000000-0000-4000-8000-000000000001"
    turn = "00000000-0000-4000-8000-000000000002"
    path = f"/api/live/agent/worlds/managed/conversations/{conversation}/turns/{turn}/discussion-retry-input?revision=3"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path.replace("/managed/", "/foreign/")).status_code == 403
    assert hosted.client.request("GET", path + "&revision=4").status_code == 422
    assert calls == []
    result = hosted.client.request("GET", path)
    assert result.status_code == 200, result.text
    assert calls == [("managed", conversation, turn, 3)]

    assert result.headers["cache-control"] == "no-store"

    def transfer_during_read(*_args):
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        return {"input": "withheld retry input"}

    monkeypatch.setattr(retry, "read_discussion_retry_input", transfer_during_read)
    denied = hosted.client.request("GET", path)
    assert denied.status_code == 403, denied.text
    assert "withheld retry input" not in denied.text


def test_hosted_runbook_inventory_checks_world_before_listing(hosted, monkeypatch):
    from apps.live_control_server.routes import workspace_documents

    calls = []

    def inventory(_root, *, world_id):
        calls.append(world_id)
        return workspace_documents.WorldOwnedRunbooksResponseV2(world_id=world_id, records=[])

    monkeypatch.setattr(workspace_documents, "list_world_owned_runbooks_v2", inventory)
    path = "/api/live/workspace-documents/world-runbooks?world_id=managed"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "&scope_mode=world").status_code == 403
    assert calls == []
    response = hosted.client.request("GET", path)
    assert response.status_code == 200, response.text
    assert calls == ["managed"]


def test_hosted_runbook_read_checks_world_before_document_lookup(hosted, monkeypatch):
    from apps.live_control_server.routes import workspace_documents

    calls = []

    def lookup(_root, *, world_id, document_id):
        calls.append((world_id, document_id))
        raise workspace_documents.WorkspaceDocumentRegistryError("fixture missing", status_code=404)

    monkeypatch.setattr(workspace_documents, "get_world_owned_runbook_v2", lookup)
    document_id = "00000000-0000-4000-8000-000000000001"
    path = f"/api/live/workspace-documents/world-runbooks/{document_id}?world_id=managed"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "&world_id=foreign").status_code == 403
    assert hosted.client.request("GET", path.replace("=managed", "=foreign")).status_code == 403
    assert calls == []
    result = hosted.client.request("GET", path)
    assert result.status_code == 404, result.text
    assert calls == [("managed", document_id)]


def test_hosted_runbook_creation_uses_only_owned_world(hosted, application_state_dsn, monkeypatch):
    from application_state.content.service import get_content_optional
    from apps.live_control_server.services import world_container_registry

    monkeypatch.setattr(world_container_registry, "get_world_container", lambda world: SimpleNamespace(world_id=world))
    path = "/api/live/workspace-documents/world-runbooks"
    body = {"schema_version": "dmb_workspace_document_create_v2", "scope_mode": "world",
            "world_id": "managed", "title": "Session Runbook"}
    assert hosted.client.request("POST", path, json=body, session="other-session").status_code == 403
    assert hosted.client.request("POST", path, json={**body, "world_id": "foreign"}).status_code == 403
    assert hosted.client.request("POST", path + "?world_id=managed", json=body).status_code == 403
    response = hosted.client.request("POST", path, json=body)
    assert response.status_code == 200, response.text
    saved = get_content_optional(response.json()["document_id"])
    assert (saved.kind, saved.world_id, saved.title) == ("runbook", "managed", "Session Runbook")


@pytest.mark.parametrize("phase", ["prepare", "commit"])
def test_hosted_runbook_edit_uses_world_media_owner(hosted, monkeypatch, phase):
    from apps.live_control_server.routes import workspace_documents

    calls = []

    def write(*, root, request, media_owner, **kwargs):
        calls.append((request.world_id, request.document_id, media_owner))
        raise workspace_documents.WorkspaceDocumentRegistryError("fixture reached", status_code=409)

    monkeypatch.setattr(workspace_documents, "get_world_owned_runbook_v2", lambda *_, **__: None)
    monkeypatch.setattr(workspace_documents, f"{phase}_tiptap_markdown_write", write)
    document_id = "00000000-0000-4000-8000-000000000001"
    path = f"/api/live/workspace-documents/world-runbooks/{document_id}/tiptap/{phase}?world_id=managed"
    body = {"schema_version": f"dmb_tiptap_markdown_write_{phase}_v2", "scope_mode": "world",
            "world_id": "managed", "document_id": document_id, "markdown": "Saved text."}
    if phase == "commit":
        body["writer_confirm_token"] = "fixture"
    assert hosted.client.request("POST", path, json=body, session="other-session").status_code == 403
    assert hosted.client.request("POST", path, json={**body, "document_id": "foreign-document"}).status_code == 403
    assert calls == []
    result = hosted.client.request("POST", path, json=body)
    assert result.status_code == 409, result.text
    assert calls == [("managed", document_id, "hosted_world:managed")]


def test_hosted_runbook_edit_persists_committed_revision(hosted, application_state_dsn, monkeypatch):
    from application_state.content import service
    from apps.live_control_server.services import world_container_registry

    monkeypatch.setattr(world_container_registry, "get_world_container", lambda world: SimpleNamespace(world_id=world))
    runbook = service.create_world_runbook(title="Hosted Runbook", world_id="managed")
    document_id = str(runbook.work_object_id)
    path = f"/api/live/workspace-documents/world-runbooks/{document_id}/tiptap"
    body = {"schema_version": "dmb_tiptap_markdown_write_prepare_v2", "scope_mode": "world",
            "world_id": "managed", "document_id": document_id, "markdown": "Saved text."}
    prepared = hosted.client.request("POST", path + "/prepare?world_id=managed", json=body)
    assert prepared.status_code == 200, prepared.text
    commit = {**body, "schema_version": "dmb_tiptap_markdown_write_commit_v2",
              "writer_confirm_token": prepared.json()["writer_confirm_token"]}
    owner = hosted.records["managed"]
    for read_name in ("lock_work_object", "next_revision_n"):
        read = getattr(service.repo, read_name)

        def transfer_after_read(*args, **kwargs):
            result = read(*args, **kwargs)
            hosted.records["managed"] = owner.model_copy(update={"owner_subject": OTHER_OWNER})
            return result

        with monkeypatch.context() as patch:
            patch.setattr(service.repo, read_name, transfer_after_read)
            denied = hosted.client.request("POST", path + "/commit?world_id=managed", json=commit)
        assert denied.status_code == 403, denied.text
        hosted.records["managed"] = owner
        assert service.get_runbook(document_id).current_revision_id is None
    saved = hosted.client.request("POST", path + "/commit?world_id=managed", json=commit)
    assert saved.status_code == 200, saved.text
    persisted = service.get_runbook(document_id)
    assert persisted.object_revision == saved.json()["registry_revision"]
    assert persisted.current_revision_id is not None


def test_hosted_build_insertion_ack_requires_owned_world_and_exact_revision(hosted, monkeypatch):
    from application_state.build_proposal import service
    from apps.live_control_server.services import build_document_proposal

    calls = []

    def report(self, world, action, *, expected_revision, authorize):
        authorize()
        calls.append((world, str(action), expected_revision))
        return {"inserted_in_draft": True}

    monkeypatch.setattr(service.BuildProposalService, "report_inserted", report)
    monkeypatch.setattr(build_document_proposal, "_public", lambda value: value)
    action = "00000000-0000-4000-8000-000000000001"
    path = f"/api/live/agent/worlds/managed/build-proposals/{action}/inserted?expected_revision=3"
    assert hosted.client.request("POST", path, session="other-session").status_code == 403
    assert hosted.client.request("POST", path + "&expected_revision=4").status_code == 403
    assert hosted.client.request("POST", path, json={"extra": True}).status_code == 403
    assert calls == []
    result = hosted.client.request("POST", path)
    assert result.status_code == 200, result.text
    assert calls == [("managed", action, 3)]


def test_hosted_play_rebase_binds_world_run_and_checks_ownership(hosted, monkeypatch):
    from apps.live_control_server.routes import play_runs

    run_id = str(uuid4())
    path = f"/api/live/world-play-runs/v2/{run_id}/rebase?world_id=managed"
    body = {"expected_run_revision": 2, "target_playable_revision": 4,
            "target_playable_content_sha256": "a" * 64}
    calls = []

    def rebase(*, authorize_world, **kwargs):
        calls.append(kwargs)
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        authorize_world()
        pytest.fail("rebase proceeded after the World changed owners")

    monkeypatch.setattr(play_runs, "rebase_or_replay_world_play_run", rebase)
    assert hosted.client.request("PUT", path, json=body, session="other-session").status_code == 403
    assert hosted.client.request("PUT", path, json=body, origin=None).status_code == 403
    assert not calls
    denied = hosted.client.request("PUT", path, json=body)
    assert denied.status_code == 403, denied.text
    assert calls == [{"world_id": "managed", "run_id": run_id, **body}]


def test_hosted_scene_template_reads_exact_owned_scene(hosted, monkeypatch):
    from unittest.mock import Mock

    from apps.live_control_server.routes import combat_scene_templates

    monkeypatch.setattr(combat_scene_templates, "_verified_world", lambda world: world)
    read = Mock(return_value=None)
    monkeypatch.setattr(combat_scene_templates.service, "read", read)
    document_id = uuid4()
    path = f"/api/live/combat/scene-templates/{document_id}/scenes/scene%3Agate?world_id=managed"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "&world_id=foreign").status_code == 403
    read.assert_not_called()
    assert hosted.client.request("GET", path).status_code == 200
    read.assert_called_once_with(world_id="managed", document_id=document_id, scene_id="scene:gate")


def test_hosted_scene_template_command_requires_world_owner_and_origin(hosted, monkeypatch):
    from unittest.mock import Mock

    from apps.live_control_server.routes import combat_scene_templates

    monkeypatch.setattr(combat_scene_templates, "_verified_world", lambda world: world)
    cancel = Mock(return_value={"state": "canceled"})
    monkeypatch.setattr(combat_scene_templates.service, "cancel", cancel)
    path = "/api/live/combat/scene-templates/cancel?world_id=managed"
    body = {"schema_version": "dmb_scene_template_create_v1", "operation_id": str(uuid4()),
            "pin": {"document_id": str(uuid4()), "scene_id": "scene:gate", "revision_n": 1,
                    "work_revision_id": str(uuid4()), "content_sha256": "a" * 64},
            "encounter": {"title": "Gate"}}
    assert hosted.client.request("POST", path, json=body, session="other-session").status_code == 403
    assert hosted.client.request("POST", path, json=body, origin="https://outside.example").status_code == 403
    cancel.assert_not_called()
    response = hosted.client.request("POST", path, json=body)
    assert response.status_code == 200, response.text
    assert cancel.call_args.kwargs["world_id"] == "managed"
    assert cancel.call_args.kwargs["request"].pin.scene_id == "scene:gate"


def test_hosted_run_encounter_read_binds_exact_world_run_and_scene(hosted, monkeypatch):
    from unittest.mock import Mock

    from apps.live_control_server.routes import combat_run_encounters

    monkeypatch.setattr(combat_run_encounters, "_verified_world", lambda world: world)
    read = Mock(return_value=None)
    monkeypatch.setattr(combat_run_encounters.sessions, "read_encounter", read)
    run_id = uuid4()
    path = f"/api/live/combat/run-encounters/{run_id}/scenes/scene%3Agate?world_id=managed"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "&world_id=foreign").status_code == 403
    assert hosted.client.request("POST", path, origin="https://outside.example", json={}).status_code == 403
    read.assert_not_called()
    assert hosted.client.request("GET", path).status_code == 200
    read.assert_called_once_with(world_id="managed", run_id=run_id, scene_id="scene:gate")

    def transfer_during_read(**_kwargs):
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        return {"record": "withheld encounter"}

    monkeypatch.setattr(combat_run_encounters.sessions, "read_encounter", transfer_during_read)
    denied = hosted.client.request("GET", path)
    assert denied.status_code == 403, denied.text
    assert "withheld encounter" not in denied.text


def test_hosted_saved_statblock_lookup_requires_owned_world(hosted, monkeypatch):
    from apps.live_control_server.routes import statblock_candidates

    calls = []

    def lookup(_root, *, world_id, name):
        calls.append((world_id, name))
        return {"status": "not_found"}

    monkeypatch.setattr(statblock_candidates.saved_versions, "find_saved_version", lookup)
    path = "/api/live/saved-statblocks/lookup?world_id=managed&name=Meat+Mind"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path.replace("managed", "foreign")).status_code == 403
    assert hosted.client.request("GET", path + "&name=Other").status_code == 403
    assert calls == []
    result = hosted.client.request("GET", path)
    assert result.status_code == 200, result.text
    assert result.json() == {"status": "not_found"}
    assert calls == [("managed", "Meat Mind")]

    def transfer_during_lookup(_root, **_kwargs):
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        return {"status": "withheld saved statblock"}

    monkeypatch.setattr(statblock_candidates.saved_versions, "find_saved_version", transfer_during_lookup)
    denied = hosted.client.request("GET", path)
    assert denied.status_code == 403, denied.text
    assert "withheld saved statblock" not in denied.text


def test_hosted_build_proposal_record_requires_owned_world(hosted, monkeypatch):
    from unittest.mock import Mock

    from application_state.build_proposal.service import BuildProposalService
    from apps.live_control_server.services import build_document_proposal

    read = Mock(return_value={"state": "retained"})
    monkeypatch.setattr(BuildProposalService, "get", read)
    monkeypatch.setattr(build_document_proposal, "_public", lambda record: record)
    action = uuid4()
    path = f"/api/live/agent/worlds/managed/build-proposals/{action}"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path.replace("/managed/", "/foreign/")).status_code == 403
    assert hosted.client.request("GET", path + "?world_id=foreign").status_code == 403
    read.assert_not_called()
    response = hosted.client.request("GET", path)
    assert response.status_code == 200, response.text
    assert response.json()["record"] == {"state": "retained"}
    read.assert_called_once_with("managed", action)

    def transfer_during_read(*_args):
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        return {"state": "withheld proposal"}

    read.side_effect = transfer_during_read
    denied = hosted.client.request("GET", path)
    assert denied.status_code == 403, denied.text
    assert "withheld proposal" not in denied.text


def test_hosted_build_proposal_prompt_requires_exact_owned_world(hosted, monkeypatch):
    from unittest.mock import Mock

    from apps.live_control_server.services import build_document_proposal

    read = Mock(return_value={"payload_json": {"text": "fixture"}})
    monkeypatch.setattr(build_document_proposal, "read_prompt", read)
    action = uuid4()
    path = f"/api/live/agent/worlds/managed/build-proposals/{action}/prompt"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path.replace("/managed/", "/foreign/")).status_code == 403
    assert hosted.client.request("GET", path + "?world_id=foreign").status_code == 403
    read.assert_not_called()
    response = hosted.client.request("GET", path)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    read.assert_called_once_with("managed", action)

    def transfer_during_read(*_args):
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        return {"payload_json": {"text": "withheld prompt"}}

    read.side_effect = transfer_during_read
    denied = hosted.client.request("GET", path)
    assert denied.status_code == 403, denied.text
    assert "withheld prompt" not in denied.text


def test_hosted_managed_projection_reaches_only_owned_world(hosted, monkeypatch):
    from apps.live_control_server.routes import world_graph_projection

    calls = []

    def project(body):
        calls.append((body.managed_world_id, body.revision_pin))
        raise world_graph_projection.WorldGraphProjectionServiceError(
            "fixture reached", code="fixture", status_code=409,
        )

    monkeypatch.setattr(world_graph_projection, "project_managed_world_graph", project)
    path = "/api/live/world-graph/managed-projection"
    body = {"schema": "dmb_managed_world_graph_projection_request_v1",
            "managedWorldId": "managed", "revisionPin": "rev:exact"}
    assert hosted.client.request("POST", path, json=body, session="other-session").status_code == 403
    assert hosted.client.request("POST", path, json={**body, "managedWorldId": "foreign"}).status_code == 403
    assert calls == []
    result = hosted.client.request("POST", path, json=body)
    assert result.status_code == 409, result.text
    assert calls == [("managed", "rev:exact")]

    def transfer_during_serialization(**_kwargs):
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        return {"graph": "withheld projection"}

    monkeypatch.setattr(
        world_graph_projection, "project_managed_world_graph",
        lambda _body: SimpleNamespace(
            managed_world_id="managed", model_dump=transfer_during_serialization,
        ),
    )
    denied = hosted.client.request("POST", path, json=body)
    assert denied.status_code == 403, denied.text
    assert "withheld projection" not in denied.text


def test_hosted_worldbuilding_capabilities_requires_owned_world(hosted):
    path = "/api/live/extract-promote/worldbuilding/capabilities"
    assert hosted.client.request("GET", path).status_code == 403
    assert hosted.client.request("GET", path + "?world_id=managed", session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "?world_id=foreign").status_code == 403
    assert hosted.client.request("GET", path + "?world_id=managed&world_id=managed").status_code == 403
    response = hosted.client.request("GET", path + "?world_id=managed")
    assert response.status_code == 200, response.text
    assert response.json()["confirmationSupported"] is True


def test_hosted_source_statement_proposal_reads_as_exact_reviewer(hosted, monkeypatch):
    from apps.live_control_server.routes import source_statements

    calls = []

    def read(operation_id, world, principal):
        calls.append((str(operation_id), world, principal.subject))
        return {"state": "verified"}

    monkeypatch.setattr(source_statements.proposals, "get", read)
    operation_id = "00000000-0000-4000-8000-000000000001"
    path = f"/api/live/source-statements/proposals/{operation_id}?managed_world_id=managed"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "&managed_world_id=foreign").status_code == 403
    assert calls == []
    result = hosted.client.request("GET", path)
    assert result.status_code == 200, result.text
    assert result.json() == {"state": "verified"}
    assert calls == [(operation_id, "managed", "hosted_dms:synthetic-owner-alpha")]

    def transfer_during_read(*_args):
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        return {"state": "withheld proposal"}

    monkeypatch.setattr(source_statements.proposals, "get", transfer_during_read)
    denied = hosted.client.request("GET", path)
    assert denied.status_code == 403, denied.text
    assert "withheld proposal" not in denied.text


def test_hosted_source_statement_review_checks_the_saved_world(hosted, monkeypatch):
    from apps.live_control_server.routes import source_statements

    calls = []

    def review(operation_id, world, body, principal):
        calls.append((world, body.selection.managed_world_id, principal.subject))
        return {"reviewed": True}

    monkeypatch.setattr(source_statements.proposals, "review", review)
    operation_id = "00000000-0000-4000-8000-000000000001"
    path = f"/api/live/source-statements/proposals/{operation_id}/review?managed_world_id=managed"
    selection = {
        "managed_world_id": "managed", "campaign_id": "campaign", "expected_parent_revision_id": "rev:head",
        "source_admission_id": "admission", "evidence_ref_id": "evidence",
        "source_sha256": "a" * 64, "start_byte": 0, "end_byte": 1, "clause_sha256": "b" * 64,
        "meaning": "Reviewed statement", "mode": "narrator", "referents": ["ent:subject"],
        "uncertainty": [], "qualifications": {"scope": "reviewed"}, "episode": "episode", "source_order": [],
    }
    body = {"decision_id": operation_id, "expected_revision": 1, "proposal_id": "proposal", "selection": selection}
    assert hosted.client.request("POST", path, json=body, session="other-session").status_code == 403
    assert hosted.client.request("POST", path, json={
        **body, "selection": {**selection, "managed_world_id": "foreign"},
    }).status_code == 403
    assert calls == []
    result = hosted.client.request("POST", path, json=body)
    assert result.status_code == 200, result.text
    assert result.json() == {"reviewed": True}
    assert calls == [("managed", "managed", "hosted_dms:synthetic-owner-alpha")]


def test_hosted_source_statement_confirm_binds_world_before_publication(hosted, monkeypatch):
    from apps.live_control_server.routes import source_statements

    calls = []

    def confirm(body, principal):
        calls.append((body.envelope["binding"]["managed_world_id"], principal.subject))
        return {"confirmed": True}

    monkeypatch.setattr(source_statements.service, "confirm", confirm)
    path = "/api/live/source-statements/confirm"
    body = {"envelope": {"binding": {"managed_world_id": "managed"}}, "prepared": {}, "token": "fixture"}
    assert hosted.client.request("POST", path, json=body, session="other-session").status_code == 403
    assert hosted.client.request("POST", path, json={
        **body, "envelope": {"binding": {"managed_world_id": "foreign"}},
    }).status_code == 403
    assert calls == []
    result = hosted.client.request("POST", path, json=body)
    assert result.status_code == 200, result.text
    assert calls == [("managed", "hosted_dms:synthetic-owner-alpha")]


def test_hosted_source_statement_subject_is_exact_world_read(hosted, monkeypatch):
    from apps.live_control_server.routes import source_statements

    calls = []

    def read(**kwargs):
        calls.append((kwargs["managed_world_id"], kwargs["revision_id"], kwargs["principal"].subject))
        return {"status": "complete"}

    monkeypatch.setattr(source_statements.service, "read_subject", read)
    path = "/api/live/source-statements/managed/subjects/ent:subject?campaign_id=campaign&revision_id=rev:head"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "&revision_id=other").status_code == 403
    assert calls == []
    result = hosted.client.request("GET", path)
    assert result.status_code == 200, result.text
    assert calls == [("managed", "rev:head", "hosted_dms:synthetic-owner-alpha")]


def test_hosted_source_evidence_extension_checks_world_before_writing(hosted, monkeypatch):
    from apps.live_control_server.routes import source_statements

    from unittest.mock import Mock

    calls = []
    real_extend = source_statements.service.extend_source_evidence

    def extend(body, principal):
        calls.append((body.managed_world_id, principal.subject))
        return {"status": "committed"}

    monkeypatch.setattr(source_statements.service, "extend_source_evidence", extend)
    path = "/api/live/source-statements/extend-evidence"
    body = {
        "managed_world_id": "managed", "extension_id": "extension", "original_admission_id": "admission",
        "source_artifact_id": "artifact", "source_revision_id": "source", "expected_body_sha256": "a" * 64,
        "expected_parent_revision_id": "rev:head", "expected_source_authority_epoch": 1,
        "created_at": "2026-11-17T00:00:00Z",
        "spans": [{"client_ref": "scope", "evidence_role": "support", "start_byte": 0,
                   "end_byte": 1, "expected_slice_sha256": "b" * 64}],
    }
    assert hosted.client.request("POST", path, json=body, session="other-session").status_code == 403
    assert hosted.client.request("POST", path, json={**body, "managed_world_id": "foreign"}).status_code == 403
    assert calls == []
    result = hosted.client.request("POST", path, json=body)
    assert result.status_code == 200, result.text
    assert calls == [("managed", "hosted_dms:synthetic-owner-alpha")]

    monkeypatch.setattr(source_statements.service, "extend_source_evidence", real_extend)
    native = source_statements.service.native
    binding = Mock(side_effect=[{"native_world_id": "native-old"}, {"native_world_id": "native-new"}])
    monkeypatch.setattr(native, "binding", binding)
    monkeypatch.setattr(native, "repository", lambda: object())
    monkeypatch.setattr(native, "descriptors", lambda *_args: (object(), object()))
    publish = Mock()
    monkeypatch.setattr(source_statements.service, "publish_native_source_evidence_extension", publish)
    denied = hosted.client.request("POST", path, json=body)
    assert "statement_binding_changed" in denied.text, denied.text
    assert binding.call_count == 2
    publish.assert_not_called()


def test_hosted_recap_usage_requires_owned_world_and_exact_revision(hosted, monkeypatch):
    from apps.live_control_server.services import extraction_usage

    calls = []

    def read_usage(*, root, managed_world_id, run_id, expected_run_revision):
        calls.append((managed_world_id, run_id, expected_run_revision))
        return SimpleNamespace(model_dump=lambda **kwargs: {"runRevision": expected_run_revision})

    monkeypatch.setattr(extraction_usage, "read_extraction_usage", read_usage)
    path = "/api/live/graph-preview/extraction-runs/recap-run/usage"
    query = "?managed_world_id=managed&expected_run_revision=2"
    assert hosted.client.request("GET", path + query, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + query + "&expected_run_revision=3").status_code == 403
    assert calls == []
    result = hosted.client.request("GET", path + query)
    assert result.status_code == 200, result.text
    assert result.json() == {"runRevision": 2}
    assert calls == [("managed", "recap-run", 2)]

    def transfer_during_serialization(**_kwargs):
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        return {"runRevision": 2}

    monkeypatch.setattr(
        extraction_usage,
        "read_extraction_usage",
        lambda **_kwargs: SimpleNamespace(model_dump=transfer_during_serialization),
    )
    denied = hosted.client.request("GET", path + query)
    assert denied.status_code == 403, denied.text
    assert "runRevision" not in denied.text


def test_hosted_build_recap_recovery_requires_owned_document(hosted, monkeypatch):
    from apps.live_control_server.routes import build_extraction
    from apps.live_control_server.services import build_recap_launch, workspace_document_registry

    document_id = "00000000-0000-4000-8000-000000000001"
    request_id = "00000000-0000-4000-8000-000000000002"
    monkeypatch.setattr(workspace_document_registry, "get_workspace_document",
                        lambda *_: SimpleNamespace(kind="worldbuilding_source", world_id="managed"))
    calls = []

    def recover(_root, **selectors):
        calls.append(selectors)
        return SimpleNamespace(run_id="saved-run")

    monkeypatch.setattr(build_recap_launch, "recover_build_recap_launch", recover)
    monkeypatch.setattr(build_extraction, "get_extraction_run_build_context",
                        lambda run_id: {"document_id": document_id, "run_id": run_id})
    path = f"/api/live/graph-preview/build-recap-launches/{request_id}?document_id={document_id}"
    valid_path = path + "&managed_world_id=managed"
    assert hosted.client.request("GET", valid_path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "&managed_world_id=foreign").status_code == 403
    assert hosted.client.request("GET", valid_path + "&document_id=" + document_id).status_code == 403
    assert calls == []
    result = hosted.client.request("GET", valid_path)
    assert result.status_code == 200, result.text
    assert result.json() == {"document_id": document_id, "run_id": "saved-run"}
    assert len(calls) == 1
    monkeypatch.setattr(build_extraction, "get_extraction_run_build_context",
                        lambda run_id: {"document_id": request_id, "run_id": run_id})
    assert hosted.client.request("GET", valid_path).status_code == 409


def test_hosted_build_recap_launch_binds_world_before_dispatch_and_return(hosted, monkeypatch):
    from unittest.mock import Mock

    from apps.live_control_server.routes import build_extraction
    from apps.live_control_server.services import build_recap_launch, workspace_document_registry

    document_id = "00000000-0000-4000-8000-000000000001"
    payload = {
        "document_id": document_id,
        "request_id": "00000000-0000-4000-8000-000000000002",
        "managed_world_id": "managed",
        "campaign_id": "campaign",
        "expected_revision": 1,
        "expected_content_sha256": "a" * 64,
        "session": 1,
    }
    monkeypatch.setattr(
        workspace_document_registry, "get_workspace_document",
        lambda *_: SimpleNamespace(kind="worldbuilding_source", world_id="managed"),
    )
    launch = Mock(return_value=SimpleNamespace(run_id="saved-run"))
    monkeypatch.setattr(build_recap_launch, "launch_build_recap", launch)
    monkeypatch.setattr(
        build_extraction, "get_extraction_run_build_context", lambda run_id: {"run_id": run_id},
    )
    path = "/api/live/graph-preview/build-recap-launches"
    assert hosted.client.request("POST", path, json=payload, session="other-session").status_code == 403
    assert hosted.client.request("POST", path, json={**payload, "managed_world_id": "foreign"}).status_code == 403
    assert hosted.client.request("POST", path + "?world_id=managed", json=payload).status_code == 403
    launch.assert_not_called()

    response = hosted.client.request("POST", path, json=payload)
    assert response.status_code == 200, response.text
    assert response.json() == {"run_id": "saved-run"}
    assert str(launch.call_args.args[1].document_id) == document_id

    def transfer_during_read(run_id):
        hosted.records["managed"] = hosted.records["managed"].model_copy(
            update={"owner_subject": OTHER_OWNER},
        )
        return {"run_id": run_id}

    monkeypatch.setattr(build_extraction, "get_extraction_run_build_context", transfer_during_read)
    response = hosted.client.request("POST", path, json=payload)
    assert response.status_code == 403, response.text
    assert "saved-run" not in response.text


def test_build_recap_launch_reauthorizes_before_reserving_run(monkeypatch, tmp_path):
    from unittest.mock import Mock

    from fastapi import HTTPException

    from apps.live_control_server.models.build_recap_launch import BuildRecapLaunchRequest
    from apps.live_control_server.services import build_recap_launch as service

    body = BuildRecapLaunchRequest(
        document_id="00000000-0000-4000-8000-000000000001",
        request_id="00000000-0000-4000-8000-000000000002",
        managed_world_id="managed", campaign_id="campaign", expected_revision=1,
        expected_content_sha256="a" * 64, session=1,
    )
    monkeypatch.setattr(service, "recover_build_recap_launch", Mock(
        side_effect=service.GraphRunRegistryError("missing", status_code=404),
    ))
    monkeypatch.setattr(service, "resolve_recap_source_scope", Mock(
        return_value=SimpleNamespace(model_dump=lambda: {}),
    ))
    register = Mock(return_value=SimpleNamespace(source_artifact_id="registered"))
    monkeypatch.setattr(service, "register_build_recap_source", register)
    monkeypatch.setattr(service, "frozen_build_recap_configuration", Mock(return_value={}))
    reserve = Mock()
    monkeypatch.setattr(service, "create_extraction_run", reserve)
    authorize = Mock(side_effect=HTTPException(status_code=403))

    with pytest.raises(HTTPException) as denied:
        service.launch_build_recap(tmp_path, body, authorize=authorize)

    assert denied.value.status_code == 403
    assert register.call_args.kwargs["authorize"] is authorize
    reserve.assert_not_called()


@pytest.mark.parametrize("damage", [None, "world", "campaign", "session", "source", "revision", "binding"])
def test_hosted_recap_publication_context_owner_before_source_IO(hosted, monkeypatch, damage):
    from apps.live_control_server.services import native_recap_preparation

    calls = []
    async def saved(run_id):
        calls.append(("source", run_id))
        scope = dict(managed_world_id="managed", native_world_id=hosted.lane.bound["native_world_id"], binding_version=3, campaign_id="campaign")
        if damage == "binding":
            scope["binding_version"] = 99
        return (SimpleNamespace(source_domain="recap", revision=2, campaign_id="campaign", session_id="session-8",
                                lineage={"world_campaign_ingest_context":scope}),
                SimpleNamespace(source_domain="recap", world_id=hosted.lane.bound["native_world_id"], campaign_id="campaign", session_id="session-8",
                                source_artifact_id="saved-source", content_sha256="a" * 64))
    monkeypatch.setattr(access, "_saved_extraction_source", saved)
    def context(body, principal):
        calls.append(("context", body.run_id, principal.managed_world_id))
        return {"publication":"not_performed"}
    monkeypatch.setattr(native_recap_preparation, "recap_review_context", context)
    body = dict(managed_world_id="managed",campaign_id="campaign",session_id="session-8",run_id="saved-run",
                expected_run_revision=2,candidate_sha256="b" * 64,source_artifact_id="saved-source",source_revision_id="00000000-0000-4000-8000-000000000001",source_sha256="a" * 64)
    changed={"world":("managed_world_id","foreign"),"campaign":("campaign_id","other"),
             "session":("session_id","session-9"),"source":("source_artifact_id","foreign"),
             "revision":("expected_run_revision",3)}
    if damage in changed:
        field,value=changed[damage]
        body[field]=value
    path="/api/live/extract-promote/native-recap-context"
    assert hosted.client.request("POST",path,json=body,session="outsider-session").status_code == 403
    assert calls == []
    assert hosted.client.request("POST",path+"?world_id=managed",json=body).status_code == 403
    assert calls == []
    result=hosted.client.request("POST",path,json=body)
    if damage:
        assert result.status_code == 403,result.text
        assert not any(row[0]=="context" for row in calls)
        if damage=="world":
            assert calls==[]
    else:
        assert result.status_code==200,result.text
        assert calls==[("source","saved-run"),("context","saved-run","managed")]



@pytest.mark.parametrize("phase", ["prepare", "confirm"])
def test_hosted_explicit_profile_transition_scope_and_owner_fence(
    transition_case, monkeypatch, phase
):
    from tests.test_native_profile_transition import PATH as transition_path, state
    from apps.live_control_server.routes.native_profile_transition import router
    from apps.live_control_server.services import (
        native_profile_transition as transition,
    )
    from apps.live_control_server.main import HOSTED_WORLD_SCOPE_RESOLVERS

    c = transition_case
    stored = catalog.get_world(c.world.world_id)
    catalog.save_world(
        stored.record.model_copy(update={"owner_subject": OWNER}),
        expected_revision=stored.revision,
    )
    monkeypatch.setenv(DEPLOYMENT_ENVIRONMENT_ENV, "production")
    monkeypatch.setenv(AUTH_MODE_ENV, "hosted_dms")
    monkeypatch.setenv(TRUSTED_FRONTEND_ORIGINS_ENV, FRONTEND_ORIGIN)
    monkeypatch.setenv(
        HOSTED_WORLD_ACCESS_ENV, json.dumps({c.world.world_id: [OWNER, OTHER_OWNER]})
    )
    app = FastAPI()
    app.include_router(router)
    install_hosted_request_boundary(
        app,
        world_scope_resolvers={
            ("POST", transition_path + "/" + name): HOSTED_WORLD_SCOPE_RESOLVERS[
                ("POST", transition_path + "/" + name)
            ]
            for name in ["prepare", "confirm"]
        },
    )
    client = _OfflineClient(app)
    response = client.request("POST", transition_path + "/prepare", json=c.body)
    assert response.status_code == 200, response.text
    packet = {"schema": "dmb_native_profile_transition_confirm_v1", **response.json()}
    body = c.body if phase == "prepare" else packet
    before = state(c)
    with monkeypatch.context() as patch:
        patch.setattr(
            transition.native,
            "repository",
            lambda: pytest.fail("denied request reached Core receipt IO"),
        )
        for session, status in [(None, 401), ("other-session", 403)]:
            r = client.request(
                "POST", transition_path + "/" + phase, json=body, session=session
            )
            assert r.status_code == status, r.text
        assert (
            client.request(
                "POST", transition_path + "/" + phase, json=body, origin=None
            ).status_code
            == 403
        )
        assert (
            client.request(
                "POST", transition_path + "/" + phase + "?worldId=foreign", json=body
            ).status_code
            == 403
        )
    committed = client.request("POST", transition_path + "/confirm", json=packet)
    assert committed.status_code == 200, committed.text
    stored = catalog.get_world(c.world.world_id)
    catalog.save_world(
        stored.record.model_copy(update={"owner_subject": OTHER_OWNER}),
        expected_revision=stored.revision,
    )
    after = state(c)
    with monkeypatch.context() as patch:
        patch.setattr(
            transition.native,
            "repository",
            lambda: pytest.fail("transferred owner reached recovery IO"),
        )
        denied = client.request("POST", transition_path + "/confirm", json=packet)
    assert denied.status_code == 403, denied.text
    assert state(c) == after
    assert before != after


from tests.test_native_profile_transition import transition_case as transition_case  # noqa: E402


@pytest.mark.parametrize("phase", ["context", "prepare", "confirm", "recovery-transfer"])
def test_hosted_native_manual_owner_and_receipt_fences(manual_case, monkeypatch, phase):
    from tests.test_native_manual_knowledge import PATH, prepare_packet, snapshot
    from apps.live_control_server.routes.graph_authoring import router
    from apps.live_control_server.services import native_manual_knowledge as manual
    from apps.live_control_server.main import HOSTED_WORLD_SCOPE_RESOLVERS

    c = manual_case
    request, _ = prepare_packet(c)
    stored = catalog.get_world(c.world.world_id)
    catalog.save_world(stored.record.model_copy(update={"owner_subject": OWNER}),
                       expected_revision=stored.revision)
    monkeypatch.setenv(DEPLOYMENT_ENVIRONMENT_ENV, "production")
    monkeypatch.setenv(AUTH_MODE_ENV, "hosted_dms")
    monkeypatch.setenv(TRUSTED_FRONTEND_ORIGINS_ENV, FRONTEND_ORIGIN)
    monkeypatch.setenv(HOSTED_WORLD_ACCESS_ENV, json.dumps({c.world.world_id: [OWNER, OTHER_OWNER]}))
    app = FastAPI()
    app.include_router(router)
    install_hosted_request_boundary(app, world_scope_resolvers={
        ("POST", PATH + "/" + name): HOSTED_WORLD_SCOPE_RESOLVERS[("POST", PATH + "/" + name)]
        for name in ["context", "prepare", "confirm"]})
    client = _OfflineClient(app)
    manual_prepared_response = client.request("POST", PATH + "/prepare", json=request)
    assert manual_prepared_response.status_code == 200, manual_prepared_response.text
    packet = {"schema": "dmb_native_manual_confirm_v1", **manual_prepared_response.json()}
    if phase == "recovery-transfer":
        original_writer = c.repo.publish_governed_native_source_publication
        original_recovery = manual.recover_governed_native_source_publication
        transferred = []
        def lost(**kwargs):
            original_writer(**kwargs)
            raise RuntimeError("lost exact commit acknowledgement")
        def recovery_transfer(**kwargs):
            result = original_recovery(**kwargs)
            if result is not None:
                stored = catalog.get_world(c.world.world_id)
                catalog.save_world(stored.record.model_copy(update={"owner_subject": OTHER_OWNER}),
                                   expected_revision=stored.revision)
                transferred.append(snapshot(c))
            return result
        old_revision = c.repo.get_revision
        def no_late_core(*a, **k):
            assert not transferred, "Core read after owner transfer during recovery"
            return old_revision(*a, **k)
        monkeypatch.setattr(c.repo, "publish_governed_native_source_publication", lost)
        monkeypatch.setattr(manual, "recover_governed_native_source_publication", recovery_transfer)
        monkeypatch.setattr(c.repo, "get_revision", no_late_core)
        response = client.request("POST", PATH + "/confirm", json=packet)
        assert response.status_code == 403, response.text
        assert len(transferred) == 1
        assert snapshot(c) == transferred[0]
        return
    body = c.selector if phase == "context" else request if phase == "prepare" else packet
    before = snapshot(c)
    with monkeypatch.context() as patch:
        def no_io(*a, **k):
            pytest.fail("unauthorized manual request reached source/Core receipt IO")
        patch.setattr(manual, "_source", no_io)
        patch.setattr(manual.native, "repository", no_io)
        patch.setattr(manual.native, "read_repository", no_io)
        for session, status in [(None, 401), ("other-session", 403)]:
            response = client.request("POST", PATH + "/" + phase, json=body, session=session)
            assert response.status_code == status, response.text
        assert client.request("POST", PATH + "/" + phase, json=body, origin=None).status_code == 403
        assert client.request("POST", PATH + "/" + phase + "?worldId=foreign", json=body).status_code == 403
    assert snapshot(c) == before
    committed = client.request("POST", PATH + "/confirm", json=packet)
    assert committed.status_code == 200, committed.text
    stored = catalog.get_world(c.world.world_id)
    catalog.save_world(stored.record.model_copy(update={"owner_subject": OTHER_OWNER}),
                       expected_revision=stored.revision)
    after = snapshot(c)
    with monkeypatch.context() as patch:
        patch.setattr(manual.native, "repository", lambda: pytest.fail("old owner reached receipt IO"))
        denied = client.request("POST", PATH + "/confirm", json=packet)
    assert denied.status_code == 403, denied.text
    assert snapshot(c) == after


def test_hosted_catalog_authorizers_run_blocking_reads_off_event_loop(monkeypatch):
    async def run():
        event_loop_thread = get_ident()
        catalog_threads = []

        def owner_collection(_request):
            catalog_threads.append(get_ident())
            return {"records": []}

        def owned_world(_subject, world_id):
            catalog_threads.append(get_ident())
            return SimpleNamespace(world_id=world_id)

        def get_request(path, query=b"", *, method="GET", body=b""):
            async def receive():
                return {"type": "http.request", "body": body, "more_body": False}

            return Request(
                {"type": "http", "path": path, "method": method, "query_string": query, "headers": []},
                receive,
            )

        monkeypatch.setattr(access, "_hosted_subject", lambda _request: "test-subject")
        monkeypatch.setattr(access.hosted_auth, "require_hosted_write_origin", lambda _request: None)
        monkeypatch.setattr(access, "revalidate_hosted_owner_collection", owner_collection)
        monkeypatch.setattr(access, "_owned_world", owned_world)

        monkeypatch.setattr(access, "_require_world_owner", owned_world)
        lookup = get_request(access.WORLD_LOOKUP_PATH, b"managed_world_id=elderwyld")
        assert await access.resolve_hosted_world_lookup(lookup) == "elderwyld"
        assert lookup.state.hosted_world_lookup_id == "elderwyld"
        assert catalog_threads == []
        collection = await access.hosted_owner_collection(get_request(access.WORLD_COLLECTION_PATH))
        inventory = get_request(access.BUILD_PAGE_INVENTORY_PATH, b"world_id=elderwyld")
        assert await access.resolve_hosted_build_page_inventory(inventory) == "elderwyld"
        assert inventory.state.hosted_document_inventory_world == "elderwyld"
        assert collection == {"owner_listing": True}
        graph = get_request(
            f"{EXPLORER}/graph", method="POST", body=b'{"managed_world_id":"elderwyld"}',
        )
        assert await access.resolve_hosted_explorer_world(graph) == "elderwyld"
        principal = await access.native_graph_explorer_dependency(graph)
        assert principal.managed_world_id == "elderwyld"
        assert principal.dms_subject == "test-subject"
        assert len(catalog_threads) == 3
        assert all(thread != event_loop_thread for thread in catalog_threads)

    asyncio.run(run())



@pytest.mark.parametrize("change", [None, "actor", "native", "version", "selector", "late_version"])
def test_hosted_historical_manual_commit_binding_without_run_or_page(hosted, monkeypatch, change):
    from apps.live_control_server.routes import graph_authoring
    from apps.live_control_server.services import (
        graph_object_authoring_prepare as owner, managed_world_graph_projection,
        graph_run_registry, source_artifact_registry,
    )
    from tests.test_graph_object_authoring_prepare import object_proposal

    monkeypatch.setenv(owner.GRAPH_REVIEW_PREPARE_BINDING_KEY_ENV, "hosted-history-binding-tests")
    current = SimpleNamespace(managed_world_id="managed", native_world_id="native-managed", binding_version=1)
    monkeypatch.setattr(managed_world_graph_projection, "resolve_managed_world_binding", lambda world: current)
    def forbidden(*args, **kwargs):
        pytest.fail("historical commit opened withdrawn run/artifact/Page")
    monkeypatch.setattr(graph_run_registry, "get_extraction_run", forbidden)
    monkeypatch.setattr(source_artifact_registry, "get_source_artifact", forbidden)
    monkeypatch.setattr(access, "_owned_build_page", forbidden)
    intent = dict(campaign_id="managed", source_run_id="deleted-run", world_id="native-managed",
                  actor=f"hosted_dms:{OWNER}", publication_binding=dict(
                      managed_world_id="managed", native_world_id="native-managed", binding_version=1),
                  expires_at="2000-01-01T00:00:00+00:00")
    if change == "actor":
        intent["actor"] = f"hosted_dms:{OTHER_OWNER}"
    elif change == "native":
        intent["publication_binding"]["native_world_id"] = "foreign-native"
    elif change == "version":
        intent["publication_binding"]["binding_version"] = 2
    elif change == "selector":
        intent["source_run_id"] = "other-run"
    calls = []
    def recover(body, *, authenticated_actor, authorize_world):
        assert authenticated_actor == f"hosted_dms:{OWNER}"
        authorize_world()
        calls.append("receipt")
        if change == "late_version":
            current.binding_version = 2
        return graph_authoring.GraphObjectAuthoringCommitResponse(
            committed=True, campaign_id="managed", published_revision_id="private-receipt",
        )
    monkeypatch.setattr(graph_authoring, "recover_classic_graph_review_receipt", recover)
    payload = dict(worldId="managed", campaignId="managed", sourceRunId="deleted-run",
                   proposals=[object_proposal()], confirmToken=owner.sign_publication_intent(intent))
    response = hosted.client.request("POST", "/api/live/graph-authoring/commit", json=payload)
    if change is None:
        assert response.status_code == 200, response.text
        assert calls == ["receipt"]
    else:
        assert response.status_code == 403, response.text
        assert "private-receipt" not in response.text
        assert calls == (["receipt"] if change == "late_version" else [])


def test_saved_related_recap_withholds_body_after_midread_owner_transfer(hosted, monkeypatch):
    from apps.live_control_server.routes import agent
    from apps.live_control_server.services import agent_source_passages as passages

    monkeypatch.setattr(agent, "_verified_world_id", lambda world: world)
    calls = []
    def read(**selectors):
        calls.append(selectors)
        hosted.records["managed"] = hosted.records["managed"].model_copy(update={"owner_subject": OTHER_OWNER})
        return SimpleNamespace(model_dump=lambda **_: pytest.fail("Revoked saved recap body serialized"))
    monkeypatch.setattr(passages, "open_saved_turn_related_recap", read)
    turn_id = uuid4()
    path = f"/api/live/agent/worlds/managed/conversation/turns/{turn_id}/graph-evidence"
    response = hosted.client.request("GET", path + "?claim_id=claim&anchor_id=dm-context-anchor%3Av2%3Arecap")
    assert response.status_code == 403, response.text
    assert len(calls) == 1
    assert (calls[0]["world_id"], calls[0]["turn_id"], calls[0]["claim_id"], calls[0]["continuation"]) == ("managed", turn_id, "claim", None)


def test_production_app_mounts_build_extraction_without_developer_routes(monkeypatch):
    from apps.live_control_server.main import create_app

    monkeypatch.setenv("DMB_DEPLOYMENT_ENVIRONMENT", "production")
    monkeypatch.setenv("DMB_AUTH_MODE", "hosted_dms")
    methods_by_path = {
        (method, route.path)
        for route in create_app().routes
        for method in getattr(route, "methods", ())
    }

    prefix = "/api/live/graph-preview"
    assert ("POST", prefix + "/extraction-runs") in methods_by_path
    assert ("GET", prefix + "/extraction-runs/{run_id}") in methods_by_path
    assert ("GET", prefix + "/extraction-runs/{run_id}/build-context") in methods_by_path
    assert ("GET", prefix + "/extraction-runs/{run_id}/candidate-projection") in methods_by_path
    assert ("GET", prefix + "/gold-review/sessions") not in methods_by_path
    assert ("GET", prefix + "/manual-review/beds") not in methods_by_path


def test_hosted_worldbuilding_launch_and_recovery_require_owned_document(hosted, monkeypatch):
    from unittest.mock import Mock
    from apps.live_control_server.routes import build_extraction
    from apps.live_control_server.services import build_worldbuilding_launch, workspace_document_registry
    document_id="00000000-0000-4000-8000-000000000001"
    request_id="00000000-0000-4000-8000-000000000002"
    payload={"document_id":document_id,"request_id":request_id,"managed_world_id":"managed",
        "expected_revision":1,"expected_content_sha256":"a"*64,
        "profile_id":"worldbuilding_shepherds_flock_v0","profile_version":"0.1"}
    monkeypatch.setattr(workspace_document_registry,"get_workspace_document",
        lambda *_:SimpleNamespace(kind="worldbuilding_source",world_id="managed"))
    launch=Mock(return_value=SimpleNamespace(run_id="saved-run"))
    recover=Mock(return_value=SimpleNamespace(run_id="saved-run"))
    monkeypatch.setattr(build_worldbuilding_launch,"launch_build_worldbuilding",launch)
    monkeypatch.setattr(build_worldbuilding_launch,"recover_build_worldbuilding_launch",recover)
    monkeypatch.setattr(build_extraction,"get_extraction_run_build_context",
        lambda run_id:{"document_id":document_id,"run_id":run_id})
    base="/api/live/graph-preview/build-worldbuilding-launches"
    path=f"{base}/{request_id}?document_id={document_id}&managed_world_id=managed"
    for session in (None,"other-session"):
        assert hosted.client.request("POST",base,json=payload,session=session).status_code in (401,403)
        assert hosted.client.request("GET",path,session=session).status_code in (401,403)
    assert hosted.client.request("POST",base,json={**payload,"managed_world_id":"foreign"}).status_code==403
    assert hosted.client.request("GET",path.replace("managed_world_id=managed","managed_world_id=foreign")).status_code==403
    assert hosted.client.request("GET",path+"&document_id="+document_id).status_code==403
    launch.assert_not_called();recover.assert_not_called()
    assert hosted.client.request("POST",base,json=payload).status_code==200
    assert hosted.client.request("GET",path).status_code==200
    assert launch.call_count==1 and recover.call_count==1


def test_production_registry_includes_worldbuilding_recovery_routes():
    from apps.live_control_server.main import HOSTED_WORLD_SCOPE_RESOLVERS
    from apps.live_control_server.services import hosted_native_graph_access as access
    assert HOSTED_WORLD_SCOPE_RESOLVERS[("POST", "/api/live/graph-preview/build-worldbuilding-launches")] is access.resolve_hosted_build_extraction
    assert HOSTED_WORLD_SCOPE_RESOLVERS[("GET", "/api/live/graph-preview/build-worldbuilding-launches/{request_id}")] is access.resolve_hosted_build_recap_recovery


@pytest.mark.parametrize("folder", ["pages", "adventures"])
def test_hosted_document_delete_requires_world_owner(hosted, application_state_dsn, tmp_path, folder):
    from application_state.content import pages
    from apps.live_control_server.services.workspace_document_registry import create_world_owned_plan_v2

    catalog.create_world(name="managed", owner_subject=OWNER)
    if folder == "pages":
        document = pages.create_page(world_id="managed", title="Disposable Page").page.work_object_id
    else:
        document = create_world_owned_plan_v2(tmp_path, world_id="managed", title="Disposable Adventure").document_id
    base = f"/api/live/world-workspace/{folder}/{document}"
    preview = base + "/deletion?world_id=managed"
    remove = base + "/delete?world_id=managed"
    assert hosted.client.request("GET", preview, session="other-session").status_code == 403
    checked = hosted.client.request("GET", preview)
    assert checked.status_code == 200, checked.text
    body = {"confirmation": checked.json()["confirmation"]}
    assert hosted.client.request("POST", remove, session="other-session", json=body).status_code == 403
    result = hosted.client.request("POST", remove, json=body)
    assert result.status_code == 200, result.text
    assert hosted.client.request("GET", preview).status_code == 404


@pytest.mark.parametrize("surface", ["build", "plan"])
def test_owner_first_save_replays_one_world_allocation(hosted, application_state_dsn, surface):
    catalog.create_world(name="managed", owner_subject=OWNER)
    base = "/api/live/workspace-documents"
    path = base if surface == "build" else base + "/world-plans"
    body = {"world_id": "managed", "first_save_id": str(uuid4()), "title": "Beacon"}
    if surface == "build":
        body.update(kind="worldbuilding_source", campaign_id="managed", source_domain="worldbuilding",
                    document_class="lore", authority_state="draft", visibility_state="internal")

    def send(**changes):
        return hosted.client.request("POST", path, json={**body, **changes})

    assert hosted.client.request("POST", path, json=body, session="other-session").status_code == 403
    first = send()
    assert first.status_code == 200, first.text
    saved = first.json()
    assert saved["document_id"] != body["first_save_id"]
    assert saved["revision"] == 1 and saved["content_status"] == "draft"
    replay = send()
    assert replay.status_code == 200, replay.text
    assert replay.json() == saved
    assert hosted.client.request("POST", path, json=body, session="other-session").status_code == 403
    assert send(title="Another title").status_code == 409
    if surface == "build":
        assert send(document_class="location").status_code == 409
        rename = hosted.client.request("PATCH", f"{base}/{saved['document_id']}",
                                       json={"title": "Changed", "expected_revision": 1})
        assert rename.status_code == 200, rename.text
        assert send().status_code == 409
    else:
        listed = hosted.client.request("GET", path + "?world_id=managed")
        assert [row["document_id"] for row in listed.json()["records"]] == [saved["document_id"]]
    key = str(uuid4())
    distinct = send(first_save_id=key)
    assert distinct.status_code == 200 and distinct.json()["document_id"] != saved["document_id"]
    folder = "pages" if surface == "build" else "adventures"
    url = f"/api/live/world-workspace/{folder}/{distinct.json()['document_id']}"
    preview = url + "/deletion?world_id=managed"
    confirmation = hosted.client.request("GET", preview).json()["confirmation"]
    deleted = hosted.client.request("POST", url + "/delete?world_id=managed", json={"confirmation": confirmation})
    assert deleted.status_code == 200, deleted.text
    assert send(first_save_id=key).status_code == 409
    assert hosted.client.request("GET", preview).status_code == 404


def test_first_save_rejects_padded_world():
    from fastapi import HTTPException
    from apps.live_control_server.routes.workspace_documents import CreateWorldOwnedPlanRequestV2, _first_save_document

    body = CreateWorldOwnedPlanRequestV2(world_id=" managed ", title="Beacon", first_save_id=uuid4())
    with pytest.raises(HTTPException) as error:
        _first_save_document(None, body)
    assert error.value.status_code == 422


def test_hosted_undo_requires_current_world_owner(hosted, monkeypatch):
    from unittest.mock import Mock
    from apps.live_control_server.services import conversation_opening

    turn, conversation = uuid4(), uuid4()
    path = f"/api/live/agent/worlds/managed/conversations/{conversation}/turns/{turn}/undo"
    reverse = Mock(return_value={"operation_id": str(uuid4()), "receipt": "1"})
    monkeypatch.setattr(conversation_opening, "undo_action", reverse)
    assert hosted.client.request("POST", path, session="other-session").status_code == 403
    assert hosted.client.request("POST", path + "?world_id=foreign").status_code == 403
    reverse.assert_not_called()
    result = hosted.client.request("POST", path)
    assert result.status_code == 200, result.text
    assert reverse.call_args.args[:3] == ("managed", conversation, turn)
    assert reverse.call_args.args[-1].auth_method == "hosted_owner"


def test_processing_recovery_and_submission_require_owned_page(hosted, monkeypatch):
    from unittest.mock import Mock
    from apps.live_control_server.routes import document_processing as routes
    from apps.live_control_server.services import workspace_document_registry

    doc = "00000000-0000-4000-8000-000000000001"
    key = "00000000-0000-4000-8000-000000000002"
    payload = dict(document_id=doc, request_id=key, managed_world_id="managed", expected_revision=1,
                   expected_content_sha256="a"*64, binding="b"*64, kind="worldbuilding")
    monkeypatch.setattr(workspace_document_registry, "get_workspace_document",
                        lambda *_: SimpleNamespace(kind="worldbuilding_source", world_id="managed"))
    launch, lookup = Mock(), Mock(return_value={"state": "queued"})
    monkeypatch.setattr(routes, "request_processing", launch)
    monkeypatch.setattr(routes, "lookup", lookup)
    base = "/api/live/graph-preview/document-processing"
    query = f"?document_id={doc}&managed_world_id=managed"
    for session in (None, "other-session"):
        assert hosted.client.request("POST", base, json=payload, session=session).status_code in (401, 403)
        for route in (base, f"{base}/{key}"):
            assert hosted.client.request("GET", route+query, session=session).status_code in (401, 403)
    assert hosted.client.request("POST", base, json=payload | {"managed_world_id":"foreign"}).status_code == 403
    assert hosted.client.request("GET", base+query+"&document_id="+doc).status_code == 403
    launch.assert_not_called()
    lookup.assert_not_called()
    result = hosted.client.request("POST", base, json=payload)
    assert result.status_code == 200, result.text
    assert launch.call_args.kwargs["subject"] == OWNER
    for route in (base, f"{base}/{key}"):
        assert hosted.client.request("GET", route+query).status_code == 200
    assert launch.call_count == 1 and lookup.call_count == 3


def test_document_receipts_recheck_owner_after_read(hosted, monkeypatch):
    from apps.live_control_server.routes import document_receipts
    from apps.live_control_server.services import workspace_document_registry

    doc = "00000000-0000-4000-8000-000000000001"
    monkeypatch.setattr(workspace_document_registry, "get_workspace_document",
                        lambda *_: SimpleNamespace(kind="worldbuilding_source", world_id="managed"))
    reads = []

    def transfer(world, document_id, subject, reference):
        reads.append((world, str(document_id), subject))
        hosted.records["managed"] = hosted.records["managed"].model_copy(update={"owner_subject": OTHER_OWNER})
        return {"run_id": "private-run"}

    monkeypatch.setattr(document_receipts, "read_receipts", transfer)
    path = f"/api/live/graph-preview/document-receipts?document_id={doc}&managed_world_id=managed"
    for session in (None, "other-session"):
        assert hosted.client.request("GET", path, session=session).status_code in (401, 403)
    assert hosted.client.request("GET", path + "&document_id=" + doc).status_code == 403
    assert hosted.client.request("GET", path.replace("=managed", "=foreign")).status_code == 403
    assert not reads
    result = hosted.client.request("GET", path)
    assert reads == [("managed", doc, OWNER)]
    assert result.status_code == 403 and "private-run" not in result.text


def test_document_findings_require_owner_before_and_after_history(hosted, monkeypatch):
    from apps.live_control_server.services import document_findings, workspace_document_registry

    doc = "00000000-0000-4000-8000-000000000001"
    monkeypatch.setattr(workspace_document_registry, "get_workspace_document",
                        lambda *_: SimpleNamespace(kind="worldbuilding_source", world_id="managed"))
    reads = []

    def read(world, document_id, subject, operation, revision, run, key):
        reads.append((world, str(document_id), subject))
        if key:
            hosted.records["managed"] = hosted.records["managed"].model_copy(update={"owner_subject": OTHER_OWNER})
        return {"quote": "private-passage"}

    monkeypatch.setattr(document_findings, "read_findings", read)
    path = (f"/api/live/graph-preview/document-findings?document_id={doc}&managed_world_id=managed"
            f"&operation_id={doc}&run_id={doc}&revision=5")
    for session in (None, "other-session"):
        assert hosted.client.request("GET", path, session=session).status_code in (401, 403)
    for wrong in (path + "&revision=6", path + "&campaign_id=other", path.replace("=managed", "=foreign")):
        assert hosted.client.request("GET", wrong).status_code == 403
    assert not reads
    assert hosted.client.request("GET", path).status_code == 200
    result = hosted.client.request("GET", path + "&finding_key=" + "a"*64)
    assert reads == [("managed", doc, OWNER)]*2
    assert result.status_code == 403 and "private-passage" not in result.text


def test_hosted_workbench_uses_stored_world(hosted, tmp_path, monkeypatch):
    from apps.live_control_server.routes import threat_drafts, statblock_storage

    for module in (threat_drafts, statblock_storage):
        monkeypatch.setattr(module, "statblock_data_root", lambda _: tmp_path)
    monkeypatch.setattr(threat_drafts, "_admit_world_scope", lambda *_: None)
    body = dict(scope_mode="world", world_id="managed", campaign_id=None,
                name="Scout", description="Forest scout", threat_kind="creature", created_by="gm",
                generation_intent={"ruleset": {"system": "dnd5e", "edition": "2024"}},
                graph_context_snapshot={"graph_revision_id": None})
    call = hosted.client.request
    base = "/api/live/threat-drafts"
    assert call("POST", base, json=body, session="other-session").status_code == 403
    result = call("POST", base, json=body)
    assert result.status_code == 200, result.text
    path = base + "/" + result.json()["draft_id"]
    assert call("GET", path).headers["cache-control"] == "no-store"
    assert call("GET", path, session="other-session").status_code == 403
    assert call("GET", path + "?world_id=foreign").status_code == 403
    for suffix in ("candidates:generate", "candidates:revise", "mechanics:accept"):
        url = path + "/" + suffix
        assert call("POST", url, json={}, session="other-session").status_code == 403
        assert call("POST", url, json={}).status_code == 422
    assert call("GET", "/api/live/statblock-candidates/cand_missing").status_code == 403
    validate = "/api/live/statblock-definitions:validate"
    assert call("POST", validate, json={}).status_code == 403
    assert call("POST", validate + "?world_id=managed", json={}).status_code == 422
    assert call("POST", validate + "?world_id=managed", json={}, session="other-session").status_code == 403

    from apps.live_control_server.models.threat_draft import ThreatDraftCandidateRefV1
    from apps.live_control_server.services.threat_draft_store import append_candidate_ref
    from apps.live_control_server.routes import statblock_candidates
    from apps.live_control_server.models.statblock_candidate_workflow import ReadStatblockCandidateResponseV1

    append_candidate_ref(tmp_path, draft_id=result.json()["draft_id"], expected_version=1,
                         candidate_ref=ThreatDraftCandidateRefV1(
                             candidate_id="cand_owned", generated_from_draft_version=1,
                             request_id="request-1", created_at="2026-01-01T00:00:00Z"))
    reads = []

    def read(root, *, candidate_id):
        reads.append(candidate_id)
        return ReadStatblockCandidateResponseV1(candidate_id=candidate_id, status="expired")

    monkeypatch.setattr(statblock_candidates, "read_candidate", read)
    candidate = "/api/live/statblock-candidates/cand_owned"
    assert call("GET", candidate, session="other-session").status_code == 403
    assert reads == []
    assert call("GET", candidate).status_code == 200
    assert reads == ["cand_owned"]
    operation = path + "/acceptance-operations/operation-1"
    assert call("GET", operation, session="other-session").status_code == 403
    assert call("POST", operation + ":reconcile", session="other-session").status_code == 403


@pytest.mark.parametrize("session,expected", [("owner-session", 200), ("other-session", 403)])
def test_players_owner_routes(hosted, monkeypatch, session, expected):
    from apps.live_control_server.routes import players

    path = "/api/live/worlds/managed/players"
    monkeypatch.setattr(players.inventory, "read", lambda *args, **kwargs: {})
    monkeypatch.setattr(players.graph, "_resolve_binding", lambda _: {"native_world_id": "test", "binding_version": 1})
    monkeypatch.setattr(players, "catalog", lambda *_: {})
    monkeypatch.setattr(players.store, "history", lambda *_: [])
    monkeypatch.setattr(players.store, "source", lambda *_: b"%PDF-test")
    assert hosted.client.request("GET", path, session=session).status_code == expected
    assert hosted.client.request("GET", path + "/source?pc_id=test&revision=1", session=session).status_code == expected
    references = path + "/inventory/references"
    assert hosted.client.request("GET", references, session=None).status_code == 401
    response = hosted.client.request("GET", references, session=session)
    assert response.status_code == expected
    if expected == 200:
        assert response.headers["cache-control"] == "no-store"
        assert len(response.json()) == 258
    recipient = path + "/inventory/recipient?native_world_id=test&binding_version=1&pc_id=test&revision=1&operation_id=00000000-0000-0000-0000-000000000001&source=example&evidence=absent"
    assert hosted.client.request("GET", recipient, session=None).status_code == 401
    # No saved sheet. Only the owner reaches revision validation.
    assert hosted.client.request("GET", recipient, session=session).status_code == (409 if expected == 200 else expected)
    limits = path + "/inventory/capacity?native_world_id=test&binding_version=1&pc_id=test&revision=1&campaign=a&through=2"
    obs = dict(view="1"*64, instance="2"*64, active=[], complete=False)
    for identity, status in [(None, 401), (session, expected)]:
        response = hosted.client.request("POST", limits, session=identity, origin=FRONTEND_ORIGIN, json=obs)
        assert response.status_code == status
    receipts = []
    monkeypatch.setattr(players.bond_recording.db, "history", lambda *args: receipts.append(args) or [])
    payload = dict(native_world_id="test", binding_version=1, pc_id="test", revision=1, campaign="a", session=2,
                   graph_revision="r", expected=1, operation_id="00000000-0000-0000-0000-000000000001", undo=1)
    for identity, status in [(None, 401), (session, 409 if expected == 200 else expected)]:
        response = hosted.client.request("POST", path+"/inventory/attunement", session=identity,
                                         origin=FRONTEND_ORIGIN, json=payload)
        assert response.status_code == status
    assert len(receipts) == (1 if expected == 200 else 0)
    calls = []
    monkeypatch.setattr(players, "class_options", lambda classes, level: calls.append((classes, level)) or [])
    query = dict(classes="Pilot 3", level=3, native_world_id="test", binding_version=1)
    choices = hosted.client.request("POST", path + "/class-options", session=session, origin=FRONTEND_ORIGIN, json=query)
    assert choices.status_code == expected
    if expected == 200:
        assert choices.headers["cache-control"] == "no-store"
        stale = hosted.client.request("POST", path + "/class-options", session=session, origin=FRONTEND_ORIGIN, json=dict(query, binding_version=2))
        assert stale.status_code == 409
    assert calls == ([("Pilot 3", 3)] if expected == 200 else [])
    equipment_checks = []
    monkeypatch.setattr(players, "equipment_options", lambda body: equipment_checks.append(body.classes) or [])
    def equipment(version, identity=session, **extra):
        return hosted.client.request("POST", path + "/class-options", session=identity, origin=FRONTEND_ORIGIN,
            json={**query, "binding_version":version, "view":"equipment", **extra})
    assert equipment(1, identity=None).status_code == 401
    options = equipment(1)
    assert options.status_code == expected
    if expected == 200:
        assert options.headers["cache-control"] == "no-store"
        assert equipment(2).status_code == 409
        assert equipment(1, trained=["x"]).status_code == 422
    assert equipment_checks == (["Pilot 3"] if expected == 200 else [])
    swaps = []
    monkeypatch.setattr(players, "compare_equipment", lambda body: swaps.append(body.event) or {})
    swap = dict(view="compare_equipment", event="finish_watch",
                before=dict(program="a"*64, picks={"crew":["map"]}),
                after=dict(program="a"*64, picks={"crew":["compass"]}))
    assert equipment(1, identity=None, **swap).status_code == 401
    checked = equipment(1, **swap)
    assert checked.status_code == expected
    if expected == 200:
        assert checked.headers["cache-control"] == "no-store"
        assert equipment(2, **swap).status_code == 409
        assert equipment(1, trained=["x"], **swap).status_code == 422
    assert swaps == (["finish_watch"] if expected == 200 else [])
    feature_checks = []
    monkeypatch.setattr(players, "compare_features", lambda body: feature_checks.append(body.event) or {})
    def check_features(version, identity=session, **extra):
        return hosted.client.request("POST", path + "/class-options", session=identity, origin=FRONTEND_ORIGIN,
            json={**query,"binding_version":version,"view":"compare_features","event":"finish_watch",
                  "branches":{"pilot":"blue"},"before":{"program":"a"*64,"picks":{"duty":["lookout"]}},
                  "after":{"program":"a"*64,"picks":{"duty":["helm"]}}, **extra})
    assert check_features(1,identity=None).status_code == 401
    comparison = check_features(1)
    assert comparison.status_code == expected
    if expected == 200:
        assert comparison.headers["cache-control"] == "no-store"
        assert check_features(2).status_code == 409
        assert check_features(1, after=None).status_code == 422
    assert feature_checks == (["finish_watch"] if expected == 200 else [])
    comparisons = []
    monkeypatch.setattr(players.spell_rosters, "compare_change", lambda body: comparisons.append(body.owner) or {})
    sample = dict(rank=3, program="b"*64, cantrips=[], prepared=["x"])
    def check_spells(version, event="refresh", identity=session):
        return hosted.client.request("POST", path + "/class-options", session=identity, origin=FRONTEND_ORIGIN,
            json={**query,"binding_version":version,"view":"compare_spells","owner":"pilot","moment":event,"before":sample,"after":sample})
    assert check_spells(1, identity=None).status_code == 401
    assert comparisons == []
    compared = check_spells(1)
    assert compared.status_code == expected
    if expected == 200:
        assert compared.headers["cache-control"] == "no-store"
        assert check_spells(2).status_code == 409
        assert check_spells(1,"unknown").status_code == 422
    assert comparisons == (["pilot"] if expected == 200 else [])
    spell_checks = []
    monkeypatch.setattr(players.spell_rosters, "menu", lambda *a: spell_checks.append(a) or {"sources": {}})
    def menus(version, **extra):
        return hosted.client.request("POST", path + "/class-options", session=session, origin=FRONTEND_ORIGIN,
            json=dict(query, view="spells",binding_version=version,**extra))
    menu = menus(1)
    assert menu.status_code == expected
    if expected == 200:
        assert menu.headers["cache-control"] == "no-store" and menu.json() == {"sources": {}}
        assert menus(2).status_code == 409
        assert menus(1,class_path=dict(order=["pilot","scout"])).status_code == 422
        assert hosted.client.request(
            "POST",path+"/starting-skills",session=session,origin=FRONTEND_ORIGIN,
            json=dict(query,classes="Wizard 1",level=1,view="spells",background="Sage"),
        ).status_code == 422
    assert spell_checks == ([("Pilot 3", 3)] if expected == 200 else [])
    picks = dict(program="1" * 64, picks={"path": ["reader"]})
    assert menus(1, feature_choices=picks).status_code == expected
    if expected == 200:
        assert spell_checks[-1][2].feature_choices.model_dump() == picks
        assert menus(2, feature_choices=picks).status_code == 409
        assert len(spell_checks) == 2
    else:
        assert not spell_checks
    paths = []
    monkeypatch.setattr(players, "compare_path", lambda _, level, history: paths.append((level, history.order)) or {})
    def check_order(version):
        return hosted.client.request("POST", path + "/class-options", session=session, origin=FRONTEND_ORIGIN,
            json=dict(query, classes="Scout 1 / Pilot 2", binding_version=version,
                      class_path=dict(order=["pilot","scout","pilot"])))
    checked = check_order(1)
    assert checked.status_code == expected
    if expected == 200:
        assert checked.headers["cache-control"] == "no-store"
        assert check_order(2).status_code == 409
    assert paths == ([(3, ["pilot","scout","pilot"])] if expected == 200 else [])
    def scores(version):
        return hosted.client.request("POST", path + "/starting-scores", session=session, origin=FRONTEND_ORIGIN, json=dict(native_world_id="test", binding_version=version))
    def skills(version):
        return hosted.client.request("POST", path + "/starting-skills", session=session, origin=FRONTEND_ORIGIN, json=dict(native_world_id="test", binding_version=version, classes="Wizard 1", level=1, background="Sage"))
    def feats(version):
        return hosted.client.request("POST", path + "/elective-choices", session=session, origin=FRONTEND_ORIGIN, json=dict(native_world_id="test", binding_version=version, classes="Wizard 1", level=1, background="Sage", species="Human"))
    monkeypatch.setattr(players.elective_choices, "begin", lambda *_: {"feats":[]})
    awards = feats(1)
    assert awards.status_code == expected
    if expected == 200:
        assert awards.headers["cache-control"] == "no-store"
        assert feats(2).status_code == 409
    training = skills(1)
    assert training.status_code == expected
    if expected == 200:
        assert training.headers["cache-control"] == "no-store"
        assert skills(2).status_code == 409
    result = scores(1)
    assert result.status_code == expected
    if expected == 200:
        assert result.headers["cache-control"] == "no-store"
        assert scores(2).status_code == 409
    inventory_path = path + "/inventory"
    assert hosted.client.request("GET", inventory_path + "?pc_id=test&revision=1&native_world_id=test&binding_version=1", session=session).status_code == expected
    correction = dict(pc_id="test", revision=1, native_world_id="test", binding_version=1, campaign="", graph_revision="r", expected=0,
                      operation_id="12345678-1234-1234-1234-123456789000", name="Gem", observation=dict(session=1, state="carried", note="GM"))
    assert hosted.client.request("POST", inventory_path, session=session, origin=FRONTEND_ORIGIN, json=correction).status_code == expected
    monkeypatch.setattr(players, "catalog", lambda *_: pytest.fail("unexpected graph projection"))
    record = players.store.Snapshot(
        pc_id="test", revision=1, operation_id=uuid4(), digest="a" * 64,
        created_at="2026-01-01T00:00:00Z",
        sheet=players.store.Sheet(name="Sample", classes="Bard 4 / Fighter 2",
                                  level=6, proficiency=2, extraction="manual"),
    )
    monkeypatch.setattr(players.store, "history", lambda scope, pc: [record])
    from apps.live_control_server.services import attack_worker
    monkeypatch.setattr(attack_worker, "ask", lambda _: {"total": 6, "bonus": 3})
    for suffix in ("?view=sheets", "?pc_id=test&view=sheets"):
        fast = hosted.client.request("GET", path + suffix, session=session)
        assert fast.status_code == expected
        if expected == 200:
            assert fast.json()["graph_revision"] is None
            assert fast.json()["sheets"] == [
                {**record.model_dump(mode="json"), "progression": {"total": 6, "bonus": 3}}
            ]
    binary = hosted.client.request("POST", path, session=session, origin=FRONTEND_ORIGIN,
                                   headers={"Content-Type": players.SHEET_MEDIA_TYPE}, content=b"{}\n%PDF-test")
    assert binary.status_code == (422 if expected == 200 else 403)
    result = hosted.client.request("POST", path, session=session, origin=FRONTEND_ORIGIN,
                                   headers={"Content-Type": "application/json"}, content=b"{}")
    assert result.status_code == (422 if expected == 200 else 403), result.text


@pytest.mark.parametrize("session, expected", [("owner-session", 200), ("other-session", 403)])
@pytest.mark.parametrize("suffix", ["", "?trace=true"])
def test_players_visual_import_is_owner_only(hosted, monkeypatch, session, expected, suffix):
    from apps.live_control_server.routes import players
    from apps.live_control_server.services import player_import

    calls = []

    async def extract(pages, recheck):
        await recheck()
        calls.append(pages)
        return {"name": "Test"}

    monkeypatch.setattr(players.graph, "_resolve_binding", lambda _: {"native_world_id": "test", "binding_version": 1})
    monkeypatch.setattr(players, "validate_pdf", lambda _: 1)
    monkeypatch.setattr(player_import, "render", lambda *_: ["page"])
    monkeypatch.setattr(player_import, "extract", extract)
    result = hosted.client.request(
        "POST", "/api/live/worlds/managed/players/extract"+suffix, session=session, origin=FRONTEND_ORIGIN,
        headers={"Content-Type": "application/pdf"}, content=b"%PDF-illustration",
    )
    assert result.status_code == expected, result.text
    if expected == 200 and suffix:
        assert result.headers["cache-control"] == "no-store"
        assert result.json()["draft"] == {"name": "Test"}
        assert result.json()["trace"]["gaps"] == ["No provider request captured."]
    else:
        assert "trace" not in result.json()
    assert calls == ([["page"]] if expected == 200 else [])


def test_character_reading_owner_round_trip(hosted, monkeypatch, application_state_dsn):
    from uuid import uuid4
    from apps.live_control_server.routes import players
    from tests.test_character_evidence import sheet, widget, NameObject

    path = "/api/live/worlds/managed/players/reading"
    binding = {"native_world_id": "test", "binding_version": 1}
    monkeypatch.setattr(players.graph, "_resolve_binding", lambda _: binding.copy())
    monkeypatch.setattr(players, "catalog", lambda *_: pytest.fail("unexpected graph projection"))
    pdf, _ = sheet([widget("Actions", "Jump - Move.", FT=NameObject("/Tx"))])
    saved = players.store.append(
        players.store.Scope(world_id="managed", native_world_id="test"), pc_id="pc",
        operation_id=uuid4(), expected=0, pdf=pdf,
        sheet=players.store.Sheet(name="Pilot", level=4, extraction="widgets"),
    )
    pin = dict(**binding, pc_id="pc", revision=1)
    preview = dict(pin, digest=saved.digest)
    call = hosted.client.request
    index = path + "/inventory"
    assert call("GET", index, params=binding, session="other-session").status_code == 403
    assert call("GET", index, params=dict(binding, binding_version=3)).status_code == 409
    with monkeypatch.context() as patch:
        patch.setattr(players.store, "source", lambda *_: pytest.fail("unexpected PDF"))
        response = call("GET", index, params=binding)
        assert response.headers["cache-control"] == "no-store"
        assert response.json()[0]["base"] is None
    for method, suffix, kwargs in [
        ("GET", "", dict(params=pin)),
        ("POST", "/preview", dict(json=preview)),
        ("POST", "/accept", dict(json={})),
    ]:
        assert call(method, path + suffix, session="other-session", **kwargs).status_code == 403
    assert call("POST", path + "/preview", json=preview, origin="https://else.invalid").status_code == 403
    assert call("POST", path + "/preview", json=dict(preview, binding_version=2)).status_code == 409
    assert call("POST", path + "/preview", json=dict(preview, digest="a"*64)).status_code == 409
    response = call("POST", path + "/preview", json=preview)
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["reading"]["interpretation"]["review"] == "draft"
    assert call("GET", path, params=pin).json() is None
    assert call("GET", path, params=dict(pin, base=data["base"])).json() == data
    body = dict(pin, expected=None, base=data["base"], changes=[], operation_id=str(uuid4()))
    assert call("POST", path + "/accept", json=dict(body, author="forged")).status_code == 422
    monkeypatch.setattr(players.store, "source", lambda *_: pytest.fail("unexpected PDF read"))
    with monkeypatch.context() as patch:
        publish = players.readings.publish
        def revoke(pin, *, recheck, **kwargs):
            def before_commit():
                patch.delitem(hosted.records, "managed")
                recheck()
            return publish(pin, recheck=before_commit, **kwargs)
        patch.setattr(players.readings, "publish", revoke)
        assert call("POST", path + "/accept", json=body).status_code == 403
    assert call("GET", path, params=pin).json() is None
    accepted = call("POST", path + "/accept", json=body)
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["interpretation"]["review"] == "accepted"
    assert call("POST", path + "/accept", json=body).json() == accepted.json()
    first = accepted.json()["interpretation"]["version"]
    edit = dict(body, expected=first, operation_id=str(uuid4()), changes=[
        dict(change=dict(kind="label", target="e0", replacement="Sprint"), assertion="My title")
    ])
    changed = call("POST", path + "/accept", json=edit)
    assert changed.status_code == 200, changed.text
    result = call("GET", path, params=pin)
    assert result.headers["cache-control"] == "no-store"
    assert result.json()["reading"]["interpretation"]["entries"][0]["label"] == "Sprint"
    assert call("GET", path, params=dict(pin, version=first)).json()["reading"] == accepted.json()
    assert call("POST", path + "/accept", json=dict(edit, operation_id=str(uuid4()))).status_code == 409
    binding["binding_version"] = 2
    assert call("GET", path, params=pin).status_code == 409


def test_character_reading_visual_review_after_empty_preview(hosted, monkeypatch, application_state_dsn):
    from uuid import uuid4
    from apps.live_control_server.routes import players
    from tests.test_character_evidence import sheet

    binding = {"native_world_id": "test", "binding_version": 1}
    monkeypatch.setattr(players.graph, "_resolve_binding", lambda _: binding.copy())
    pdf, _ = sheet([], [])
    saved = players.store.append(
        players.store.Scope(world_id="managed", native_world_id="test"), pc_id="scan",
        operation_id=uuid4(), expected=0, pdf=pdf,
        sheet=players.store.Sheet(name="Test", level=3, extraction="manual"),
    )
    path = "/api/live/worlds/managed/players/reading"
    pin = dict(**binding, pc_id="scan", revision=1)
    preview = dict(pin, digest=saved.digest)
    call = hosted.client.request
    first = call("POST", path + "/preview", json=preview).json()
    assert first["exceptions"][0]["text"].strip() == "Unplaced text"
    decision = dict(pin, expected=None, base=first["base"], changes=[], operation_id=str(uuid4()))
    assert call("POST", path + "/accept", json=decision).status_code == 422
    assert call("GET", path, params=pin).json() is None
    region = dict(page=1, path=["Notes"], text="Unplaced text", locator=dict(rectangle=[0, 0, 1, 1]))
    for invalid in [[region], [dict(region, text=" "), dict(region, page=2, text=" ")]]:
        assert call("POST", path + "/preview", json=dict(preview, regions=invalid)).status_code == 422
    preview["regions"] = [region, dict(region, page=2)]
    second = call("POST", path + "/preview", json=preview)
    assert second.status_code == 200, second.text
    accepted = call("POST", path + "/accept", json=dict(decision, base=second.json()["base"]))
    assert accepted.status_code == 200, accepted.text
    assert len(accepted.json()["evidence"]["spans"]) == 2


def test_character_reading_unsaved_upload(hosted, monkeypatch):
    from hashlib import sha256
    from apps.live_control_server.routes import players
    from tests.test_character_evidence import sheet, widget, NameObject

    path = "/api/live/worlds/managed/players/reading/upload"
    binding = {"native_world_id": "test", "binding_version": 1}
    monkeypatch.setattr(players.graph, "_resolve_binding", lambda _: binding.copy())
    monkeypatch.setattr(players.readings, "stage", lambda *a, **k: pytest.fail("stored preview"))
    monkeypatch.setattr(players, "catalog", lambda *_: pytest.fail("unexpected graph projection"))
    pdf, _ = sheet([widget("Actions", "Jump - Move.", FT=NameObject("/Tx"))])

    def upload(content=pdf, mime="application/pdf", **kwargs):
        return hosted.client.request("POST", path, content=content,
                                     headers={"Content-Type": mime}, **kwargs)

    assert upload(session="other-session").status_code == 403
    assert upload(origin="https://else.invalid").status_code == 403
    assert upload(params={"world_id": "elsewhere"}).status_code == 403
    assert upload(mime="text/plain").status_code == 415
    assert upload(content=b"%PDF-broken").status_code == 422
    assert upload(content=b"x" * (20 * 1024 * 1024 + 1)).status_code == 413
    result = upload()
    assert result.status_code == 200, result.text
    assert result.headers["cache-control"] == "no-store"
    data = result.json()
    assert data["binding_version"] == 1
    reading = data["reading"]
    source = reading["evidence"]["source"]
    assert source["draft"] and source["revision"] is None
    assert source["sha256"] == sha256(pdf).hexdigest()
    assert reading["interpretation"]["entries"][0]["label"] == "Jump"
    interpret = players.interpret

    def rebind(extraction):
        binding["binding_version"] = 2
        return interpret(extraction)

    monkeypatch.setattr(players, "interpret", rebind)
    assert upload().status_code == 409


@pytest.mark.parametrize("dynamic,transfer", [(True, False), (False, False), (True, True), (False, True)])
def test_committed_plan_owner_rechecked_without_materializing_world(monkeypatch, dynamic, transfer):
    from fastapi import HTTPException
    from unittest.mock import AsyncMock, Mock
    from apps.live_control_server.services import workspace_document_registry as registry
    auth = access.hosted_auth
    monkeypatch.setattr(auth, "deployment_environment", lambda: auth.PRODUCTION_ENVIRONMENT)
    monkeypatch.setattr(access, "_hosted_subject", lambda request: OWNER)
    document_id = str(uuid4())
    record = registry.WorldOwnedPlanRecordV2(document_id=document_id, title="Fixture",
        world_id="managed", created_at="today", updated_at="today")
    request = SimpleNamespace(query_params={}, body=AsyncMock(return_value=b""),
                              state=SimpleNamespace(hosted_route_document_id=document_id))
    monkeypatch.setattr(registry, "get_workspace_document", lambda root, doc: record)
    monkeypatch.setattr(access, "get_world_container", lambda *_: pytest.fail("loaded full World"))
    granted = frozenset({"managed"}) if dynamic else frozenset()
    admission = Mock(side_effect=[granted, HTTPException(403) if dynamic and transfer else granted])
    monkeypatch.setattr(auth, "authorize_world_access", admission)
    owner = Mock(side_effect=[OWNER, "another" if transfer else OWNER])
    monkeypatch.setattr(catalog, "get_world_owner", owner)
    assert asyncio.run(access.resolve_hosted_committed_plan(request)) == "managed"
    committed = SimpleNamespace(kind="plan", world_id="managed", model_dump=lambda **kwargs: {"ok": True})
    monkeypatch.setattr(workspace_documents, "get_committed_playable_revision", lambda doc: committed)
    read = workspace_documents.get_workspace_document_current_committed_revision
    if transfer:
        with pytest.raises(HTTPException) as denied:
            read(document_id, request)
        assert denied.value.status_code == 403
    else:
        assert read(document_id, request) == {"ok": True}
    assert admission.call_count == 2
    assert owner.call_count == (0 if dynamic else 2)


@pytest.mark.parametrize("submit", [False, True])
@pytest.mark.parametrize("dynamic", [False, True])
@pytest.mark.parametrize("transfer", [False, True])
def test_conversation_admission_without_world_hydration(monkeypatch, submit, dynamic, transfer):
    from fastapi import HTTPException
    from unittest.mock import AsyncMock, Mock

    auth = access.hosted_auth
    monkeypatch.setattr(auth, "deployment_environment", lambda: auth.PRODUCTION_ENVIRONMENT)
    monkeypatch.setattr(access, "_hosted_subject", lambda request: OWNER)
    monkeypatch.setattr(access, "get_world_container", lambda *_: pytest.fail("loaded full World"))
    granted = frozenset({"managed"}) if dynamic else frozenset()
    admission = Mock(side_effect=[granted, HTTPException(403) if dynamic and transfer else granted])
    monkeypatch.setattr(auth, "authorize_world_access", admission)
    owner = Mock(side_effect=[OWNER, "another" if transfer else OWNER])
    monkeypatch.setattr(catalog, "get_world_owner", owner)
    request = SimpleNamespace(method="POST" if submit else "GET", query_params={},
        state=SimpleNamespace(hosted_route_world_id="managed"), body=AsyncMock(return_value=b""),
        json=AsyncMock(return_value={
            "schema": "dmb_agent_turn_request_v1", "client_thread_id": "thread", "turn_id": "turn",
            "surface": {"surface_id": "build", "instance_id": "build"},
            "owner_scope": {"kind": "world", "world_id": "managed"},
            "primary_work": None, "client_work_state": "none",
            "graph_request": {"mode": "none"}, "graph_selection": None, "message": "Question",
        }))
    resolve = access.resolve_hosted_chat_turn if submit else access.resolve_hosted_conversation_world
    assert asyncio.run(resolve(request)) == "managed"
    def verify():
        access.require_conversation_access(request, "managed", authorize_local=lambda _: pytest.fail("local"))
    if transfer:
        with pytest.raises(HTTPException) as denied:
            verify()
        assert denied.value.status_code == 403
    else:
        verify()
    assert admission.call_count == 2
    assert owner.call_count == (0 if dynamic else 2)


def test_published_rules_catalog_owner(hosted, monkeypatch):
    from apps.live_control_server.services import published_rules
    path = "/api/live/rules/books?world_id=managed"
    monkeypatch.setattr(published_rules, "catalog", lambda: {"books": []})
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "&world_id=foreign").status_code == 403
    response = hosted.client.request("GET", path)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {"books": []}


def test_published_rules_question_requires_world_owner(hosted, monkeypatch):
    from apps.live_control_server.services import published_rules as books
    path = "/api/live/rules/worlds/managed/ask"
    body = {"book":"new", "edition":"b"*64, "history":[], "question":"Hello?"}
    monkeypatch.setattr(books, "retrieve", lambda *_: books.Packet(edition="b"*64, passages=[]))
    assert hosted.client.request("POST", path, session="other-session", json=body).status_code == 403
    response = hosted.client.request("POST", path, json=body)
    assert response.status_code == 200, response.text
    assert response.json() == {"kind":"answer", "passages":[], "segments":[]}


def test_owner_deletion_default_disabled_and_transport(hosted):
    assert hosted.client.request("GET", COLLECTION).json()["deletion_available"] is False
    path = COLLECTION + "/deletion"
    body = dict(action="preview", world_ids=["managed"])
    post = hosted.client.request
    assert post("POST", path, json=body, session=None).status_code == 401
    assert post("POST", path, json=body, origin="https://foreign.example.test").status_code == 403
    assert post("POST", path+"?scope=all", json=body).status_code == 403
    recovery = dict(body, action="recover", operation_ids=[str(uuid4())])
    large = dict(action="recover", world_ids=["w"*60 + str(n) for n in range(64)],
                 operation_ids=[str(uuid4()) for _ in range(64)])
    for payload in (dict(action="pending"), body, recovery, large, dict(recovery, action="confirm", confirmation="a"*64)):
        response = post("POST", path, json=payload)
        assert response.status_code == 503, response.text
        assert response.json()["detail"]["code"] == "world_deletion_disabled"
    for payload in (dict(body, owner=OWNER), dict(body, world_ids=["managed"]*2),
                    dict(recovery, operation_ids=[]), dict(recovery, operation_ids=["bad"]),
                    dict(recovery, action="confirm"), dict(recovery, confirmation="a"*64)):
        assert post("POST", path, json=payload).status_code == 422


@pytest.mark.parametrize("interrupt", [False, True])
def test_owner_deletion_review_confirm_and_recovery(interrupt, hosted, application_state_dsn, monkeypatch, tmp_path):
    import psycopg
    from psycopg.types.json import Jsonb
    from dungeonmind.domain.canonical import canonical_sha256
    from application_state.world_catalog import service
    from apps.live_control_server.routes.world_deletion import WorldDeletionProvider
    from apps.live_control_server.services.world_local_review import local_inventory

    monkeypatch.setenv("DMB_ARTIFACT_DATA_ROOT", str(tmp_path))
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("REVOKE EXECUTE ON FUNCTION workspace.private_conversation_stamp(text,text,text) FROM PUBLIC")
        conn.execute("REVOKE EXECUTE ON FUNCTION workspace.guest_graph_blocked(text,text,text) FROM PUBLIC")
    service.save_world(_record("managed", OWNER, "native:managed"), expected_revision=0)
    counts = dict(objects=0, assertions=0, evidence_refs=0, source_records=0, source_bytes=0,
                  citations=0, publications=0, revisions=0, receipts=0)
    calls = []

    def preview(*, actor_subject, operation_id, local):
        from dataclasses import asdict
        calls.append(("preview", actor_subject, str(operation_id)))
        request = dict(asdict(local.binding), operation_id=str(operation_id), target_kind="world",
                       target_id=local.binding.space_id, expected_revision_id="head",
                       inventory_sha256=canonical_sha256(local_inventory(local)))
        native = dict(schema_version="dm_deletion_preview_v1", request=request)
        native["preview_sha256"] = canonical_sha256(native)
        provider = dict(owner_id=actor_subject, target=dict(space_id=local.binding.space_id), blockers=[],
                        authority_version=native["preview_sha256"], affected=counts, protected_shared=counts,
                        confirmation="private-confirmation", purge_id="purge:"+operation_id.hex*2)
        return native, provider

    def dispatch(*, actor_subject, operation_id):
        calls.append(("dispatch", actor_subject, str(operation_id)))
        if not interrupt:
            finish(operation_id)

    def readback(*, actor_subject, operation_id):
        calls.append(("readback", actor_subject, str(operation_id)))

    def settle(*, actor_subject, operation_id):
        calls.append(("settle", actor_subject, str(operation_id)))
        finish(operation_id)

    def finish(operation_id):
        with psycopg.connect(application_state_dsn, autocommit=True) as conn:
            key, digest, version = conn.execute("""SELECT purge_id,request_sha256,preview_sha256
                FROM workspace.purge_operation WHERE operation_id=%s""", (operation_id,)).fetchone()
            receipt = dict(request_sha256=digest, preview_sha256=version, purge_id=key)
            conn.execute("UPDATE workspace.purge_operation SET acknowledgement_sha256=%s WHERE operation_id=%s",
                         (canonical_sha256(receipt), operation_id))
            conn.execute("UPDATE workspace.purge_operation SET receipt=%s WHERE operation_id=%s",
                         (Jsonb(receipt), operation_id))

    hosted.app.state.world_deletion_provider = WorldDeletionProvider(preview, dispatch, readback, settle)
    assert hosted.client.request("GET", COLLECTION).json()["deletion_available"] is True
    path = COLLECTION + "/deletion"
    post = hosted.client.request
    assert post("POST", path, json=dict(action="pending", subject=OWNER)).status_code == 422
    response = post("POST", path, json=dict(action="pending"))
    assert response.json() == {"subject": OWNER, "operations": []}
    assert response.headers["cache-control"] == "no-store"
    oversized = json.dumps(dict(action="preview", world_ids=["managed"])).ljust(16385)
    assert post("POST", path, content=oversized, headers={"Content-Type": "application/json"}).status_code == 403
    assert not calls
    response = post("POST", path, json=dict(action="preview", world_ids=["managed", "not-allowlisted"]))
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    assert "private-confirmation" not in response.text
    assert response.json()["unavailable"] == ["not-allowlisted"]
    summary = response.json()["eligible"]
    op = summary["worlds"][0]["operation_id"]
    recovery = dict(action="recover", world_ids=["managed"], operation_ids=[op])
    confirm = dict(recovery, action="confirm", confirmation=summary["confirmation"])
    assert post("POST", path, json=dict(confirm, confirmation="0"*64)).status_code == 409
    with monkeypatch.context() as patch:
        patch.setenv(HOSTED_WORLD_ACCESS_ENV, json.dumps({"foreign": [OWNER]}))
        assert post("POST", path, json=confirm).status_code == 409
    assert calls == [("preview", OWNER, op)] * 2
    assert post("POST", path, json=recovery).json() == {"managed": "not_started"}
    assert post("POST", path, json=confirm).json() == {"managed": "unavailable"}
    assert calls == [("preview", OWNER, op)] * 3
    calls.clear()
    fresh = post("POST", path, json=dict(action="preview", world_ids=["managed"]))
    summary = fresh.json()["eligible"]
    previous, op = op, summary["worlds"][0]["operation_id"]
    assert previous != op
    recovery = dict(action="recover", world_ids=["managed"], operation_ids=[op])
    confirm = dict(recovery, action="confirm", confirmation=summary["confirmation"])
    expected = [("preview", OWNER, op)] * 2 + [("dispatch", OWNER, op)]
    if interrupt:
        assert post("POST", path, json=confirm).json() == {"managed": "recover_native"}
        expected.append(("readback", OWNER, op))
        assert calls == expected
        assert post("POST", path, json=recovery).json() == {"managed": "complete"}
        expected.append(("settle", OWNER, op))
    else:
        assert post("POST", path, json=confirm).json() == {"managed": "complete"}
    # The same response as stale consent can follow a successful first dispatch.
    replay = post("POST", path, json=confirm)
    assert replay.status_code == 409
    assert replay.json()["detail"]["code"] == "world_review_changed"
    with psycopg.connect(application_state_dsn) as conn:
        assert not conn.execute("SELECT FROM workspace.expired_world_review WHERE world_id='managed'").fetchall()
    assert post("POST", path, json=recovery).json() == {"managed": "complete"}
    assert post("POST", path, json=recovery, session="other-session").json() == {"managed": "unavailable"}
    assert calls == expected


def test_combat_effect_history_requires_owner_and_rechecks_binding(hosted, monkeypatch):
    from types import SimpleNamespace as Row
    from uuid import uuid4
    from apps.live_control_server.routes import combat_encounters as routes
    from apps.live_control_server.services import world_creature_selection as creatures
    from application_state.world_mechanics.types import WorldMechanicsTarget
    from graph_memory.vnext.domain_runtime import mechanical_domain

    assert mechanical_domain().domain_revision == "3"
    encounter = uuid4()
    path = f"/api/live/combat/encounters/{encounter}/effect-history?world_id=managed"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "&world_id=other").status_code == 403
    monkeypatch.setattr(routes, "_verified_world", lambda world_id: world_id)
    def target(key):
        return WorldMechanicsTarget(managed_world_id="managed", native_world_id="native", binding_version=1,
            graph_revision_id="r1", node_id=key, label=key, kind="npc", role="npc", campaign_scope="camp")
    targets = (target("hybrid"), target("caelynn"))
    view = creatures.CreatureCatalog("managed", "native", 1, "r1", "r1", targets, "complete")
    monkeypatch.setattr(creatures, "catalog", lambda _: view)
    monkeypatch.setattr(creatures.native, "binding", lambda _: dict(native_world_id="native", binding_version=1))
    span = Row(effect="g", name="Grappled", source="hybrid", targets=["caelynn","custom"],
               began=0, applied=2, ended=None, stop_after=None)
    history = Row(stream="run", ticks=[Row(id=str(i), number=i+4) for i in range(4)], intervals=[span])
    draft = Row(entities=[Row(id=t.node_id,world_identity=t) for t in targets], effects=Row(history=history))
    record = Row(encounter_id=encounter, world_id="managed", revision=4, draft=draft)
    monkeypatch.setattr(routes.combat_encounters, "get_world_combat_encounter", lambda **kw: record)
    result = hosted.client.request("GET",path)
    assert result.status_code == 200, result.text
    before = result.json()
    assert before["local"] == 1 and len(before["edges"]) == 1
    assert before == hosted.client.request("GET",path).json()
    draft.entities.append(Row(id="old", world_identity=target("old").model_copy(update={"graph_revision_id":"r0"})))
    span.targets.append("old")
    run_id = uuid4()
    from apps.live_control_server.routes import combat_run_encounters as run_routes
    monkeypatch.setattr(run_routes, "_verified_world", lambda world_id: world_id)
    run_path = f"/api/live/combat/run-encounters/{run_id}/scenes/scene:test/encounters/{encounter}/effect-history?world_id=managed"
    def scoped(**kw):
        assert kw["scope"].run_id == run_id and kw["scope"].scene_id == "scene:test"
        return record
    monkeypatch.setattr(routes.combat_encounters, "get_world_combat_encounter", scoped)
    assert hosted.client.request("GET", run_path, session="other-session").status_code == 403
    mixed = hosted.client.request("GET", run_path)
    assert mixed.status_code == 200, mixed.text
    assert mixed.json()["local"] == 2 and mixed.json()["edges"] == before["edges"]
    monkeypatch.setattr(routes.combat_encounters, "get_world_combat_encounter", lambda **kw: record)
    span.ended, span.stop_after, record.revision = 3, 1, 5
    edge, = hosted.client.request("GET",path).json()["edges"]
    assert edge["id"] == before["edges"][0]["id"]
    assert edge["temporal_scope"]["payload"]["stop"]["position"] == 2
    assert edge["recorded"]["position"] == 3
    monkeypatch.setattr(creatures.native, "binding", lambda _: dict(native_world_id="native", binding_version=2))
    assert hosted.client.request("GET",path).status_code == 409


@pytest.mark.parametrize("world, session, expected", [
    ("managed", "owner-session", 200),
    ("managed", "other-session", 403),
    ("foreign", "owner-session", 403),
    ("managed&world_id=foreign", "owner-session", 403),
])
def test_cited_page_requires_current_owner(hosted, monkeypatch, world, session, expected):
    from application_state.content import pages

    calls = []
    monkeypatch.setattr(pages, "cited_recap", lambda *args: calls.append(args))
    path = "/api/live/workspace-documents/pages/cited-recap"
    source = "srev:" + "a" * 64
    digest = "b" * 64
    response = hosted.client.request(
        "GET", f"{path}?world_id={world}&source={source}&digest={digest}", session=session,
    )
    assert response.status_code == expected, response.text
    assert calls == ([("managed", source, digest)] if expected == 200 else [])
    if expected == 200:
        assert response.json() is None
        assert "no-store" in response.headers["cache-control"]


def test_hosted_cast_requires_both_world_scopes(hosted, monkeypatch):
    from uuid import uuid4
    from apps.live_control_server.main import HOSTED_WORLD_SCOPE_RESOLVERS
    from apps.live_control_server.routes import combat_encounters, players
    from apps.live_control_server.services import combat_cast, hosted_native_graph_access as access

    route = "/api/live/combat/encounters/{encounter_id}/cast"
    assert HOSTED_WORLD_SCOPE_RESOLVERS["POST", route] is access.resolve_hosted_combat_cast
    encounter = uuid4()
    path = route.format(encounter_id=encounter) + "?world_id=managed"
    monkeypatch.setattr(combat_encounters, "_verified_world", lambda world: world)
    monkeypatch.setattr(players.graph, "_resolve_binding", lambda _: {"native_world_id": "native", "binding_version": 1})
    calls = []

    def handle(scope, owner, key, attempt, recheck, *, binding_version, principal):
        assert binding_version == 1 and owner == principal.subject
        recheck()
        calls.append((scope.world_id, owner, key))
        return {"status": "verified"}

    monkeypatch.setattr(combat_cast, "handle", handle)
    post = hosted.client.request
    body = {"revision": 1, "undo": str(uuid4())}
    assert post("POST", path, json=body, session="other-session").status_code == 403
    assert post("POST", path, json=body, origin="https://other.invalid").status_code == 403
    assert post("POST", path + "&world_id=foreign", json=body).status_code == 403
    assert calls == []
    for payload in [body, dict(revision=1, cast=str(uuid4()), actor="a", version="a"*64, occurrence="s")]:
        result = post("POST", path, json=payload)
        assert result.status_code == 200, result.text
    assert calls == [("managed", f"hosted_dms:{OWNER}", encounter)] * 2


def test_hosted_trace_export(hosted, monkeypatch):
    from datetime import UTC, datetime
    from unittest.mock import Mock
    from apps.live_control_server.routes import agent
    from apps.live_control_server.services import trace_export
    from application_state.agent_conversation.context_trace import TurnContextTraceV1

    service = Mock()
    trace = TurnContextTraceV1(trace_id=uuid4(), world_id="managed", conversation_id=uuid4(),
        turn_id=uuid4(), attempt=1, execution_start_sequence=0, started_at=datetime.now(UTC), observations=[])
    service.list_context_trace_attempts.return_value = [trace]
    monkeypatch.setattr(agent, "_verified_world_id", lambda world: world)
    monkeypatch.setattr(agent, "_conversation_service", lambda request: service)
    path = f"/api/live/agent/worlds/managed/conversation/turns/{trace.turn_id}/context-trace/{trace.trace_id}/export"
    assert hosted.client.request("GET", path, session="other-session").status_code == 403
    assert hosted.client.request("GET", path + "?world_id=foreign").status_code == 403
    service.list_context_trace_attempts.assert_not_called()
    assert hosted.client.request("GET", path).status_code == 200

    def transfer(*args):
        hosted.records["managed"] = hosted.records["managed"].model_copy(update={"owner_subject": OTHER_OWNER})
        return {"private":"private-body"}

    monkeypatch.setattr(trace_export, "export_attempt", transfer)
    denied = hosted.client.request("GET", path)
    assert denied.status_code == 403 and "private-body" not in denied.text


def test_hosted_equipment_requires_both_world_scopes(hosted, monkeypatch):
    from uuid import uuid4
    from apps.live_control_server.main import HOSTED_WORLD_SCOPE_RESOLVERS
    from apps.live_control_server.routes import combat_encounters, players
    from apps.live_control_server.services import combat_equipment, hosted_native_graph_access as access

    route = "/api/live/combat/encounters/{encounter_id}/equipment"
    assert HOSTED_WORLD_SCOPE_RESOLVERS["POST", route] is access.resolve_hosted_combat_cast
    encounter = uuid4()
    path = route.format(encounter_id=encounter) + "?world_id=managed"
    monkeypatch.setattr(combat_encounters, "_verified_world", lambda world: world)
    monkeypatch.setattr(players.graph, "_resolve_binding", lambda _: {"native_world_id": "native", "binding_version": 1})
    calls = []

    def handle(scope, version, principal, key, change, recheck):
        recheck()
        calls.append((scope.world_id, version, principal.subject, key))
        return {"status": "verified"}

    monkeypatch.setattr(combat_equipment, "handle", handle)
    post = hosted.client.request
    body = dict(revision=1, actor="a", equipment="clear", operation=str(uuid4()))
    assert post("POST", path, json=body, session=None).status_code == 401
    assert post("POST", path, json=body, session="other-session").status_code == 403
    assert post("POST", path, json=body, origin="https://other.invalid").status_code == 403
    assert post("POST", path + "&world_id=foreign", json=body).status_code == 403
    assert calls == []
    result = post("POST", path, json=body)
    assert result.status_code == 200, result.text
    assert calls == [("managed", 1, f"hosted_dms:{OWNER}", encounter)]


def test_direction_owner(hosted, monkeypatch):
    from contextlib import nullcontext
    from apps.live_control_server.routes import creative_direction as route

    calls = []
    monkeypatch.setattr(route, "checked_unit_of_work", nullcontext)

    def read(conn, world_id, *, authorize_world):
        authorize_world(world_id)
        calls.append(world_id)

    monkeypatch.setattr(route.direction, "read", read)
    path = "/api/live/worlds/managed/creative-direction"
    response = hosted.client.request("GET", path)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    other = path.replace("managed", "foreign")
    assert hosted.client.request("GET", other).status_code == 403
    assert hosted.client.request("GET", other + "/history").status_code == 403
    body = dict(expected_revision=0, markdown="personal", enabled=True)
    assert hosted.client.request("POST", other, json=body).status_code == 403
    assert hosted.client.request("POST", other + "/draft", json={"question": "Help"}).status_code == 403
    assert calls == ["managed"]


def test_graph_paths_require_current_owner_and_exact_revision(hosted, monkeypatch):
    from apps.live_control_server.services import native_graph_paths
    from unittest.mock import Mock

    x = hosted
    binding = x.lane.bound
    revision = x.lane.repo.get_head(binding["native_world_id"]).head_revision_id
    body = dict(managed_world_id="managed", native_world_id=binding["native_world_id"],
                binding_version=3, revision_id=revision)
    empty = SimpleNamespace(claims={}, roles={})
    roles = Mock(return_value=(empty, None, {}))
    monkeypatch.setattr(native_graph_paths, "_roles", roles)
    assert x.client.post("paths", json=body, session="other-session").status_code == 403
    assert x.client.post("paths", json=body, origin="https://foreign.example.test").status_code == 403
    for key, value in [("binding_version", 2), ("revision_id", "older"), ("native_world_id", "other")]:
        response = x.client.post("paths", json={**body, key:value})
        assert response.status_code == 409, response.text
    roles.assert_not_called()
    response = x.client.post("paths", json=body)
    assert response.status_code == 200, response.text
    assert response.json()["claims"] == []
    assert response.json()["scope"]["revision_id"] == revision
    assert "no-store" in response.headers["cache-control"]
    assert "content-encoding" not in response.headers

    def revoke(bound):
        x.records["managed"] = x.records["managed"].model_copy(update={"owner_subject": OTHER_OWNER})
        return empty, None, {}

    roles.side_effect = revoke
    denied = x.client.post("paths", json=body)
    assert denied.status_code == 403 and "claims" not in denied.json()


@pytest.mark.parametrize("route", ["paths", "sessions"])
def test_graph_owner_views_negotiate_lossless_gzip(hosted, monkeypatch, route):
    from apps.live_control_server.services import native_graph_paths

    binding = hosted.lane.bound
    revision = hosted.lane.repo.get_head(binding["native_world_id"]).head_revision_id
    body = {"managed_world_id": "managed"}
    if route == "paths":
        body.update(
            native_world_id=binding["native_world_id"],
            binding_version=3,
            revision_id=revision,
        )
    context = SimpleNamespace(
        head=SimpleNamespace(revision_id=revision, source_epoch=1),
        database=None, projection="owner", domain=None, profile=None,
    )
    monkeypatch.setattr(native_graph_paths, "_retained", native_graph_paths._LastIndex())
    monkeypatch.setattr(native_graph_paths.admission, "record_name_scope", lambda *_: context)
    monkeypatch.setattr(native_graph_paths, "_support", lambda _: "active")
    monkeypatch.setattr(
        native_graph_paths, "read_visible_record_facts",
        lambda *args, **kwargs: SimpleNamespace(head=context.head, assertions=()),
    )
    monkeypatch.setattr(native_graph_paths, "_roles", lambda _: (SimpleNamespace(claims={}, roles={}), None, {}))
    summary = "Évidence and terms. " * 1500
    monkeypatch.setattr(native_graph_paths, "project_narrative", lambda *_: {"summary": summary})

    def read(encodings, **kwargs):
        return hosted.client.post(
            route, json=body, headers={"Accept-Encoding": encodings}, **kwargs,
        )

    identity = read("identity")
    assert identity.status_code == 200, identity.text
    assert identity.json()["narrative"] == {"summary": summary}
    assert "no-store" in identity.headers["cache-control"]
    assert "content-encoding" not in identity.headers
    assert "x-buddy-sessions-view" not in identity.headers

    for encodings in ("br, GZip", "*;q=0.5", "gzip;q=0.6, identity;q=0.4"):
        compressed = read(encodings)
        assert compressed.status_code == 200
        assert compressed.content == identity.content
        assert compressed.headers["content-type"] == identity.headers["content-type"]
        assert compressed.headers["content-encoding"] == "gzip"
        assert int(compressed.headers["content-length"]) < len(identity.content) // 2
        assert "accept-encoding" in compressed.headers["vary"].lower()
        assert compressed.headers["cache-control"] == identity.headers["cache-control"]

    for encodings in ("", "x-gzip-other", "gzip;q=0,*;q=1", "gzip;q=0.2, identity;q=1", "gzip, gzip;q=0"):
        response = read(encodings)
        assert response.status_code == 200
        assert response.content == identity.content
        assert "content-encoding" not in response.headers
        assert "accept-encoding" in response.headers["vary"].lower()

    denied = read("gzip", session="other-session")
    assert denied.status_code == 403
    assert "content-encoding" not in denied.headers
    assert "narrative" not in denied.json()


def test_graph_paths_current_facts_recheck_source_epoch(hosted, monkeypatch):
    from apps.live_control_server.services import native_graph_paths as service
    from dataclasses import replace
    from dungeonmind.infrastructure.postgres.record_head import RecordHead
    from unittest.mock import Mock
    from time import monotonic

    monkeypatch.setattr(service, "_retained", service._LastIndex())
    elapsed = [0]
    monkeypatch.setattr(service, "monotonic", lambda: monotonic() + elapsed[0])
    generation = ["start"]
    monkeypatch.setattr(service, "_support", lambda _: generation[0])
    bound = hosted.lane.bound
    body = dict(managed_world_id="managed", native_world_id=bound["native_world_id"],
                binding_version=3, revision_id="revision")
    initial_head = RecordHead(bound["native_world_id"], "revision", "schema", None, None, 1)
    context = SimpleNamespace(head=initial_head, database=object(), projection="owner", domain=None, profile=None)
    proof = Mock(return_value=False)
    monkeypatch.setattr(service, "record_source_release_is_current", proof)
    monkeypatch.setattr(service.admission, "record_name_scope", lambda *_: context)
    monkeypatch.setattr(service.inspection, "presentation_records", Mock(side_effect=AssertionError))
    roles = Mock(return_value=(SimpleNamespace(claims={}, roles={}), None, {}))
    monkeypatch.setattr(service, "_roles", roles)

    def read(database, *, query, authorize, request, **kwargs):
        assert authorize(None, query, request)
        assert not authorize(None, query, "other")
        assert query.predicates == {"dnd5e:summary", "dnd5e:name", "dnd5e:associated_with"}
        assert query.root_metadata_schema == "dungeonbuddy.domain_metadata:world_context_v1"
        assert query.literal_text_predicates == {"dnd5e:name", "dnd5e:summary"}
        return SimpleNamespace(head=context.head, assertions=())

    facts = Mock(side_effect=read)
    monkeypatch.setattr(service, "read_visible_record_facts", facts)
    assert hosted.client.post("paths", json={**body, "revision_id":"old"}).status_code == 409
    roles.assert_not_called()
    response = hosted.client.post("paths", json=body)
    assert response.status_code == 200, response.text
    assert response.json()["scope"]["scope_mode"] == "world"

    elapsed[0] = 91
    assert hosted.client.post("paths", json=body).json() == response.json()
    assert facts.call_count == 1 and roles.call_count == 3
    generation[0] = "changed"
    assert hosted.client.post("paths", json=body).status_code == 200
    assert facts.call_count == 2

    def change_support(_):
        generation[0] = "revoked"
        return SimpleNamespace(claims={}, roles={}), None, {}

    roles.side_effect = change_support
    assert hosted.client.post("paths", json=body).status_code == 409
    assert facts.call_count == 2

    def change_source(_):
        context.head = replace(initial_head, source_epoch=2)
        return SimpleNamespace(claims={}, roles={}), None, {}

    roles.side_effect = change_source
    proof.assert_not_called()
    assert hosted.client.post("paths", json=body).status_code == 409
    proof.assert_called_once_with(context.database, space_id=initial_head.space_id, acquired_epoch=1)

    proof.return_value = True
    context.head = initial_head
    assert hosted.client.post("paths", json=body).json() == response.json()

    def change_revision(_):
        context.head = replace(initial_head, revision_id="new", source_epoch=2)
        return SimpleNamespace(claims={}, roles={}), None, {}

    context.head = initial_head
    proof.reset_mock()
    roles.side_effect = change_revision
    assert hosted.client.post("paths", json=body).status_code == 409
    proof.assert_not_called()


def test_graph_paths_only_open_pinned_spans(monkeypatch):
    from apps.live_control_server.services import native_graph_paths as service
    from dataclasses import replace
    from dungeonmind.infrastructure.postgres.record_head import RecordHead
    from types import SimpleNamespace as NS
    from unittest.mock import Mock

    head = RecordHead("world", "revision", "schema", None, None, 4)
    context = NS(head=head, domain="domain", database=object())
    proof = Mock(return_value=False)
    monkeypatch.setattr(service, "record_source_release_is_current", proof)
    keys = ("first", "missing", "other")
    catalog = NS(source_authority_epoch=4, sources=[
        NS(origin=NS(object_id="document"), evidence_ref_ids=keys),
    ])
    batch = NS(passages=(NS(text="A", source_authority_epoch=3), None,
                         NS(text="B", source_authority_epoch=5)))

    def open_catalog(repo, *, authorize, evidence_ref_ids, **kwargs):
        assert authorize(None, "world", "revision")
        assert not authorize(None, "other", "revision")
        assert evidence_ref_ids == keys
        return "selected"

    monkeypatch.setattr(service.admission, "record_name_scope", lambda *_: context)
    monkeypatch.setattr(service.explorer, "_assert_binding", lambda *a, **kw: None)
    monkeypatch.setattr(service.explorer.native, "read_repository", lambda: None)
    monkeypatch.setattr(service, "open_record_source_catalog_if_active", open_catalog)
    monkeypatch.setattr(service, "list_admitted_native_text_sources", lambda *a, **kw: catalog)
    monkeypatch.setattr(service, "open_admitted_native_evidence_spans", lambda *_: batch)
    assert service._passages(keys, {}, None, head, ValueError()) == {
        "first": service.Passage("document", "A"),
    }
    context.head = replace(head, source_epoch=5)
    catalog.source_authority_epoch = 5
    with pytest.raises(ValueError):
        service._passages(keys, {}, None, head, ValueError())
    proof.assert_called_once_with(context.database, space_id="world", acquired_epoch=4)
    proof.return_value = True
    assert service._passages(keys, {}, None, head, ValueError()) == {
        "first": service.Passage("document", "A"),
    }

    catalog.source_authority_epoch = 4
    proof.reset_mock()
    with pytest.raises(ValueError):
        service._passages(keys, {}, None, head, ValueError())
    proof.assert_not_called()


def test_graph_paths_index_retains_only_the_matching_key(monkeypatch):
    from apps.live_control_server.services import native_graph_paths as service
    from unittest.mock import Mock
    now = [1]
    monkeypatch.setattr(service, "monotonic", lambda: now[0])
    cache = service._LastIndex()
    build = Mock(side_effect=lambda: object())
    first, ready_at = cache.read("owner", build)
    assert cache.read("owner", build) == (first, ready_at)
    now[0] += 91
    assert cache.read("owner", build) == (first, ready_at)
    build.assert_called_once()
    assert cache.reuse_ready("advanced", lambda old: old == "other") is None
    assert cache.reuse_ready("advanced", lambda old: old == "owner") == (first, ready_at)
    assert cache.reuse_ready("later", lambda old: old == "owner") == (first, ready_at)
    empty = cache.read("empty World", build, empty=True)
    assert cache.read("empty World", build, empty=True) == empty
    assert cache.reuse_ready("advanced empty", lambda old: old == "empty World", empty=True) == empty
    assert cache.reuse_ready("advanced empty", lambda old: old == "empty World") is None
    assert cache.read("owner", build) == (first, ready_at)
    assert cache.read("other", build)[0] is not cache.read("owner", build)[0]
    assert cache.read(None, build)[0] is not cache.read(None, build)[0]
    with pytest.raises(ValueError):
        cache.read("failed", Mock(side_effect=ValueError))
    assert cache.read("failed", build)[0] is not first


def test_graph_paths_overlapping_owner_reads_share_work():
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    from apps.live_control_server.services.native_graph_paths import _LastIndex

    cache = _LastIndex()
    started, finish = Event(), Event()
    def build():
        started.set()
        assert finish.wait(5)
        return object()
    with ThreadPoolExecutor(max_workers=2) as workers:
        first = workers.submit(cache.read, "scope", build)
        assert started.wait(5)
        assert cache.reuse_ready("later", lambda _: pytest.fail("catalogue is unfinished")) is None
        empty = cache.read("empty", object, empty=True)
        assert cache.read("empty", object, empty=True) == empty
        second = workers.submit(cache.read, "scope", build)
        finish.set()
        assert first.result() == second.result()


def test_graph_paths_expired_unfinished_build_can_be_replaced(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    from apps.live_control_server.services import native_graph_paths as service

    now = [1]
    monkeypatch.setattr(service, "monotonic", lambda: now[0])
    cache = service._LastIndex()
    started, finish = Event(), Event()

    def stalled_build():
        started.set()
        assert finish.wait(5)
        return "old"

    with ThreadPoolExecutor(max_workers=1) as workers:
        old = workers.submit(cache.read, "scope", stalled_build)
        try:
            assert started.wait(5)
            now[0] += 91
            replacement = cache.read("scope", lambda: "new")
        finally:
            finish.set()
        assert old.result(timeout=5)[0] == "old"
    assert replacement[0] == "new"
    assert cache.read("scope", lambda: pytest.fail("replacement must remain cached")) == replacement


@pytest.mark.parametrize("first", ["paths", "sessions"])
def test_graph_sessions_and_paths_share_current_owner_projection(hosted, monkeypatch, first):
    from apps.live_control_server.services import native_graph_paths as service
    from unittest.mock import Mock

    body = {"managed_world_id": "managed"}
    path_body = {**body, "native_world_id": hosted.lane.bound["native_world_id"],
                 "binding_version": 3, "revision_id": "revision"}
    context = SimpleNamespace(head=SimpleNamespace(revision_id="revision", source_epoch=1),
                              database=None, projection="owner", domain=None, profile=None)
    monkeypatch.setattr(service, "_retained", service._LastIndex())
    monkeypatch.setattr(service.admission, "record_name_scope", lambda *_: context)
    participant = ["selected-role"]
    review_state = ["before facts"]
    growth = []
    observed_reviews = []
    project = service.indexed_paths

    def inspect_reviews(*args, relations, **kwargs):
        observed_reviews.append(relations.state)
        return project(*args, relations=relations, **kwargs)

    monkeypatch.setattr(service, "indexed_paths", inspect_reviews)

    def load_roles(_):
        graph = SimpleNamespace(claims={"selected-claim": ()}, roles={participant[0]: None})
        return graph, SimpleNamespace(by_claim={}, state=review_state[0]), {}

    roles = Mock(side_effect=load_roles)
    monkeypatch.setattr(service, "_roles", roles)
    support = ["start"]
    monkeypatch.setattr(service, "_support", lambda _: support[0])
    unlisted = SimpleNamespace(
        subject_entity_id="unlisted", predicate="dnd5e:summary",
        value=SimpleNamespace(kind="literal", value="Admitted summary outside reviewed claims"),
        metadata=SimpleNamespace(
            scope=(), evidence_ref_ids=("proof",), claim_mode="asserted", epistemic_basis="observed",
            domain_metadata=(SimpleNamespace(
                schema_term=service.CORPUS_CONTEXT_SCHEMA, payload={"schema": "dmb_corpus_claim_v1"},
            ),),
        ),
    )

    def read(database, *, query, authorize, request, **kwargs):
        assert authorize(None, query, request)
        assert not authorize(None, query, "other")
        assert query.root_subjects == {"selected-claim", participant[0]}
        if support[0] is None:
            assert query.literal_text_predicates == {"dnd5e:name"}
            assert not authorize(None, service._SHARED_QUERY, request)
        else:
            assert query.literal_text_predicates == {"dnd5e:name", "dnd5e:summary"}
            assert not authorize(None, service._QUERY, request)
        review_state[0] = "after facts"
        if growth:
            participant[0] = growth.pop()
        return SimpleNamespace(head=context.head, assertions=(unlisted,))

    facts = Mock(side_effect=read)
    monkeypatch.setattr(service, "read_visible_record_facts", facts)
    post = hosted.client.post
    assert post("sessions", json=body, session="other-session").status_code == 403
    assert post("sessions", json=body, origin="https://foreign.example.test").status_code == 403
    assert post("sessions", json={**body, "revision_id":"old"}).status_code in (403, 422)
    facts.assert_not_called()
    payloads = {"paths": path_body, "sessions": body}
    for route in (first, "sessions" if first == "paths" else "paths"):
        reply = post(route, json=payloads[route])
        assert reply.status_code == 200, reply.text
        assert "no-store" in reply.headers["cache-control"]
        assert reply.json()["scope"]["revision_id"] == "revision"
        assert "Admitted summary outside reviewed claims" not in reply.text
        if route == "sessions":
            assert reply.json()["schema"] == "dmb_native_sessions_v1"
            assert reply.json()["labels"] == {}
        else:
            assert reply.json()["schema"] == "dmb_native_graph_paths_v1"
            assert "labels" not in reply.json()

    assert facts.call_count == 1 and roles.call_count == 3
    assert observed_reviews == ["after facts", "after facts"]
    assert post("sessions", json=body, session="other-session").status_code == 403
    assert facts.call_count == 1

    participant[0] = "replacement-role"
    assert post("sessions", json=body).status_code == 200
    assert facts.call_count == 2

    participant[0] = "role-before-catalogue"
    growth.append("role-added-during-catalogue")
    assert post("sessions", json=body).status_code == 200
    assert facts.call_count == 4

    def revoke(bound):
        support[0] = "changed"
        return load_roles(bound)

    roles.side_effect = revoke
    assert post("sessions", json=body).status_code == 409
    assert facts.call_count == 4
    support[0] = None
    assert post("sessions", json=body).status_code == 409
    assert facts.call_count == 4
    roles.side_effect = load_roles
    assert post("paths", json=path_body).status_code == 200
    assert facts.call_count == 5


def test_graph_sessions_labels_only_include_visible_unambiguous_occurrences():
    from apps.live_control_server.services.native_graph_paths import _visible_labels
    claims = [{"id":"claim", "roles":[("actor", "actor", 0)]}]
    labels = {"claim":{"reported"}, "actor":{"Scout"}, "excluded":{"unrelated"}}
    assert _visible_labels(claims, labels, ValueError()) == {"claim":"reported", "actor":"Scout"}
    for values in [set(), {" "}, {"Scout", "Someone"}]:
        with pytest.raises(ValueError):
            _visible_labels(claims, {**labels, "actor":values}, ValueError())


def test_graph_sessions_preview_is_exact_scoped_and_keeps_complete_cache(hosted, monkeypatch):
    from contextlib import nullcontext
    from unittest.mock import Mock

    from apps.live_control_server.services import native_graph_paths as service

    def endpoint(document, role):
        return SimpleNamespace(endpoint=SimpleNamespace(
            occurrence=SimpleNamespace(key=SimpleNamespace(document=document)), role_object=role,
        ))

    head = SimpleNamespace(revision_id="revision", source_epoch=1)
    context = SimpleNamespace(head=head, database=None, projection="owner", domain=None, profile=None)
    graph = SimpleNamespace(
        claims={"older": (endpoint("older-document", "older-role"),),
                "newer": (endpoint("newer-document", "newer-role"),)},
        roles={"older-role": None, "newer-role": None},
    )
    cards = {
        identifier: {"id": identifier, "kind": "event", "session": session,
                     "roles": [(identifier + "-role", "actor", 0)]}
        for identifier, session in (("older", 1), ("newer", 2))
    }
    support = ["current"]
    roles = Mock(return_value=(graph, None, {}))
    cursor = Mock()
    cursor.fetchall.return_value = [("newer-document", 2), ("older-document", 1)]
    db = Mock()
    db.execute.return_value = cursor
    monkeypatch.setattr(service, "unit_of_work", lambda: nullcontext(db))
    monkeypatch.setattr(service, "_RECENT_CLAIM_LIMIT", 1)
    monkeypatch.setattr(service, "_retained", service._LastIndex())
    monkeypatch.setattr(service.admission, "record_name_scope", lambda *_: context)
    monkeypatch.setattr(service, "_support", lambda _: support[0])
    monkeypatch.setattr(service, "_roles", roles)
    monkeypatch.setattr(service, "_related", lambda *_: ([], True))
    monkeypatch.setattr(service, "_facets", lambda *_: True)
    monkeypatch.setattr(service, "project_narrative", lambda *_: {"sessions": [], "unplaced": 2})
    monkeypatch.setattr(service, "indexed_paths", lambda _graph, selected, **_kwargs: {
        "claims": [cards[key].copy() for key in selected], "groups": [], "related": [],
    })

    def read(_database, *, query, request, authorize, **_kwargs):
        assert authorize(None, query, request)
        ids = sorted(query.root_subjects & cards.keys())
        return SimpleNamespace(head=head, assertions=ids)

    facts = Mock(side_effect=read)
    monkeypatch.setattr(service, "read_visible_record_facts", facts)

    def index(assertions, *, labels):
        for identifier in assertions:
            labels[identifier] = {identifier}
            labels[identifier + "-role"] = {identifier + " witness"}
        return assertions

    monkeypatch.setattr(service, "admitted_index", index)
    body = {"managed_world_id": "managed"}
    headers = {"X-Buddy-Connections-Preview": "1"}
    assert hosted.client.post("sessions", json=body, headers=headers, session="other-session").status_code == 403
    facts.assert_not_called()

    response = hosted.client.post("sessions", json=body, headers=headers)
    assert response.status_code == 200, response.text
    assert "x-buddy-connections-preview" in response.headers["vary"].lower()
    preview = response.json()
    assert preview["schema"] == "dmb_native_sessions_preview_v1"
    assert [card["id"] for card in preview["claims"]] == ["newer"]
    assert set(preview["labels"]) == {"newer", "newer-role"}
    assert facts.call_args.kwargs["query"].root_subjects == {"newer", "newer-role"}

    response = hosted.client.post("sessions", json=body)
    assert response.status_code == 200, response.text
    complete = response.json()
    assert complete["schema"] == "dmb_native_sessions_v1"
    assert [card["id"] for card in complete["claims"]] == ["newer", "older"]
    assert preview["scope"] == complete["scope"] and preview["claims"] == complete["claims"][:1]
    assert hosted.client.post("sessions", json=body, headers=headers).json() == complete
    assert facts.call_count == 2

    monkeypatch.setattr(service, "_retained", service._LastIndex())
    def change_during_preview(_bound):
        if roles.call_count == 2:
            support[0] = "withdrawn"
        return graph, None, {}

    roles.reset_mock(side_effect=True)
    roles.side_effect = change_during_preview
    rejected = hosted.client.post("sessions", json=body, headers=headers)
    assert rejected.status_code == 409 and "claims" not in rejected.json()


def test_graph_complete_view_reuse_checks_current_inputs_and_evidence(hosted, monkeypatch):
    from copy import deepcopy
    from dataclasses import replace
    from unittest.mock import Mock

    from dungeonmind.infrastructure.postgres.record_head import RecordHead
    from apps.live_control_server.services import native_graph_paths as service

    world = hosted.lane.bound["native_world_id"]
    initial = RecordHead(world, "revision", "schema", None, None, 1)
    context = SimpleNamespace(head=initial, database=None, projection="owner", domain=None, profile=None)
    graph = SimpleNamespace(claims={"claim": ()}, roles={"role": None})
    relations = SimpleNamespace(by_claim={})
    types = {}
    digest = Mock(return_value=b"first")
    reopen = Mock(return_value=([], True))
    facets = Mock(return_value=True)
    monkeypatch.setattr(service, "_retained", service._LastIndex())
    monkeypatch.setattr(service._retained_roles, "retained_digest", digest)
    monkeypatch.setattr(service.admission, "record_name_scope", lambda *_: context)
    monkeypatch.setattr(service, "_support", lambda _: "current")
    monkeypatch.setattr(service, "_roles", lambda _: (graph, relations, types))
    monkeypatch.setattr(service, "_related", reopen)
    monkeypatch.setattr(service, "_facets", facets)
    monkeypatch.setattr(service, "project_narrative", lambda *_: {"sessions": [], "unplaced": 1})
    monkeypatch.setattr(service, "read_visible_record_facts",
                        lambda *_, **_kwargs: SimpleNamespace(head=context.head, assertions=()))

    def index(_assertions, *, labels):
        labels.update({"claim": {"Arrival"}, "role": {"Scout"}})
        return ()

    monkeypatch.setattr(service, "admitted_index", index)
    monkeypatch.setattr(service, "indexed_paths", lambda *_, **_kwargs: {
        "claims": [{"id": "claim", "kind": "event", "session": 1, "roles": [("role", "actor", 0)]}],
        "groups": [], "related": [],
    })

    body = {"managed_world_id": "managed"}

    def current():
        reply = hosted.client.post("sessions", json=body)
        assert reply.status_code == 200, reply.text
        return reply.json()

    name = "X-Buddy-Sessions-View"
    initial_reply = hosted.client.post("sessions", json=body)
    first = initial_reply.json()
    validator = initial_reply.headers[name]
    headers = {name: validator}
    with monkeypatch.context() as patch:
        patch.setattr(service, "deepcopy", Mock(side_effect=AssertionError("revalidation copied the body")))
        confirmed = hosted.client.post("sessions", json=body, headers=headers)
    assert confirmed.status_code == 204 and confirmed.content == b""
    assert confirmed.headers[name] == validator
    assert "no-store" in confirmed.headers["cache-control"]
    assert name.lower() in confirmed.headers["vary"].lower()
    for offered in ({}, {name: "unknown"}, {name: validator, name.lower(): validator}):
        full = hosted.client.post("sessions", json=body, headers=offered)
        assert full.status_code == 200 and full.json() == first
        assert full.headers[name] == validator
    assert reopen.call_count == facets.call_count == 1
    stranger = hosted.client.post("sessions", json=body, session="other-session", headers=headers)
    assert stranger.status_code == 403 and name not in stranger.headers

    # Changes after catalogue selection must also fence a bodyless response.
    def lose_source(*args):
        context.head = replace(initial, source_epoch=2)
        return check_current(*args)

    check_current = service._assert_current_record_view
    with monkeypatch.context() as patch:
        patch.setattr(service, "_assert_current_record_view", lose_source)
        patch.setattr(service, "record_source_release_is_current", lambda *_, **_kwargs: False)
        denied = hosted.client.post("sessions", json=body, headers=headers)
        assert denied.status_code == 409 and name not in denied.headers
    context.head = initial

    def lose_owner(*args):
        check_current(*args)
        hosted.records["managed"] = original.model_copy(update={"owner_subject": OTHER_OWNER})

    original = hosted.records["managed"]
    try:
        with monkeypatch.context() as patch:
            patch.setattr(service, "_assert_current_record_view", lose_owner)
            denied = hosted.client.post("sessions", json=body, headers=headers)
            assert denied.status_code == 403 and name not in denied.headers
    finally:
        hosted.records["managed"] = original
    assert reopen.call_count == 1

    # An exact current type change may leave the Core and App support pins equal.
    types["role"] = "creature"
    changed = hosted.client.post("sessions", json=body, headers=headers)
    assert changed.status_code == 200 and changed.headers[name] != validator
    updated = changed.json()
    assert updated["claims"][0]["reviewed_facets"] == [["role", "creature"]]
    assert current() == updated
    assert reopen.call_count == 2
    relations.by_claim["claim"] = ("review-changed",)
    assert current() == updated
    assert reopen.call_count == 3

    # A transiently unavailable passage must be opened again on the next read.
    digest.return_value = b"later app snapshot"
    reopen.return_value = ([], False)
    assert current() == updated and current() == updated
    assert reopen.call_count == 5
    reopen.return_value = ([], True)
    assert current() == updated and current() == updated
    assert reopen.call_count == 6

    # Current source authority still fences delivery even after a hit.
    def withdraw_on_copy(value):
        context.head = replace(initial, source_epoch=2)
        return deepcopy(value)

    monkeypatch.setattr(service, "deepcopy", withdraw_on_copy)
    monkeypatch.setattr(service, "record_source_release_is_current", lambda *_, **_kwargs: False)
    denied = hosted.client.post("sessions", json=body)
    assert denied.status_code == 409 and "claims" not in denied.json()
    assert reopen.call_count == 6
    monkeypatch.setattr(service, "deepcopy", deepcopy)
    assert current() == updated
    assert reopen.call_count == 7

    digest.return_value = b"oversized view"
    monkeypatch.setattr(service, "_MAX_PRESENTATION_BYTES", 1)
    assert current() == updated and current() == updated
    assert reopen.call_count == 9
