"""Reserve one exact Build Worldbuilding request before model dispatch."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Callable
from uuid import UUID, uuid5

from application_state.ingest.document_work import requires_processing_intent
from apps.live_control_server.models.build_worldbuilding_launch import BuildWorldbuildingLaunchRequest
from apps.live_control_server.services.graph_run_registry import GraphRunRegistryError, create_extraction_run, get_extraction_run
from apps.live_control_server.services.source_artifact_registry import create_source_artifact_from_workspace_document
from apps.live_control_server.services.workspace_document_registry import get_workspace_document
from graph_memory.extraction.worldbuilding_profile_catalog import PUBLISHABLE_WORLDBUILDING_PROFILES
from graph_memory.extraction.worldbuilding_plumbing_profile import WORLDBUILDING_PLUMBING_PROFILE_ID, WORLDBUILDING_PLUMBING_PROFILE_VERSION

_NAMESPACE = UUID('d0813ec5-2f21-4c44-9e6c-0d0fb781f0ec')
_AUTOMATIC_NAMESPACE = UUID('653d2448-a8fa-4d66-8283-da3d1afee71d')
_SCHEMA = 'dmb_build_worldbuilding_launch_v1'


def _identity(request_id: UUID, *, automatic: bool = False) -> str:
    return str(uuid5(_AUTOMATIC_NAMESPACE if automatic else _NAMESPACE, str(request_id)))


def _request_digest(request: dict) -> str:
    encoded = json.dumps(request, sort_keys=True, separators=(',', ':'), ensure_ascii=False)
    return hashlib.sha256(encoded.encode()).hexdigest()


def build_review_authority(run) -> str:
    """Classify exact stored launches and their derived candidates."""
    seen = set()
    while run.run_id not in seen and len(seen) < 32:
        seen.add(run.run_id)
        launch = run.lineage.get("build_launch", {})
        if not isinstance(launch, dict):
            return "unavailable"
        if launch.get("automatic_recap") is True:
            return "automatic"
        if launch.get("schema") == _SCHEMA:
            try:
                request = launch["request"]
                request_id = UUID(request["request_id"])
                if launch["request_sha256"] == _request_digest(request):
                    if run.run_id == _identity(request_id, automatic=True):
                        return "automatic"
                    if run.run_id == _identity(request_id):
                        return "manual"
            except (KeyError, TypeError, ValueError, AttributeError):
                pass
            return "unavailable"
        parent_id = run.lineage.get("parent_run_id")
        if not parent_id:
            return "manual"
        try:
            parent = get_extraction_run(parent_id)
        except (GraphRunRegistryError, ValueError):
            return "unavailable"
        if (parent.run_id != parent_id or parent.source_artifact_id != run.source_artifact_id
                or parent.source_domain != run.source_domain):
            return "unavailable"
        run = parent
    return "unavailable"


def recover_build_worldbuilding_launch(
    *, request_id: UUID, document_id: UUID, managed_world_id: str, automatic: bool = False,
):
    run = get_extraction_run(_identity(request_id, automatic=automatic))
    launch = run.lineage.get('build_launch', {})
    request = launch.get('request', {})
    if (launch.get('schema') != _SCHEMA or request.get('request_id') != str(request_id)
        or request.get('document_id') != str(document_id) or request.get('managed_world_id') != managed_world_id
        or launch.get('request_sha256') != _request_digest(request)):
        raise GraphRunRegistryError('Build launch does not match this document and World', status_code=409)
    return run


def reserve_build_worldbuilding(root: Path, body: BuildWorldbuildingLaunchRequest, *,
                                authorize: Callable[[], None] | None = None, automatic: bool = False):
    """Return the exact retained run and whether this call allocated it."""
    request = body.model_dump(mode='json')
    fingerprint = _request_digest(request)
    allowed = {*(tuple(key.split('@')) for key in PUBLISHABLE_WORLDBUILDING_PROFILES),
               (WORLDBUILDING_PLUMBING_PROFILE_ID, WORLDBUILDING_PLUMBING_PROFILE_VERSION)}
    if (body.profile_id, body.profile_version) not in allowed:
        raise GraphRunRegistryError('Unsupported Worldbuilding profile', status_code=422)

    def existing():
        try:
            run = recover_build_worldbuilding_launch(request_id=body.request_id, document_id=body.document_id,
                                                     managed_world_id=body.managed_world_id, automatic=automatic)
        except GraphRunRegistryError as exc:
            if exc.status_code == 404:
                return None
            raise
        if run.lineage['build_launch'].get('request_sha256') != fingerprint:
            raise GraphRunRegistryError('Build launch request identity was reused with different configuration', status_code=409)
        return run

    prior = existing()
    if prior is not None:
        return prior, False
    record = get_workspace_document(root, str(body.document_id))
    if record.world_id != body.managed_world_id:
        raise GraphRunRegistryError('Build source belongs to another World', status_code=409)
    if record.revision != body.expected_revision:
        raise GraphRunRegistryError('Build document revision changed', status_code=409)
    if not automatic and requires_processing_intent(body.managed_world_id, body.document_id):
        raise GraphRunRegistryError("Process this page through its saved document", status_code=409)
    if record.recap_session is not None:
        raise GraphRunRegistryError('Saved recaps use the recap reader', status_code=409)
    if authorize is not None:
        authorize()
    def authorize_source(world: str | None) -> None:
        if world != body.managed_world_id:
            raise GraphRunRegistryError('Build source belongs to another World', status_code=409)
        if authorize is not None:
            authorize()
    artifact = create_source_artifact_from_workspace_document(root, document_id=str(body.document_id),
        expected_revision=body.expected_revision, expected_content_sha256=body.expected_content_sha256,
        authorize_world=authorize_source)
    if artifact.world_id != body.managed_world_id:
        raise GraphRunRegistryError('Build source belongs to another World', status_code=409)
    lineage = {'build_launch': {'schema': _SCHEMA, 'request': request, 'request_sha256': fingerprint}}
    if authorize is not None:
        authorize()
    try:
        reserved = create_extraction_run(root, run_id=_identity(body.request_id, automatic=automatic), source_artifact_id=artifact.source_artifact_id,
            source_domain='worldbuilding', campaign_id=artifact.campaign_id, session_id=artifact.session_id,
            profile_id=f'{body.profile_id}@{body.profile_version}', lineage=lineage)
    except GraphRunRegistryError as exc:
        if exc.status_code != 409:
            raise
        winner = existing()
        if winner is None:
            raise
        return winner, False
    return reserved, True


def execute_reserved_build_worldbuilding(root: Path, body: BuildWorldbuildingLaunchRequest, reserved):
    """Run the existing profile against an already bound, exact reservation."""
    if reserved.lineage.get('build_launch', {}).get('request') != body.model_dump(mode='json'):
        raise GraphRunRegistryError('Build execution does not match the reserved request', status_code=409)
    if body.profile_id == 'worldbuilding_gazetteer_v1' and body.profile_version in {'1.5', '1.6', '1.7', '1.8', '1.9', '1.10'}:
        from apps.live_control_server.services.worldbuilding_ge_execution import run_gazetteer_with_generation_engine
        result = run_gazetteer_with_generation_engine(repo_root=root, source_artifact_id=reserved.source_artifact_id,
            document_id=str(body.document_id), document_revision=body.expected_revision,
            expected_content_sha256=body.expected_content_sha256, profile_version=body.profile_version, reserved_run=reserved)
    else:
        from apps.live_control_server.services.graph_preview_runner import run_worldbuilding_production_extraction
        result = run_worldbuilding_production_extraction(repo_root=root, source_artifact_id=reserved.source_artifact_id,
            profile_id=body.profile_id, profile_version=body.profile_version, allow_llm=True, reserved_run=reserved)
    return result.run


def launch_build_worldbuilding(root: Path, body: BuildWorldbuildingLaunchRequest, *,
                               authorize: Callable[[], None] | None = None):
    reserved, created = reserve_build_worldbuilding(root, body, authorize=authorize)
    return execute_reserved_build_worldbuilding(root, body, reserved) if created else reserved
