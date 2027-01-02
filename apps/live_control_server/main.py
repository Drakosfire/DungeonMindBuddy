from __future__ import annotations

from contextlib import asynccontextmanager, nullcontext
from collections.abc import AsyncIterator
import asyncio
import json
import logging
import os
import re
import stat
from pathlib import Path
from time import monotonic
from urllib.parse import urlencode

import httpx
from anyio import CapacityLimiter, to_thread
from fastapi import FastAPI, HTTPException, Request
from starlette.datastructures import Headers
from starlette.types import ASGIApp, Message, Receive, Scope, Send
from fastapi.responses import (
    FileResponse,
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
    Response,
)
from apps.live_control_server.routes.conversation_library import router as conversation_library_router
from apps.live_control_server.routes.conversation_work_plans import router as conversation_work_plans_router
from apps.live_control_server.routes.loose_ends import (
    HISTORY_ADVANCE_PATH, HISTORY_CATALOG_PATH, HISTORY_LATEST_PATH, HISTORY_REVIEW_PATH,
    HISTORY_SCAN_PATH, HISTORY_SCANS_PATH, LOOSE_END_PATH, LOOSE_ENDS_PATH, OPPORTUNITIES_PATH,
    RECAP_DECISION_PATH, RECAP_RETRY_PATH, RECAP_REVIEWS_PATH, RECAP_SETTING_PATH,
    SCENE_IDEA_PATH, SCENE_IDEAS_PATH, SCENE_PINS_PATH,
    router as loose_ends_router,
)
from apps.live_control_server.routes.rules_lookup import router as rules_lookup_router
from apps.live_control_server.services.agent_turn_http_timing import (
    CONTEXT_TRACE_REQUEST_HEADER,
    HISTORY_REQUEST_HEADER,
    PLAN_REVISION_REQUEST_HEADER,
    AgentReadHttpTiming,
    AgentTurnHttpTiming,
)

from apps.live_control_server.services.memory_watch import observe_memory, request_memory_fields, watch_process_memory

from apps.live_control_server.routes.media_images import router as media_images_router

from apps.live_control_server.routes.graph_authoring import router as graph_authoring_router
from apps.live_control_server.routes.agent_graph_local_session import (
    router as agent_graph_local_session_router,
)
from apps.live_control_server.routes.players import router as players_router
from apps.live_control_server.routes.combat_encounters import router as combat_encounters_router
from apps.live_control_server.routes.combat_run_encounters import router as combat_run_encounters_router
from apps.live_control_server.routes.combat_scene_templates import router as combat_scene_templates_router
from apps.live_control_server.routes.world_mechanics_associations import router as world_mechanics_router
from apps.live_control_server.routes.live import router as live_router
from apps.live_control_server.routes.party_registry import router as party_registry_router
from apps.live_control_server.routes.play_runs import router as play_runs_router
from apps.live_control_server.routes.source_statements import router as source_statements_router
from apps.live_control_server.routes.native_profile_transition import router as native_profile_transition_router
from apps.live_control_server.routes.pdf_adventure_events import router as pdf_adventure_events_router
from apps.live_control_server.routes.native_graph_inspection import router as native_graph_inspection_router
from apps.live_control_server.routes.native_source_inspection import router as native_source_inspection_router
from apps.live_control_server.routes.play_prepared_tables import router as play_prepared_tables_router
from apps.live_control_server.routes.recap_ingest import (
    resolve_native_recap_hosted_world,
    router as recap_ingest_router,
)
from apps.live_control_server.routes.world_graph_bootstrap import (
    router as world_graph_bootstrap_router,
)
from apps.live_control_server.routes.extract_promote import (
    router as extract_promote_router,
)
from apps.live_control_server.routes.world_graph_projection import (
    router as world_graph_projection_router,
)
from apps.live_control_server.routes.world_graph_retrieval import (
    router as world_graph_retrieval_router,
)
from apps.live_control_server.routes.creative_direction import router as direction_router
from apps.live_control_server.routes.workspace_documents import (
    router as workspace_documents_router,
)
from apps.live_control_server.routes.workspace_lifecycle import (
    router as workspace_lifecycle_router,
)
from apps.live_control_server.routes.world_containers import (
    router as world_containers_router,
)
from apps.live_control_server.routes.guest_releases import (
    router as guest_releases_router,
    resolve_hosted_guest_release_world,
)
from apps.live_control_server.routes.guest_release_public import router as guest_release_public_router
from apps.live_control_server.routes.statblock_integration import (
    router as statblock_integration_router,
)
from apps.live_control_server.routes.threat_drafts import (
    router as threat_drafts_router,
)
from apps.live_control_server.routes.threat_publication import (
    router as threat_publication_router,
)
from apps.live_control_server.routes.threat_publication_identity import (
    router as threat_publication_identity_router,
)
from apps.live_control_server.routes.threat_publication_proposals import (
    router as threat_publication_proposals_router,
)
from apps.live_control_server.routes.threat_publication_commits import (
    router as threat_publication_commits_router,
)
from apps.live_control_server.routes.threat_query_hydration import (
    router as threat_query_hydration_router,
)
from apps.live_control_server.routes.statblock_candidates import (
    router as statblock_candidates_router,
)
from apps.live_control_server.routes.source_navigation import (
    router as source_navigation_router,
)
from apps.live_control_server.routes.index_graph import router as index_graph_router
from apps.live_control_server.routes.native_graph_explorer import (
    router as native_graph_explorer_router,
)
from apps.live_control_server.services.dms_principal import (
    DMS_SESSION_COOKIE_NAME,
    DmsPrincipalResolver,
    fixed_dms_api_origin,
)
from apps.live_control_server.services.hosted_auth import (
    PLAYERS_PATH,
    PLAYER_IMPORT_PATH,
    PLAYER_PREVIEW_PATH,
    AUTH_SESSION_PATH,
    CURRENT_USER_PATH,
    DMS_API_ORIGIN_ENV,
    HOSTED_MODE,
    LOGIN_PATH,
    LOGOUT_PATH,
    PRODUCTION_ENVIRONMENT,
    auth_mode,
    deployment_environment,
    install_hosted_request_boundary,
    safe_hosted_return_path,
    validate_hosted_auth_configuration,
)
from apps.live_control_server.services.trusted_cookie_origin import require_cookie_write_origin
from apps.live_control_server.services.hosted_native_graph_access import (
    BUILD_PDF_SOURCES_PATH,
    BUILD_PAGE_INVENTORY_PATH,
    EXPLORER_PREFIX,
    FIRST_WORLD_CONFIRM_PATH,
    FIRST_WORLD_PREPARE_PATH,
    COMPLETE_OBJECT_PATH,
    INSPECTION_READ_PATH,
    WORLD_COLLECTION_PATH,
    WORLD_LOOKUP_PATH,
    WORLD_INITIALIZE_GRAPH_PATH,
    hosted_owner_collection,
    hosted_owner_inventory,
    hosted_owner_deletion,
    hosted_owner_creation,
    resolve_hosted_build_pdf_world,
    resolve_hosted_saved_artwork,
    resolve_hosted_build_extraction,
    resolve_hosted_worldbuilding_write_plan,
    resolve_hosted_worldbuilding_review_context,
    resolve_hosted_recap_review_context,
    resolve_hosted_native_profile_transition,
    resolve_hosted_native_manual,
    resolve_hosted_worldbuilding_evidence_correction,
    resolve_hosted_exact_extraction_read,
    resolve_hosted_build_recap_recovery,
    resolve_hosted_document_findings,
    resolve_hosted_saved_recap,
    resolve_hosted_recap_correction,
    resolve_hosted_recap_selection,
    resolve_hosted_authored_page_save,
    resolve_hosted_plan_editor_save,
    resolve_hosted_build_page,
    resolve_hosted_build_native_source,
    resolve_hosted_statblock_inventory,
    resolve_hosted_workbench,
    resolve_hosted_saved_statblock,
    resolve_hosted_statblock_revision_save,
    resolve_hosted_combat_cast,
    resolve_hosted_combat_encounter,
    resolve_hosted_connected_page,
    resolve_hosted_conversation_world,
    resolve_hosted_context_trace_world,
    resolve_hosted_source_evidence_extension,
    resolve_hosted_native_publication,
    resolve_hosted_source_statement_publication,
    resolve_hosted_native_creature,
    resolve_hosted_mechanics_association,
    resolve_hosted_build_insertion_ack,
    resolve_hosted_managed_projection,
    resolve_hosted_source_statement_proposal,
    resolve_hosted_source_statement_review,
    resolve_hosted_source_statement_subject,
    resolve_hosted_image_history,
    resolve_hosted_image_world,
    resolve_hosted_image_preparation,
    resolve_hosted_rules_lookup,
    resolve_hosted_agent_readiness,
    resolve_hosted_image_catalog,
    resolve_hosted_media_library,
    resolve_hosted_chat_turn,
    resolve_hosted_build_page_create,
    resolve_hosted_build_page_metadata,
    resolve_hosted_build_page_inventory,
    resolve_hosted_explorer_world,
    resolve_hosted_threat_hydration,
    resolve_hosted_first_world,
    resolve_hosted_manual_knowledge,
    resolve_hosted_native_relationship,
    resolve_hosted_loose_ends_world,
    resolve_hosted_plan_world_context,
    resolve_hosted_plan_inventory_page,
    resolve_hosted_committed_plan,
    resolve_hosted_plan_create,
    resolve_hosted_runbook_create,
    resolve_hosted_runbook_write,
    resolve_hosted_play_preparation,
    resolve_hosted_play_creation,
    resolve_hosted_play_read,
    resolve_hosted_runbook_read,
    resolve_hosted_recap_name_review,
    resolve_hosted_play_scene_proposal,
    resolve_hosted_play_table_roll,
    resolve_hosted_play_command,
    resolve_hosted_workspace_lifecycle,
    resolve_hosted_play_table_receipts,
    resolve_hosted_world_lookup,
    resolve_hosted_graph_initialization,
)
from apps.live_control_server.routes.build_extraction import router as build_extraction_router
from apps.live_control_server.routes.document_receipts import router as document_receipts_router
from bootstrap_env import load_dungeonmindbuddy_dotenv

load_dungeonmindbuddy_dotenv()


def _load_graph_preview_router():
    """Keep fixture-backed gold review out of the hosted production package.

    This developer surface imports evaluation fixtures containing campaign
    material. Production images exclude evals; local source checkouts retain
    the route when those tracked sources are present.
    """
    if deployment_environment() == PRODUCTION_ENVIRONMENT:
        return None
    try:
        from apps.live_control_server.routes.graph_preview import router
    except ModuleNotFoundError as exc:
        if exc.name == "evals" or (exc.name and exc.name.startswith("evals.")):
            return None
        raise
    return router


HOSTED_WORLD_COLLECTION_AUTHORIZERS = {
    ("GET", WORLD_COLLECTION_PATH): hosted_owner_collection,
    ("POST", f"{WORLD_COLLECTION_PATH}/inventory"): hosted_owner_inventory,
    ("POST", f"{WORLD_COLLECTION_PATH}/deletion"): hosted_owner_deletion,
    ("POST", WORLD_COLLECTION_PATH): hosted_owner_creation,
}

PDF_STATBLOCK_REVIEWS_PATH = f"{BUILD_PDF_SOURCES_PATH}/statblock-reviews"
PDF_STATBLOCK_REVIEW_PATH = f"{PDF_STATBLOCK_REVIEWS_PATH}/{{review_id}}"

_PLAN_INVENTORY_PATH = "/api/live/workspace-documents/world-plans/page"
_GRAPH_SAVE_TIMING_PATHS = (f"{EXPLORER_PREFIX}/prepare", f"{EXPLORER_PREFIX}/confirm")
_GRAPH_VIEW_PATHS = (f"{EXPLORER_PREFIX}/paths", f"{EXPLORER_PREFIX}/sessions")
HOSTED_WORLD_SCOPE_RESOLVERS = {
    ("GET", "/api/live/worlds/{world_id}/creative-direction"): resolve_hosted_conversation_world,
    ("GET", "/api/live/worlds/{world_id}/creative-direction/history"): resolve_hosted_conversation_world,
    ("POST", "/api/live/worlds/{world_id}/creative-direction"): resolve_hosted_conversation_world,
    ("POST", "/api/live/worlds/{world_id}/creative-direction/draft"): resolve_hosted_conversation_world,
    ("POST", "/api/live/worlds/{world_id}/guest-releases"): resolve_hosted_guest_release_world,
    ("GET", "/api/live/worlds/{world_id}/guest-releases/status"): resolve_hosted_guest_release_world,
    ("GET", "/api/live/worlds/{world_id}/guest-releases/selection-options"): resolve_hosted_guest_release_world,
    ("POST", "/api/live/worlds/{world_id}/guest-releases/selection-context"): resolve_hosted_guest_release_world,
    ("POST", "/api/live/worlds/{world_id}/guest-releases/selection-media/list"): resolve_hosted_guest_release_world,
    ("GET", "/api/live/worlds/{world_id}/guest-releases/selection-media/{asset_id}"): resolve_hosted_guest_release_world,
    ("GET", "/api/live/worlds/{world_id}/guest-releases/candidates"): resolve_hosted_guest_release_world,
    ("GET", "/api/live/worlds/{world_id}/guest-releases/published"): resolve_hosted_guest_release_world,
    ("GET", "/api/live/worlds/{world_id}/guest-releases/candidates/{release_id}"): resolve_hosted_guest_release_world,
    ("GET", "/api/live/worlds/{world_id}/guest-releases/candidates/{release_id}/assets/{asset_id}"): resolve_hosted_guest_release_world,
    ("POST", "/api/live/worlds/{world_id}/guest-releases/candidates/{release_id}/publish"): resolve_hosted_guest_release_world,
    ("POST", "/api/live/worlds/{world_id}/guest-releases/candidates/{release_id}/revoke"): resolve_hosted_guest_release_world,
    ("POST", "/api/live/worlds/{world_id}/guest-releases/candidates/{release_id}/restore"): resolve_hosted_guest_release_world,
    ("POST", "/api/live/graph-authoring/worlds/{world_id}/graph-depictions"): resolve_hosted_conversation_world,
    ("POST", "/api/live/graph-authoring/native-manual/context"): resolve_hosted_native_manual,
    ("POST", "/api/live/graph-authoring/native-manual/prepare"): resolve_hosted_native_manual,
    ("POST", "/api/live/graph-authoring/native-manual/confirm"): resolve_hosted_native_manual,
    ("POST", "/api/live/graph-authoring/native-profile-transition/prepare"): resolve_hosted_native_profile_transition,
    ("POST", "/api/live/graph-authoring/native-profile-transition/confirm"): resolve_hosted_native_profile_transition,
    ("POST", "/api/live/extract-promote/runs/{run_id}/selection-context"): resolve_hosted_recap_selection,
    ("POST", "/api/live/extract-promote/runs/{run_id}/recap-evidence-corrections"): resolve_hosted_recap_correction,
    ("POST", "/api/live/source-statements/prepare"): resolve_hosted_source_statement_publication,
    ("POST", "/api/live/source-statements/confirm"): resolve_hosted_source_statement_publication,
    ("POST", "/api/live/source-statements/extend-evidence"): resolve_hosted_source_evidence_extension,
    ("POST", "/api/live/extract-promote/runs/{run_id}/recap-candidate-corrections"): resolve_hosted_recap_correction,
    ("POST", "/api/live/extract-promote/runs/{run_id}/semantic-disposition"): resolve_hosted_recap_correction,
    ("POST", "/api/live/extract-promote/native-prepare"): resolve_hosted_native_publication,
    ("POST", "/api/live/extract-promote/native-confirm"): resolve_hosted_native_publication,
    ("POST", "/api/live/extract-promote/worldbuilding/prepare"): resolve_hosted_worldbuilding_write_plan,
    ("POST", "/api/live/extract-promote/worldbuilding/confirm"): resolve_hosted_worldbuilding_write_plan,
    ("POST", "/api/live/extract-promote/native-worldbuilding-context"): resolve_hosted_worldbuilding_review_context,
    ("POST", "/api/live/extract-promote/native-recap-context"): resolve_hosted_recap_review_context,
    ("POST", "/api/live/threats/query-hydration"): resolve_hosted_threat_hydration,
    ("POST", "/api/live/recap-ingest"): resolve_native_recap_hosted_world,
    ("POST", "/api/live/recap-name-review"): resolve_hosted_recap_name_review,
    ("GET", "/api/live/agent/worlds/{world_id}/build-proposals/{action_id}/suggestion"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/build-proposals/{action_id}/review"): resolve_hosted_conversation_world,
    ("POST", "/api/live/agent/worlds/{world_id}/build-proposals/{action_id}/review"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/build-image-moves/{action_id}/review"): resolve_hosted_conversation_world,
    ("POST", "/api/live/agent/worlds/{world_id}/build-image-moves/{action_id}/review"): resolve_hosted_conversation_world,
    ("POST", "/api/live/agent/worlds/{world_id}/build-generated-images/{turn_id}/validate-application"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/plan-proposals/{action_id}/suggestion"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/plan-proposals/{action_id}/review"): resolve_hosted_conversation_world,
    ("POST", "/api/live/agent/worlds/{world_id}/plan-proposals/{action_id}/review"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/work-plans/{source_turn_id}"): resolve_hosted_conversation_world,
    ("PUT", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/work-plans/{source_turn_id}"): resolve_hosted_conversation_world,
    ("POST", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/work-plans/{source_turn_id}/continue"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/plan-proposals/{action_id}/graph-evidence"): resolve_hosted_conversation_world,
    ("GET", "/api/live/world-plan-edit/actions/{action_id}/terminal-diagnostic"): resolve_hosted_plan_world_context,
    ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/graph-evidence"): resolve_hosted_conversation_world,
    ("GET", "/api/live/connected-pages/{operation_id}"): resolve_hosted_connected_page,
    ("POST", "/api/live/connected-pages/prepare"): resolve_hosted_connected_page,
    ("POST", "/api/live/connected-pages/confirm"): resolve_hosted_connected_page,
    ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/context-trace/{trace_id}/export"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/context-trace/{trace_id}/prompt/{provider_attempt_id}"): resolve_hosted_conversation_world,
    ("POST", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/context-trace/prompts"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/name"): resolve_hosted_conversation_world,
    ("PUT", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/name"): resolve_hosted_conversation_world,
    ("POST", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/resume"): resolve_hosted_conversation_world,
    ("POST", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/archive"): resolve_hosted_conversation_world,
    ("POST", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/trash"): resolve_hosted_conversation_world,
    ("POST", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/restore"): resolve_hosted_conversation_world,
    ("POST", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/delete"): resolve_hosted_conversation_world,
    ("GET", "/api/live/media/images/capabilities"): resolve_hosted_image_world,
    ("POST", "/api/live/media/images/generate"): resolve_hosted_image_world,
    ("POST", "/api/live/media/images/preparations/{action_id}/asset"): resolve_hosted_image_world,
    ("POST", "/api/live/graph-authoring/prepare"): resolve_hosted_manual_knowledge,
    ("POST", "/api/live/graph-authoring/commit"): resolve_hosted_manual_knowledge,
    ("GET", "/api/live/graph-authoring/object-kinds"): resolve_hosted_plan_world_context,
    ("POST", "/api/live/graph-authoring/document-relationship/request"): resolve_hosted_native_relationship,
    ("POST", "/api/live/graph-authoring/document-relationship/native-prepare"): resolve_hosted_native_relationship,
    ("POST", "/api/live/graph-authoring/document-relationship/native-confirm"): resolve_hosted_native_relationship,
    ("GET", "/api/live/media/images/preparations/{action_id}"): resolve_hosted_image_preparation,
    ("GET", "/api/live/media/images/catalog"): resolve_hosted_image_catalog,
    ("POST", "/api/live/media/images/worlds/{world_id}/import"): resolve_hosted_conversation_world,
    ("POST", "/api/live/media/images/worlds/{world_id}/import-map"): resolve_hosted_conversation_world,
    ("GET", "/api/live/media/images/library"): resolve_hosted_media_library,
    ("GET", "/api/live/media/images/{asset_id}"): resolve_hosted_saved_artwork,
    ("POST", "/api/live/world-graph/managed-projection"): resolve_hosted_managed_projection,
    ("GET", "/api/live/source-statements/proposals/{operation_id}"): resolve_hosted_source_statement_proposal,
    ("POST", "/api/live/source-statements/proposals/{operation_id}/review"): resolve_hosted_source_statement_review,
    ("GET", "/api/live/source-statements/{world_id}/subjects/{entity_id}"): resolve_hosted_source_statement_subject,
    ("GET", "/api/live/graph-preview/document-processing/{request_id}"): resolve_hosted_build_recap_recovery,
    ("GET", "/api/live/graph-preview/document-processing"): resolve_hosted_build_recap_recovery,
    ("GET", "/api/live/graph-preview/document-receipts"): resolve_hosted_build_recap_recovery,
    ("GET", "/api/live/graph-preview/document-findings"): resolve_hosted_document_findings,
    ("GET", "/api/live/graph-preview/document-receipts/{reference}"): resolve_hosted_build_recap_recovery,
    ("GET", "/api/live/graph-preview/build-recap-launches/{request_id}"): resolve_hosted_build_recap_recovery,
    ("GET", "/api/live/graph-preview/build-worldbuilding-launches/{request_id}"): resolve_hosted_build_recap_recovery,
    ("GET", "/api/live/graph-preview/automatic-markdown-reader"): resolve_hosted_build_recap_recovery,
    ("GET", "/api/live/media/images/preparations/list"): resolve_hosted_image_history,
    ("GET", "/api/live/rules/catalog"): resolve_hosted_rules_lookup,
    ("GET", "/api/live/rules/books"): resolve_hosted_rules_lookup,
    ("POST", "/api/live/rules/worlds/{world_id}/ask"): resolve_hosted_conversation_world,
    ("GET", "/api/live/rules/query"): resolve_hosted_rules_lookup,
    ("GET", "/api/live/rules/passages/{citation_id}"): resolve_hosted_rules_lookup,

    ("GET", "/api/live/agent/readiness"): resolve_hosted_agent_readiness,
    ("POST", "/api/live/agent/turn"): resolve_hosted_chat_turn,
    ("POST", "/api/live/agent/worlds/{world_id}/conversation/draft-reply"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversation"): resolve_hosted_conversation_world,
    ("POST", "/api/live/agent/worlds/{world_id}/conversation/new"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversation/commands/{command_id}"): resolve_hosted_conversation_world,
    ("POST", "/api/live/agent/worlds/{world_id}/conversation/commands/{command_id}/resolve"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversation/commands/{command_id}/resolutions/{operation_id}"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/search-publication"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversations"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversations/turn-outcome"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversations/active/messages"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id:uuid}/messages"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/turns"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversations/creative-decisions"): resolve_hosted_conversation_world,
    ("POST", "/api/live/agent/worlds/{world_id}/conversations/creative-decisions/{adoption_id}"): resolve_hosted_conversation_world,
    ("POST", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/turns/{turn_id}/undo"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/turns/{turn_id}/retry-attempts"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/retry-context"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/turns/{turn_id}/variant-approval"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/turns/{turn_id}/discussion-retry-input"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/drafts/{turn_id}"): resolve_hosted_conversation_world,
    ("PUT", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/drafts/{turn_id}"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/drafts/{turn_id}/variant-reviews/{review_id}"): resolve_hosted_conversation_world,
    ("PUT", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/drafts/{turn_id}/variant-reviews/{review_id}"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/drafts/{turn_id}/variant-reviews/{review_id}/saved"): resolve_hosted_conversation_world,
    ("POST", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/drafts/{turn_id}/variant-reviews/{review_id}/saved/portrait"): resolve_hosted_conversation_world,
    ("POST", "/api/live/agent/worlds/{world_id}/conversations/{conversation_id}/drafts/{turn_id}/variant-reviews/{review_id}/confirm"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/build-proposals"): resolve_hosted_conversation_world,
    ("POST", "/api/live/agent/worlds/{world_id}/build-proposals/{action_id}/inserted"): resolve_hosted_build_insertion_ack,
    ("GET", "/api/live/agent/worlds/{world_id}/build-proposals/{action_id}"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/build-proposals/{action_id}/prompt"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/native-source-sections/{citation_index}"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/session-records/{segment_index}/{read_id}"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/related-pages/{read_id}"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/saved-sections/{segment_index}/{section_event_id}"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/context-trace"): resolve_hosted_context_trace_world,
    ("POST", "/api/live/agent/worlds/{world_id}/conversation/lore-pages/review"): resolve_hosted_conversation_world,
    ("POST", "/api/live/agent/worlds/{world_id}/conversation/lore-pages/confirm"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/saved-passage"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/connected-page-origin"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/context-trace/{trace_id}/source-passages/{source_read_event_id}"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/rules-passages/{support_id}"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/context-trace/{trace_id}/identities"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/context-trace/{trace_id}/steps/{sequence}/assertion"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/context-trace/{trace_id}/native-steps/{sequence}/assertion"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/native-body-excerpts/{citation_index}"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/native-assertion-sources/{citation_index}"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/native-source-clauses/{citation_index}"): resolve_hosted_conversation_world,
    ("GET", "/api/live/agent/worlds/{world_id}/conversation/turns/{turn_id}/source-passages/{citation_index}"): resolve_hosted_conversation_world,
    ("GET", "/api/live/plan-view"): resolve_hosted_plan_world_context,
    ("GET", "/api/live/world-workspace/trash"): resolve_hosted_plan_world_context,
    ("POST", "/api/live/world-workspace/documents/{document_id}/trash"): resolve_hosted_workspace_lifecycle,
    ("POST", "/api/live/world-workspace/documents/{document_id}/restore"): resolve_hosted_workspace_lifecycle,
    ("POST", "/api/live/world-workspace/sessions/{run_id}/trash"): resolve_hosted_workspace_lifecycle,
    ("POST", "/api/live/world-workspace/sessions/{run_id}/restore"): resolve_hosted_workspace_lifecycle,
    ("GET", "/api/live/world-workspace/sessions/{run_id}/deletion"): resolve_hosted_play_read,
    ("GET", "/api/live/world-workspace/adventures/{document_id}/deletion"): resolve_hosted_play_read,
    ("GET", "/api/live/world-workspace/pages/{document_id}/deletion"): resolve_hosted_play_read,
    ("POST", "/api/live/world-workspace/sessions/{run_id}/delete"): resolve_hosted_workspace_lifecycle,
    ("POST", "/api/live/world-workspace/adventures/{document_id}/delete"): resolve_hosted_workspace_lifecycle,
    ("POST", "/api/live/world-workspace/pages/{document_id}/delete"): resolve_hosted_workspace_lifecycle,
    ("GET", "/api/live/workspace-documents/world-runbooks"): resolve_hosted_plan_world_context,
    ("GET", "/api/live/workspace-documents/world-runbooks/{document_id}"): resolve_hosted_runbook_read,
    ("GET", "/api/live/workspace-documents/world-runbooks/{document_id}/snapshot"): resolve_hosted_runbook_read,
    ("GET", "/api/live/workspace-documents/world-runbooks/{document_id}/committed-revision"): resolve_hosted_runbook_read,
    ("GET", "/api/live/workspace-documents/world-runbooks/{document_id}/committed-revision/{revision_n}"): resolve_hosted_runbook_read,
    ("GET", "/api/live/extract-promote/worldbuilding/capabilities"): resolve_hosted_plan_world_context,
    ("GET", "/api/live/workspace-documents/world-plans"): resolve_hosted_plan_world_context,
    ("GET", _PLAN_INVENTORY_PATH): resolve_hosted_plan_inventory_page,
    ("GET", "/api/live/workspace-documents/{document_id}/committed-revision"): resolve_hosted_committed_plan,
    ("GET", "/api/live/workspace-documents/{document_id}/committed-revision/{revision_n}"): resolve_hosted_committed_plan,
    ("POST", "/api/live/workspace-documents/world-plans"): resolve_hosted_plan_create,
    ("POST", "/api/live/workspace-documents/world-runbooks"): resolve_hosted_runbook_create,
    ("POST", "/api/live/workspace-documents/world-runbooks/{document_id}/tiptap/prepare"): resolve_hosted_runbook_write,
    ("POST", "/api/live/workspace-documents/world-runbooks/{document_id}/tiptap/commit"): resolve_hosted_runbook_write,
    ("POST", "/api/live/world-play-runs/v2/preparation"): resolve_hosted_play_preparation,
    ("PUT", "/api/live/world-play-runs/v2/{run_id}"): resolve_hosted_play_creation,
    ("PUT", "/api/live/world-play-runs/v2/{run_id}/rebase"): resolve_hosted_play_command,
    ("PUT", "/api/live/world-play-runs/v2/{run_id}/progress"): resolve_hosted_play_command,
    ("PUT", "/api/live/world-play-runs/v2/{run_id}/content/commands/{command_id}"): resolve_hosted_play_command,
    ("PUT", "/api/live/world-play-runs/v2/{run_id}/review/commands/{command_id}"): resolve_hosted_play_command,
    ("POST", "/api/live/combat/scene-templates"): resolve_hosted_play_command,
    ("POST", "/api/live/combat/scene-templates/cancel"): resolve_hosted_play_command,
    ("GET", "/api/live/combat/scene-templates/operations/{operation_id}"): resolve_hosted_play_read,
    ("GET", "/api/live/combat/scene-templates/{document_id}/scenes/{scene_id}"): resolve_hosted_play_read,
    ("GET", "/api/live/combat/scene-templates/{document_id}/scenes/{scene_id}/versions/{revision}"): resolve_hosted_play_read,
    ("GET", "/api/live/world-play-runs/v2"): resolve_hosted_play_read,
    ("GET", "/api/live/world-play-runs/v2/active"): resolve_hosted_play_read,
    ("PUT", "/api/live/world-play-runs/v2/active"): resolve_hosted_play_command,
    ("GET", "/api/live/world-play-runs/v2/{run_id}"): resolve_hosted_play_read,
    ("GET", "/api/live/world-play-runs/v2/{run_id}/opening"): resolve_hosted_play_read,
    ("GET", "/api/live/world-play-runs/v2/{run_id}/review"): resolve_hosted_play_read,
    ("GET", "/api/live/world-session-evidence"): resolve_hosted_plan_world_context,
    ("GET", "/api/live/world-session-evidence/{run_id}/revisions/{revision}"): resolve_hosted_play_read,
    ("GET", "/api/live/world-play-runs/v2/{run_id}/content/proposals"): resolve_hosted_play_read,
    ("GET", "/api/live/world-play-runs/v2/{run_id}/content/proposals/{proposal_id}"): resolve_hosted_play_read,
    ("POST", "/api/live/world-play-runs/v2/{run_id}/content/proposals/{proposal_id}"): resolve_hosted_play_scene_proposal,
    ("GET", "/api/live/world-play-runs/v2/{run_id}/content"): resolve_hosted_play_read,
    ("GET", "/api/live/world-play-runs/v2/{run_id}/prepared-tables"): resolve_hosted_play_read,
    ("GET", "/api/live/world-play-runs/v2/{run_id}/content/revisions/{revision_n}"): resolve_hosted_play_read,
    ("GET", "/api/live/world-play-runs/v2/{run_id}/content/commands/{command_id}"): resolve_hosted_play_read,
    ("GET", "/api/live/world-play-runs/v2/{run_id}/prepared-tables/receipts"): resolve_hosted_play_table_receipts,
    ("PUT", "/api/live/world-play-runs/v2/{run_id}/prepared-tables/commands/{command_id}"): resolve_hosted_play_table_roll,
    ("GET", "/api/live/world-play-runs/v2/{run_id}/creation"): resolve_hosted_play_creation,
    ("POST", "/api/live/world-play-runs/v2/{run_id}/creation:cancel"): resolve_hosted_play_creation,
    ("GET", "/api/live/media/images/{asset_id}/metadata"): resolve_hosted_saved_artwork,
    ("DELETE", "/api/live/media/images/{asset_id}"): resolve_hosted_saved_artwork,
    ("POST", "/api/live/media/images/{asset_id}/save"): resolve_hosted_saved_artwork,
    ("POST", "/api/live/media/images/{asset_id}/regenerate"): resolve_hosted_saved_artwork,
    ("GET", "/api/live/media/images/{asset_id}/original"): resolve_hosted_saved_artwork,
    ("POST", FIRST_WORLD_PREPARE_PATH): resolve_hosted_first_world,
    ("POST", FIRST_WORLD_CONFIRM_PATH): resolve_hosted_first_world,
    ("POST", "/api/live/worlds/{world_id}/pdf-adventure-events/prepare"): resolve_hosted_build_pdf_world,
    ("POST", "/api/live/worlds/{world_id}/pdf-adventure-events/confirm"): resolve_hosted_build_pdf_world,
    ("POST", "/api/live/agent/worlds/{world_id}/build-source-withdrawals"): resolve_hosted_conversation_world,
    ("GET", PLAYERS_PATH): resolve_hosted_build_pdf_world,
    ("GET", PLAYERS_PATH + "/source"): resolve_hosted_build_pdf_world,
    ("GET", PLAYERS_PATH + "/inventory"): resolve_hosted_build_pdf_world,
    ("GET", PLAYERS_PATH + "/inventory/references"): resolve_hosted_build_pdf_world,
    ("GET", PLAYERS_PATH + "/inventory/recipient"): resolve_hosted_build_pdf_world,
    ("POST", PLAYERS_PATH + "/inventory"): resolve_hosted_build_pdf_world,
    ("POST", PLAYERS_PATH + "/inventory/capacity"): resolve_hosted_build_pdf_world,
    ("POST", PLAYERS_PATH + "/inventory/attunement"): resolve_hosted_build_pdf_world,
    ("POST", PLAYERS_PATH + "/elective-choices"): resolve_hosted_build_pdf_world,
    ("POST", PLAYERS_PATH + "/starting-skills"): resolve_hosted_build_pdf_world,
    ("POST", PLAYERS_PATH + "/starting-scores"): resolve_hosted_build_pdf_world,
    ("POST", PLAYERS_PATH + "/class-options"): resolve_hosted_build_pdf_world,
    ("GET", PLAYERS_PATH + "/reading"): resolve_hosted_build_pdf_world,
    ("GET", PLAYERS_PATH + "/reading/inventory"): resolve_hosted_build_pdf_world,
    ("POST", PLAYER_PREVIEW_PATH): resolve_hosted_build_pdf_world,
    ("POST", PLAYERS_PATH + "/reading/preview"): resolve_hosted_build_pdf_world,
    ("POST", PLAYERS_PATH + "/reading/accept"): resolve_hosted_build_pdf_world,
    ("POST", PLAYERS_PATH): resolve_hosted_build_pdf_world,
    ("POST", PLAYER_IMPORT_PATH): resolve_hosted_build_pdf_world,
    ("GET", PDF_STATBLOCK_REVIEWS_PATH): resolve_hosted_build_pdf_world,
    ("GET", PDF_STATBLOCK_REVIEW_PATH): resolve_hosted_build_pdf_world,
    ("GET", f"{PDF_STATBLOCK_REVIEW_PATH}/publication"): resolve_hosted_build_pdf_world,
    ("GET", f"{PDF_STATBLOCK_REVIEW_PATH}/publication/statblock"): resolve_hosted_build_pdf_world,
    ("POST", f"{PDF_STATBLOCK_REVIEW_PATH}/publication"): resolve_hosted_build_pdf_world,
    ("PUT", PDF_STATBLOCK_REVIEW_PATH): resolve_hosted_build_pdf_world,
    ("POST", f"{PDF_STATBLOCK_REVIEW_PATH}/from-regions"): resolve_hosted_build_pdf_world,
    ("POST", f"{PDF_STATBLOCK_REVIEW_PATH}/validate"): resolve_hosted_build_pdf_world,
    ("POST", f"{PDF_STATBLOCK_REVIEW_PATH}/creature-draft"): resolve_hosted_build_pdf_world,
    ("POST", f"{PDF_STATBLOCK_REVIEW_PATH}/accept/{{draft_id}}"): resolve_hosted_build_pdf_world,
    ("POST", f"{PDF_STATBLOCK_REVIEW_PATH}/append/{{draft_id}}"): resolve_hosted_build_pdf_world,
    ("POST", f"{BUILD_PDF_SOURCES_PATH}/statblock:validate"): resolve_hosted_build_pdf_world,
    ("GET", BUILD_PDF_SOURCES_PATH): resolve_hosted_build_pdf_world,
    ("POST", BUILD_PDF_SOURCES_PATH): resolve_hosted_build_pdf_world,
    ("POST", f"{BUILD_PDF_SOURCES_PATH}/open"): resolve_hosted_build_pdf_world,
    ("POST", f"{BUILD_PDF_SOURCES_PATH}/region:validate"): resolve_hosted_build_pdf_world,
    ("GET", BUILD_PAGE_INVENTORY_PATH): resolve_hosted_build_page_inventory,
    ("GET", "/api/live/workspace-documents/pages/cited-recap"): resolve_hosted_build_page_inventory,
    ("POST", "/api/live/workspace-documents"): resolve_hosted_build_page_create,
    ("GET", "/api/live/workspace-documents/{document_id}"): resolve_hosted_build_page,
    ("PATCH", "/api/live/workspace-documents/{document_id}"): resolve_hosted_build_page_metadata,
    ("GET", "/api/live/workspace-documents/{document_id}/snapshot"): resolve_hosted_build_page,
    ("GET", "/api/live/workspace-documents/{document_id}/recap-campaigns"): resolve_hosted_build_page,
    ("GET", "/api/live/workspace-documents/{document_id}/native-world-source"): resolve_hosted_build_native_source,
    ("POST", "/api/live/workspace-documents/{document_id}/native-world-source"): resolve_hosted_build_native_source,
    ("POST", "/api/live/threat-drafts"): resolve_hosted_workbench,
    ("GET", "/api/live/threat-drafts/{draft_id}"): resolve_hosted_workbench,
    ("POST", "/api/live/threat-drafts/{draft_id}/candidates:generate"): resolve_hosted_workbench,
    ("POST", "/api/live/threat-drafts/{draft_id}/candidates:revise"): resolve_hosted_workbench,
    ("GET", "/api/live/statblock-candidates/{candidate_id}"): resolve_hosted_workbench,
    ("POST", "/api/live/statblock-definitions:validate"): resolve_hosted_workbench,
    ("POST", "/api/live/threat-drafts/{draft_id}/mechanics:accept"): resolve_hosted_workbench,
    ("GET", "/api/live/threat-drafts/{draft_id}/acceptance-operations/{operation_id}"): resolve_hosted_workbench,
    ("POST", "/api/live/threat-drafts/{draft_id}/acceptance-operations/{operation_id}:reconcile"): resolve_hosted_workbench,
    ("GET", "/api/live/threat-drafts"): resolve_hosted_statblock_inventory,
    ("GET", "/api/live/combat/run-encounters/{run_id}/scenes/{scene_id}"): resolve_hosted_combat_encounter,
    ("GET", "/api/live/combat/run-encounters/{run_id}/scenes/{scene_id}/preview"): resolve_hosted_combat_encounter,
    ("POST", "/api/live/combat/run-encounters/{run_id}/scenes/{scene_id}"): resolve_hosted_combat_cast,
    ("POST", "/api/live/combat/run-encounters/{run_id}/scenes/{scene_id}/cancel"): resolve_hosted_combat_encounter,
    ("POST", "/api/live/combat/run-encounters/{run_id}/scenes/{scene_id}/inspect"): resolve_hosted_combat_encounter,
    ("GET", "/api/live/combat/run-encounters/{run_id}/scenes/{scene_id}/encounters/{encounter_id}"): resolve_hosted_combat_encounter,
    ("GET", "/api/live/combat/run-encounters/{run_id}/scenes/{scene_id}/encounters/{encounter_id}/effect-history"): resolve_hosted_combat_encounter,
    ("PUT", "/api/live/combat/run-encounters/{run_id}/scenes/{scene_id}/encounters/{encounter_id}"): resolve_hosted_combat_encounter,
    ("POST", "/api/live/combat/run-encounters/{run_id}/scenes/{scene_id}/encounters/{encounter_id}/mechanics-adoptions"): resolve_hosted_combat_encounter,
    ("POST", "/api/live/combat/run-encounters/{run_id}/scenes/{scene_id}/encounters/{encounter_id}/mechanics-adoptions:cancel"): resolve_hosted_combat_encounter,
    ("GET", "/api/live/combat/run-encounters/{run_id}/scenes/{scene_id}/encounters/{encounter_id}/mechanics-adoptions/{operation_id}"): resolve_hosted_combat_encounter,
    ("GET", "/api/live/combat/run-encounters/{run_id}/scenes/{scene_id}/encounters/{encounter_id}/mechanics-adoptions"): resolve_hosted_combat_encounter,
    ("GET", "/api/live/saved-statblocks/lookup"): resolve_hosted_statblock_inventory,
    ("GET", "/api/live/combat/encounters/picker"): resolve_hosted_combat_encounter,
    ("GET", "/api/live/combat/encounters"): resolve_hosted_combat_encounter,
    ("POST", "/api/live/combat/encounters"): resolve_hosted_combat_cast,
    ("POST", "/api/live/combat/encounters/saved-mechanics/preview"): resolve_hosted_combat_encounter,
    ("POST", "/api/live/combat/encounters/accepted-mechanics/preview"): resolve_hosted_combat_encounter,
    ("POST", "/api/live/combat/encounters/conversation-variant/preview"): resolve_hosted_combat_encounter,
    ("POST", "/api/live/combat/encounters/world-mechanics/preview"): resolve_hosted_combat_encounter,
    ("GET", "/api/live/combat/encounters/{encounter_id}"): resolve_hosted_combat_encounter,
    ("GET", "/api/live/combat/encounters/placements"): resolve_hosted_combat_cast,
    ("POST", "/api/live/combat/encounters/{encounter_id}/placement"): resolve_hosted_combat_cast,
    ("POST", "/api/live/combat/encounters/{encounter_id}/inventory"): resolve_hosted_combat_cast,
    ("POST", "/api/live/combat/encounters/{encounter_id}/equipment"): resolve_hosted_combat_cast,
    ("POST", "/api/live/combat/encounters/{encounter_id}/cast"): resolve_hosted_combat_cast,
    ("GET", "/api/live/combat/encounters/{encounter_id}/effect-history"): resolve_hosted_combat_encounter,
    ("GET", "/api/live/combat/encounters/{encounter_id}/participants/{participant_id}/corpus-sheet"): resolve_hosted_combat_encounter,
    ("POST", "/api/live/combat/encounters/{encounter_id}/mechanics-adoptions"): resolve_hosted_combat_encounter,
    ("POST", "/api/live/combat/encounters/{encounter_id}/mechanics-adoptions:cancel"): resolve_hosted_combat_encounter,
    ("GET", "/api/live/combat/encounters/{encounter_id}/mechanics-adoptions/{operation_id}"): resolve_hosted_combat_encounter,
    ("GET", "/api/live/combat/encounters/{encounter_id}/mechanics-adoptions"): resolve_hosted_combat_encounter,
    ("PUT", "/api/live/combat/encounters/{encounter_id}"): resolve_hosted_combat_encounter,
    ("GET", "/api/live/threat-drafts/{draft_id}/mechanics-revisions/{revision_id}"): resolve_hosted_saved_statblock,
    ("GET", "/api/live/threat-drafts/{draft_id}/mechanics-revisions"): resolve_hosted_saved_statblock,
    ("GET", "/api/live/threat-drafts/{draft_id}/native-creature"): resolve_hosted_native_creature,
    ("POST", "/api/live/threat-drafts/{draft_id}/native-creature/prepare"): resolve_hosted_native_creature,
    ("POST", "/api/live/threat-drafts/{draft_id}/native-creature/confirm"): resolve_hosted_native_creature,
    ("DELETE", "/api/live/threat-drafts/{draft_id}/saved-statblock"): resolve_hosted_saved_statblock,
    ("POST", "/api/live/threat-drafts/{draft_id}/mechanics-revisions"): resolve_hosted_statblock_revision_save,
    ("GET", "/api/live/threat-drafts/{draft_id}/mechanics-revision-operations/{operation_id}"): resolve_hosted_saved_statblock,
    ("POST", "/api/live/threat-drafts/{draft_id}/mechanics-revision-operations/{operation_id}:recover"): resolve_hosted_saved_statblock,
    ("GET", LOOSE_ENDS_PATH): resolve_hosted_loose_ends_world,
    ("GET", LOOSE_END_PATH): resolve_hosted_loose_ends_world,
    ("POST", LOOSE_ENDS_PATH): resolve_hosted_loose_ends_world,
    ("GET", SCENE_PINS_PATH): resolve_hosted_loose_ends_world,
    ("POST", SCENE_PINS_PATH): resolve_hosted_loose_ends_world,
    ("GET", SCENE_IDEAS_PATH): resolve_hosted_loose_ends_world,
    ("POST", SCENE_IDEAS_PATH): resolve_hosted_loose_ends_world,
    ("DELETE", SCENE_IDEA_PATH): resolve_hosted_loose_ends_world,
    ("POST", OPPORTUNITIES_PATH): resolve_hosted_loose_ends_world,
    ("GET", RECAP_REVIEWS_PATH): resolve_hosted_loose_ends_world,
    ("POST", RECAP_SETTING_PATH): resolve_hosted_loose_ends_world,
    ("POST", RECAP_RETRY_PATH): resolve_hosted_loose_ends_world,
    ("POST", RECAP_DECISION_PATH): resolve_hosted_loose_ends_world,
    ("GET", HISTORY_CATALOG_PATH): resolve_hosted_loose_ends_world,
    ("POST", HISTORY_REVIEW_PATH): resolve_hosted_loose_ends_world,
    ("GET", HISTORY_LATEST_PATH): resolve_hosted_loose_ends_world,
    ("POST", HISTORY_SCANS_PATH): resolve_hosted_loose_ends_world,
    ("GET", HISTORY_SCAN_PATH): resolve_hosted_loose_ends_world,
    ("POST", HISTORY_ADVANCE_PATH): resolve_hosted_loose_ends_world,
    ("GET", "/api/live/world-mechanics/associations"): resolve_hosted_statblock_inventory,
    ("POST", "/api/live/world-mechanics/associations"): resolve_hosted_mechanics_association,
    ("GET", "/api/live/world-mechanics/associations/creatures"): resolve_hosted_plan_world_context,
    ("GET", "/api/live/world-mechanics/associations/requests/{request_id}"): resolve_hosted_plan_world_context,
    ("POST", "/api/live/tiptap/markdown-write/prepare"): resolve_hosted_build_page,
    ("POST", "/api/live/tiptap/markdown-write/commit"): resolve_hosted_build_page,
    ("POST", "/api/live/tiptap/markdown-write/page-save"): resolve_hosted_authored_page_save,
    ("POST", "/api/live/tiptap/markdown-write/plan-save"): resolve_hosted_plan_editor_save,
    ("POST", "/api/live/graph-preview/extraction-runs"): resolve_hosted_build_extraction,
    ("POST", "/api/live/graph-preview/document-processing"): resolve_hosted_build_extraction,
    ("POST", "/api/live/graph-preview/build-recap-launches"): resolve_hosted_build_extraction,
    ("POST", "/api/live/graph-preview/build-worldbuilding-launches"): resolve_hosted_build_extraction,
    ("GET", "/api/live/graph-preview/extraction-runs"): resolve_hosted_saved_recap,
    ("GET", "/api/live/graph-preview/extraction-runs/{run_id}/recap-inspection"): resolve_hosted_saved_recap,
    ("GET", "/api/live/graph-preview/extraction-runs/{run_id}/usage"): resolve_hosted_saved_recap,
    ("GET", "/api/live/graph-preview/extraction-runs/{run_id}/candidate-projection"): resolve_hosted_saved_recap,
    ("GET", "/api/live/graph-preview/extraction-runs/{run_id}/recap-projection"): resolve_hosted_saved_recap,
    ("GET", "/api/live/graph-preview/extraction-runs/{run_id}"): resolve_hosted_exact_extraction_read,
    ("GET", "/api/live/graph-preview/extraction-runs/{run_id}/build-context"): resolve_hosted_exact_extraction_read,
    ("GET", "/api/live/extract-promote/runs/{run_id}/review-package"): resolve_hosted_exact_extraction_read,
    ("GET", "/api/live/extract-promote/runs/{run_id}/worldbuilding-publication-coverage"): resolve_hosted_build_extraction,
    ("GET", "/api/live/extract-promote/runs/{run_id}/frozen-source-spans"): resolve_hosted_build_extraction,
    ("POST", "/api/live/extract-promote/runs/{run_id}/evidence-corrections"): resolve_hosted_worldbuilding_evidence_correction,
    ("GET", WORLD_LOOKUP_PATH): resolve_hosted_world_lookup,
    ("POST", WORLD_INITIALIZE_GRAPH_PATH): resolve_hosted_graph_initialization,
    ("POST", COMPLETE_OBJECT_PATH): resolve_hosted_explorer_world,
    ("POST", "/api/live/native-graph-inspection/authoring-identities"): resolve_hosted_explorer_world,
    ("POST", INSPECTION_READ_PATH): resolve_hosted_explorer_world,
    ("POST", "/api/live/native-graph-inspection/recap-page"): resolve_hosted_explorer_world,
    ("POST", "/api/live/native-graph-inspection/related-recaps"): resolve_hosted_explorer_world,
    ("POST", "/api/live/native-graph-inspection/catalog"): resolve_hosted_explorer_world,
    ("POST", "/api/live/native-source-inspection/coverage"): resolve_hosted_explorer_world,
    ("POST", "/api/live/native-source-inspection/catalog"): resolve_hosted_explorer_world,
    ("POST", "/api/live/native-source-inspection/read"): resolve_hosted_explorer_world,
    ("POST", "/api/live/native-source-inspection/document"): resolve_hosted_explorer_world,
    ("POST", "/api/live/native-source-inspection/published-recap"): resolve_hosted_explorer_world,
    ("POST", "/api/live/native-source-inspection/published-recap/objects"): resolve_hosted_explorer_world,
    ("POST", f"{EXPLORER_PREFIX}/graph"): resolve_hosted_explorer_world,
    ("POST", f"{EXPLORER_PREFIX}/find"): resolve_hosted_explorer_world,
    ("POST", f"{EXPLORER_PREFIX}/paths"): resolve_hosted_explorer_world,
    ("POST", f"{EXPLORER_PREFIX}/sessions"): resolve_hosted_explorer_world,
    ("POST", f"{EXPLORER_PREFIX}/recent-connections"): resolve_hosted_explorer_world,
    ("POST", f"{EXPLORER_PREFIX}/create-context"): resolve_hosted_explorer_world,
    ("POST", f"{EXPLORER_PREFIX}/mentions/search"): resolve_hosted_explorer_world,
    ("POST", f"{EXPLORER_PREFIX}/prepare"): resolve_hosted_explorer_world,
    ("POST", f"{EXPLORER_PREFIX}/confirm"): resolve_hosted_explorer_world,
    ("POST", f"{EXPLORER_PREFIX}/operations/read"): resolve_hosted_explorer_world,
}


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    hosted = deployment_environment() == PRODUCTION_ENVIRONMENT
    with watch_process_memory() if hosted else nullcontext():
        async with _application_lifespan(application):
            yield


@asynccontextmanager
async def _application_lifespan(_application: FastAPI) -> AsyncIterator[None]:
    """Prepare local Agent dependencies and own deterministic host shutdown."""
    dms_http_client: httpx.AsyncClient | None = None
    if deployment_environment() == PRODUCTION_ENVIRONMENT:
        config_errors = validate_hosted_auth_configuration(
            world_scope_resolvers=HOSTED_WORLD_SCOPE_RESOLVERS
        )
        if config_errors:
            raise RuntimeError(
                "hosted_auth_configuration_invalid:" + ",".join(config_errors)
            )
        from apps.live_control_server.services import conversation_warmup
        # Model rebuilding must finish before any worker task can parse a stream.
        await asyncio.to_thread(conversation_warmup.warm_writer_events)
        from apps.live_control_server.integrations.dungeonmind.world_deletion_provider import hosted_world_deletion
        _application.state.world_deletion_provider = await asyncio.to_thread(hosted_world_deletion)
        dms_http_client = httpx.AsyncClient(timeout=5.0, follow_redirects=False)
        _application.state.dms_principal_resolver = DmsPrincipalResolver(
            api_origin=os.environ[DMS_API_ORIGIN_ENV],
            http_client=dms_http_client,
        )
        _application.state.dms_http_client = dms_http_client
    from apps.live_control_server.services.agent_turn_trace import configure_turn_trace_logging
    configure_turn_trace_logging()
    from apps.live_control_server.services.build_jev_runtime import prepare_default_build_runtime
    _application.state.build_jev_runtime_factory = prepare_default_build_runtime()
    evidence_cleanup = None
    document_reconciliation = None
    support_reconciliation = None
    page_search = None
    markdown_reader = None
    recap_reader = None
    visual_reader = None
    stop_cleanup = asyncio.Event()
    if dms_http_client is not None:
        from apps.live_control_server.services.conversation_erasure import recover_conversation_erasures

        evidence_cleanup = asyncio.create_task(recover_conversation_erasures(stop_cleanup))
    from application_state.config import APPLICATION_STATE_DSN_ENV
    from apps.live_control_server.config import repo_root, world_graph_authority_database_url
    if os.environ.get(APPLICATION_STATE_DSN_ENV, "").strip():
        from application_state.ingest.document_work import reconcile_document_work_on_startup
        from apps.live_control_server.services.automatic_markdown_reader import ReaderWake, run_markdown_import_reader
        from apps.live_control_server.services.automatic_visual_reader import run_visual_reader
        from apps.live_control_server.services.loose_end_recap_reader import run_recap_review

        recap_reader = asyncio.create_task(run_recap_review(stop_cleanup))
        visual_reader = asyncio.create_task(run_visual_reader(stop_cleanup))
        document_reconciliation = asyncio.create_task(reconcile_document_work_on_startup(stop_cleanup))
        _application.state.reader_wake = ReaderWake()
        markdown_reader = asyncio.create_task(run_markdown_import_reader(
            repo_root(), stop_cleanup, wake=_application.state.reader_wake,
        ))
        if world_graph_authority_database_url():
            from apps.live_control_server.services.document_support_reconciliation import (
                reconcile_document_support_until_stopped,
            )

            from apps.live_control_server.services.page_search_backfill import reconcile_page_search_until_stopped

            page_search = asyncio.create_task(reconcile_page_search_until_stopped(repo_root(), stop_cleanup))
            support_reconciliation = asyncio.create_task(reconcile_document_support_until_stopped(stop_cleanup))
    worker_warmup = None
    if dms_http_client is not None:
        from application_state.agent_conversation.service import IdleTurnConnection
        from apps.live_control_server.services.idle_jev import IdleJev, WorldJevTransport
        world_jev = WorldJevTransport()
        _application.state.idle_jev = IdleJev(world_transport=world_jev)
        _application.state.idle_turn_connection = IdleTurnConnection(retain_catalog=True, retain_overlap=True)
        # An in-flight refresh must not replace the worker's warmed SQL session.
        _application.state.idle_history_connection = IdleTurnConnection()
        # Tabs can survive cutover without another authorized page read.
        worker_warmup = asyncio.create_task(
            conversation_warmup.warm_hosted_worker(_application.state.idle_turn_connection)
        )
    try:
        yield
    finally:
        if dms_http_client is not None:
            await asyncio.to_thread(_application.state.idle_jev.close)
            await world_jev.shutdown()
            _application.state.idle_jev = None
            _application.state.idle_turn_connection.close()
            _application.state.idle_turn_connection = None
            _application.state.idle_history_connection.close()
            _application.state.idle_history_connection = None
        stop_cleanup.set()
        if worker_warmup is not None:
            await worker_warmup
        if evidence_cleanup is not None:
            await evidence_cleanup
        if document_reconciliation is not None:
            await document_reconciliation
        if support_reconciliation is not None:
            await support_reconciliation
        if page_search is not None:
            await page_search
        if markdown_reader is not None:
            await markdown_reader
        if recap_reader is not None:
            await recap_reader
        if visual_reader is not None:
            await visual_reader
        _application.state.build_jev_runtime_factory = None
        if dms_http_client is not None:
            await dms_http_client.aclose()


_HISTORY_TIMING_PATH = re.compile(
    r"/api/live/agent/worlds/[^/]+/(?:conversation|conversations/(?:active/messages|[^/]+/retry-context))"
)
_PLAN_REVISION_TIMING_PATH = re.compile(r"/api/live/workspace-documents/[^/]+/committed-revision")
_CONTEXT_TRACE_TIMING_PATH = re.compile(r"/api/live/agent/worlds/[^/]+/conversation/turns/[^/]+/context-trace")


class HostedRequestTiming:
    """Log bounded timings for the hosted turn and its supporting reads."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self.logger = logging.getLogger("uvicorn.error")

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        started = monotonic()
        status = 500
        headers_at = None
        timing = None
        read = None
        graph_view_headers = None
        if scope["method"] == "POST" and scope["path"] == "/api/live/agent/turn":
            timing = AgentTurnHttpTiming(started)
            scope.setdefault("state", {})["agent_turn_http_timing"] = timing
        elif scope["method"] == "GET":
            if _HISTORY_TIMING_PATH.fullmatch(scope["path"]):
                read = AgentReadHttpTiming(started, receipt_header=HISTORY_REQUEST_HEADER, log_key="history_timing")
            elif _PLAN_REVISION_TIMING_PATH.fullmatch(scope["path"]):
                read = AgentReadHttpTiming(started, receipt_header=PLAN_REVISION_REQUEST_HEADER,
                                           log_key="plan_revision_timing")
            elif _CONTEXT_TRACE_TIMING_PATH.fullmatch(scope["path"]):
                read = AgentReadHttpTiming(started, receipt_header=CONTEXT_TRACE_REQUEST_HEADER,
                                           log_key="context_trace_timing")
            if read is not None:
                timing = read
                scope.setdefault("state", {})["agent_read_http_timing"] = read

        async def observe_receive() -> Message:
            message = await receive()
            if timing is not None and message["type"] == "http.disconnect":
                timing.mark("client_disconnect")
            return message

        async def observe(message: Message) -> None:
            nonlocal status, headers_at, graph_view_headers
            if message["type"] == "http.response.start":
                status = message["status"]
                headers_at = monotonic()
                if timing is not None:
                    timing.mark("response_start", at=headers_at)
                if status == 200:
                    method, path = scope["method"], scope["path"]
                    if method == "POST" and path in _GRAPH_VIEW_PATHS:
                        graph_view_headers = Headers(raw=message.get("headers", []))
                    inventory = method == "GET" and path in (BUILD_PAGE_INVENTORY_PATH, _PLAN_INVENTORY_PATH)
                    graph_save = (
                        method == "POST" and path in _GRAPH_SAVE_TIMING_PATHS
                        and Headers(scope=scope).get("x-buddy-graph-timing") == "1"
                    )
                    if inventory or graph_save:
                        duration = f"buddy;dur={(headers_at - started) * 1000:.1f}"
                        message["headers"] = [*message.get("headers", ()), (b"server-timing", duration.encode("ascii"))]
                if read is not None and status == 200:
                    message["headers"] = [*message.get("headers", ()),
                                          (read.receipt_header, read.trace_id.encode("ascii"))]
            is_body = message["type"] == "http.response.body"
            if read is not None and is_body:
                read.body_bytes += len(message.get("body", b""))
            final_body = timing is not None and is_body and not message.get("more_body", False)
            if final_body:
                timing.mark("response_body_send_start")
            await send(message)
            if final_body:
                timing.mark("response_body_sent")

        try:
            operation = (observe_memory("http", fields=lambda: request_memory_fields(scope, timing))
                         if scope["path"].startswith("/api/") else nullcontext())
            with operation:
                await self.app(scope, observe_receive if timing is not None else receive, observe)
        finally:
            ended = monotonic()
            route = getattr(scope.get("route"), "path", "<unmatched>")
            elapsed_ms = ((headers_at if headers_at is not None else ended) - started) * 1000
            details = ""
            if timing is not None and self.logger.isEnabledFor(logging.INFO):
                timing.mark("request_exit", at=ended)
                key = read.log_key if read is not None else "turn_timing"
                details = f" {key}=" + json.dumps(timing.log_record(), separators=(",", ":"))
            if graph_view_headers is not None:
                encoding = graph_view_headers.get("content-encoding", "identity")
                size = graph_view_headers.get("content-length", "unknown")
                details += f" response_encoding={encoding} response_bytes={size} request_ms={(ended - started) * 1000:.1f}"
            self.logger.info(
                "buddy_request method=%s route=%s status=%d response_start_ms=%.1f%s",
                scope["method"], route, status, elapsed_ms, details,
            )


def create_app(*, local_frontend: Path | None = None) -> FastAPI:
    graph_preview_router = _load_graph_preview_router()
    hosted = deployment_environment() == PRODUCTION_ENVIRONMENT
    application = FastAPI(
        title="DungeonMindBuddy Live Control",
        version="0.1.0",
        description="L3 live-play API over file-backed session state (query spine + surface/jobs).",
        lifespan=lifespan,
        openapi_url=None if hosted else "/openapi.json",
    )
    application.include_router(live_router)
    application.include_router(conversation_library_router)
    application.include_router(conversation_work_plans_router)
    application.include_router(loose_ends_router)
    application.include_router(players_router)
    application.include_router(combat_encounters_router)
    application.include_router(combat_scene_templates_router)
    application.include_router(combat_run_encounters_router)
    application.include_router(world_mechanics_router)
    application.include_router(media_images_router)
    application.include_router(agent_graph_local_session_router)
    if graph_preview_router is not None:
        application.include_router(graph_preview_router)
    else:
        application.include_router(build_extraction_router, prefix="/api/live/graph-preview")
    application.include_router(document_receipts_router, prefix="/api/live/graph-preview")
    application.include_router(graph_authoring_router)
    application.include_router(recap_ingest_router)
    application.include_router(party_registry_router)
    application.include_router(play_runs_router)
    application.include_router(play_prepared_tables_router)
    application.include_router(world_graph_bootstrap_router)
    application.include_router(extract_promote_router)
    application.include_router(source_statements_router)
    application.include_router(native_profile_transition_router)
    application.include_router(pdf_adventure_events_router)
    application.include_router(native_graph_inspection_router)
    application.include_router(native_source_inspection_router)
    application.include_router(world_graph_projection_router)
    application.include_router(world_graph_retrieval_router)
    application.include_router(rules_lookup_router)
    application.include_router(workspace_documents_router)
    application.include_router(direction_router)
    application.include_router(workspace_lifecycle_router)
    application.include_router(world_containers_router)
    application.include_router(guest_releases_router)
    application.include_router(guest_release_public_router)
    application.include_router(statblock_integration_router)
    application.include_router(threat_drafts_router)
    application.include_router(threat_publication_router)
    application.include_router(threat_publication_identity_router)
    application.include_router(threat_publication_proposals_router)
    application.include_router(threat_publication_commits_router)
    application.include_router(threat_query_hydration_router)
    application.include_router(statblock_candidates_router)
    application.include_router(source_navigation_router)
    application.include_router(index_graph_router)
    application.include_router(native_graph_explorer_router)

    install_hosted_request_boundary(
        application, world_scope_resolvers=HOSTED_WORLD_SCOPE_RESOLVERS,
        collection_authorizers=HOSTED_WORLD_COLLECTION_AUTHORIZERS,
    )
    if hosted:
        application.add_middleware(HostedRequestTiming)

    @application.get(CURRENT_USER_PATH, include_in_schema=False)
    async def current_user(request: Request) -> dict[str, str]:
        principal = getattr(request.state, "dms_principal", None)
        if principal is None:
            raise HTTPException(status_code=401, detail="Authentication required")
        return {"sub": principal.subject}

    @application.get(LOGIN_PATH, include_in_schema=False)
    async def hosted_login(request: Request) -> Response:
        environment = deployment_environment()
        mode = auth_mode()
        if environment in {"local", "development", "dev"} and mode == "local_operator":
            return JSONResponse(
                status_code=409,
                content={"detail": {"code": "hosted_login_not_required"}},
            )
        if environment != PRODUCTION_ENVIRONMENT or mode != HOSTED_MODE:
            return JSONResponse(
                status_code=503,
                content={"detail": {"code": "hosted_auth_unavailable"}},
            )
        api_origin = fixed_dms_api_origin(os.environ.get(DMS_API_ORIGIN_ENV, ""))
        if api_origin is None:
            return JSONResponse(
                status_code=503,
                content={"detail": {"code": "hosted_auth_unavailable"}},
            )
        return_values = request.query_params.getlist("return_to")
        return_to = safe_hosted_return_path(
            return_values[0] if len(return_values) == 1 else "/"
        )
        query = urlencode({"frontend": "buddy", "redirect": return_to})
        return RedirectResponse(
            url=f"{api_origin}/api/auth/login?{query}",
            status_code=302,
        )

    @application.get(AUTH_SESSION_PATH, include_in_schema=False)
    async def auth_session(request: Request) -> Response:
        environment = deployment_environment()
        mode = auth_mode()
        if environment in {"local", "development", "dev"} and mode == "local_operator":
            return JSONResponse(content={"status": "local_operator"})
        if environment != PRODUCTION_ENVIRONMENT or mode != HOSTED_MODE:
            return JSONResponse(
                status_code=503,
                content={"status": "unavailable"},
            )
        resolver = getattr(request.app.state, "dms_principal_resolver", None)
        if resolver is None or not hasattr(resolver, "resolve"):
            return JSONResponse(status_code=503, content={"status": "unavailable"})
        result = await resolver.resolve(request)
        if result.status == "authenticated" and result.principal is not None:
            return JSONResponse(
                content={
                    "status": "authenticated",
                    "subject": result.principal.subject,
                    "display_name": result.principal.display_name,
                },
                headers={"Cache-Control": "no-store"},
            )
        if result.status == "signed_out":
            return JSONResponse(status_code=401, content={"status": "signed_out"})
        return JSONResponse(status_code=503, content={"status": "unavailable"})

    @application.post(LOGOUT_PATH, status_code=204, include_in_schema=False)
    async def logout(request: Request) -> Response:
        if deployment_environment() != PRODUCTION_ENVIRONMENT or auth_mode() != HOSTED_MODE:
            raise HTTPException(status_code=503, detail="Hosted logout is unavailable")
        require_cookie_write_origin(
            request,
            trusted_origins=tuple(
                item.strip()
                for item in os.environ.get("AUTH_TRUSTED_FRONTEND_ORIGINS", "").split(",")
                if item.strip()
            ),
        )
        origins = request.headers.getlist("origin")
        cookie_value = request.cookies.get(DMS_SESSION_COOKIE_NAME)
        headers = {"Origin": origins[0]}
        if cookie_value:
            headers["Cookie"] = f"{DMS_SESSION_COOKIE_NAME}={cookie_value}"
        client: httpx.AsyncClient | None = getattr(request.app.state, "dms_http_client", None)
        if client is None:
            raise HTTPException(status_code=503, detail="Hosted logout is unavailable")
        dms_url = f"{os.environ[DMS_API_ORIGIN_ENV].rstrip('/')}/api/auth/logout"
        try:
            response = await client.post(dms_url, headers=headers, follow_redirects=False)
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=503, detail="Authentication service unavailable") from exc
        try:
            if response.status_code != 204:
                raise HTTPException(
                    status_code=response.status_code if response.status_code in {401, 403} else 503,
                    detail="Authentication service rejected logout",
                )
            outgoing = Response(status_code=204)
            for name, value in response.headers.multi_items():
                if name.lower() == "set-cookie":
                    outgoing.headers.append(name, value)
            return outgoing
        finally:
            await response.aclose()

    @application.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @application.get("/health/live")
    async def health_live() -> dict[str, str]:
        return {"status": "live"}

    def hosted_readiness() -> dict[str, str] | Response:
        config_errors = validate_hosted_auth_configuration(
            world_scope_resolvers=HOSTED_WORLD_SCOPE_RESOLVERS
        )
        if config_errors:
            return JSONResponse(
                status_code=503,
                content={"status": "not_ready", "code": "hosted_configuration_invalid"},
            )
        from apps.live_control_server.services.runtime_preflight import run_runtime_preflight
        from apps.live_control_server.config import repo_root

        report = run_runtime_preflight(
            repo_root=repo_root(), load_env=False, include_runbooks=False,
            include_operator_diagnostics=False,
        )
        if report.status != "READY":
            return JSONResponse(
                status_code=503,
                content={"status": "not_ready", "code": "runtime_preflight_failed"},
            )
        return {"status": "ready"}

    # Reserve a slot outside the ordinary sync request limiter so busy
    # handlers cannot starve the probe or run overlapping readiness checks.
    readiness_worker = CapacityLimiter(1)

    @application.get("/health/ready", response_model=None)
    async def health_ready() -> dict[str, str] | Response:
        if deployment_environment() != PRODUCTION_ENVIRONMENT:
            return {"status": "ready"}
        return await to_thread.run_sync(hosted_readiness, limiter=readiness_worker)

    hosted_frontend = Path(__file__).resolve().parents[1] / "live-control-ui" / "dist"
    static_root = (local_frontend if local_frontend is not None else hosted_frontend).resolve()
    index_path = static_root / "index.html"

    def regular_file(path: Path) -> os.stat_result | None:
        # FileResponse skips its own regular-file check when supplied a stat result.
        try:
            metadata = path.lstat()
        except OSError:
            return None
        return metadata if stat.S_ISREG(metadata.st_mode) else None

    async def serve_frontend(request: Request, spa_path: str = "") -> Response:
        environment = deployment_environment()
        if local_frontend is None:
            serve_assets = environment == PRODUCTION_ENVIRONMENT
        else:
            serve_assets = environment == "local" and auth_mode() == "local_operator"
        if not serve_assets:
            return PlainTextResponse("Not found", status_code=404)
        index_stat = regular_file(index_path)
        if index_stat is None:
            return PlainTextResponse("Frontend build is unavailable", status_code=503)
        requested = (static_root / spa_path).resolve() if spa_path else static_root
        if not requested.is_relative_to(static_root):
            return PlainTextResponse("Not found", status_code=404)
        metadata = None
        if spa_path:
            metadata = index_stat if requested == index_path else regular_file(requested)
        if metadata is not None:
            cache_control = "no-cache"
            if requested.parent == static_root / "assets" and re.fullmatch(
                r".+-[A-Za-z0-9_-]{8}\.[A-Za-z0-9]+", requested.name
            ):
                cache_control = "public, max-age=31536000, immutable"
            return FileResponse(requested, stat_result=metadata, headers={"Cache-Control": cache_control})
        if spa_path == "assets" or spa_path.startswith("assets/"):
            return PlainTextResponse("Not found", status_code=404)
        if request.headers.get("accept", "").lower().find("text/html") >= 0:
            return FileResponse(index_path, stat_result=index_stat, headers={"Cache-Control": "no-cache"})
        return PlainTextResponse("Not found", status_code=404)

    application.add_api_route(
        "/", serve_frontend, methods=["GET", "HEAD"], include_in_schema=False
    )
    application.add_api_route(
        "/{spa_path:path}", serve_frontend, methods=["GET", "HEAD"], include_in_schema=False
    )

    return application


app = create_app()
