"""Fail-closed request authentication for hosted Buddy.

Identity comes from DungeonMindServer. World selectors are never authorization
claims. The production app has no reviewed route-to-World bindings, so hosted
World operations remain denied until handlers register explicit verified
bindings.
"""

from __future__ import annotations

import json
import os
import ipaddress
import inspect
import re
from pathlib import Path
from collections.abc import Awaitable, Callable, Mapping
from contextlib import nullcontext
from typing import Any
from urllib.parse import unquote, urlsplit
from starlette.concurrency import run_in_threadpool

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from apps.live_control_server.services.trusted_cookie_origin import (
    require_cookie_write_origin,
)


WorldScopeResolver = Callable[[Request], str | None | Awaitable[str | None]]
WorldScopeResolvers = Mapping[tuple[str, str], WorldScopeResolver]
WorldCollectionAuthorizer = Callable[[Request], dict | Awaitable[dict]]
WorldCollectionAuthorizers = Mapping[tuple[str, str], WorldCollectionAuthorizer]


DEPLOYMENT_ENVIRONMENT_ENV = "DMB_DEPLOYMENT_ENVIRONMENT"
AUTH_MODE_ENV = "DMB_AUTH_MODE"
DMS_API_ORIGIN_ENV = "DUNGEONMIND_SERVER_API_ORIGIN"
HOSTED_WORLD_ACCESS_ENV = "DMB_HOSTED_WORLD_ACCESS_JSON"
TRUSTED_FRONTEND_ORIGINS_ENV = "AUTH_TRUSTED_FRONTEND_ORIGINS"
APPLICATION_STATE_DSN_ENV = "DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL"
WORLD_GRAPH_DSN_ENV = "DUNGEONMIND_WORLD_GRAPH_AUTHORITY_DATABASE_URL"
PERSISTENT_ROOT_ENVS = (
    "DMB_MANAGED_WORLD_DATA_ROOT",
    "DMB_ARTIFACT_DATA_ROOT",
    "DUNGEONMIND_LIVE_SESSION_DIR",
    "DUNGEONMIND_WORLD_GRAPH_ROOT",
)
HOSTED_MODE = "hosted_dms"
LOCAL_MODE = "local_operator"
LOCAL_ENVIRONMENTS = frozenset({"local", "development", "dev"})
PRODUCTION_ENVIRONMENT = "production"
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
CURRENT_USER_PATH = "/api/auth/current-user"
LOGOUT_PATH = "/api/auth/logout"
_WORLD_KEYS = frozenset({"world_id", "worldid", "managed_world_id", "managedworldid"})
_FORWARDED_HEADERS = (
    "forwarded",
    "x-forwarded-for",
    "x-forwarded-host",
    "x-forwarded-proto",
    "x-real-ip",
)
MAX_WORLD_SCOPE_BODY_BYTES = 1024 * 1024
HOSTED_WORLD_ROUTE_POLICY_ERROR = "hosted_world_route_policy_unverified"
LOGIN_PATH = "/api/auth/login"
AUTH_SESSION_PATH = "/api/auth/session"
_RETURN_PATH_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
_GUEST_UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
_GUEST_READ_PATH = re.compile(
    rf"/api/live/guest-releases/{_GUEST_UUID}(?:/releases/{_GUEST_UUID}/assets/{_GUEST_UUID})?"
)
_GUEST_GRAPH_PATH = re.compile(
    rf"/api/live/index-graph/(?:session|graph|world|prepare|confirm|reset|operations/{_GUEST_UUID}|nodes/[^/]{{1,256}}/sources)"
)


def deployment_environment(environ: Mapping[str, str] | None = None) -> str:
    source = os.environ if environ is None else environ
    return source.get(DEPLOYMENT_ENVIRONMENT_ENV, "local").strip().lower()


def auth_mode(environ: Mapping[str, str] | None = None) -> str:
    source = os.environ if environ is None else environ
    return source.get(AUTH_MODE_ENV, "").strip().lower()


def hosted_world_access(
    environ: Mapping[str, str] | None = None,
) -> dict[str, frozenset[str]]:
    source = os.environ if environ is None else environ
    raw = source.get(HOSTED_WORLD_ACCESS_ENV, "")
    if not raw.strip() or len(raw.encode("utf-8")) > 64 * 1024:
        return {}

    def strict_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate hosted access key")
            result[key] = value
        return result

    try:
        document = json.loads(raw, object_pairs_hook=strict_object)
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError):
        return {}
    if not isinstance(document, dict) or not document:
        return {}

    access: dict[str, frozenset[str]] = {}
    for world_id, subjects in document.items():
        if (
            not isinstance(world_id, str)
            or not world_id.strip()
            or any(ord(character) < 0x21 for character in world_id)
            or not isinstance(subjects, list)
            or not subjects
            or any(
                not isinstance(subject, str)
                or not subject.strip()
                or any(ord(character) < 0x21 for character in subject)
                for subject in subjects
            )
            or len(set(subjects)) != len(subjects)
        ):
            return {}
        access[world_id] = frozenset(subjects)
    return access


def trusted_frontend_origins(environ: Mapping[str, str] | None = None) -> tuple[str, ...]:
    source = os.environ if environ is None else environ
    raw = source.get(TRUSTED_FRONTEND_ORIGINS_ENV, "")
    values = tuple(item.strip() for item in raw.split(",") if item.strip())
    return values


def _unsafe_return_encoding(value: str, *, reject_separators: bool = True) -> bool:
    current = value
    for _ in range(8):
        decoded = unquote(current)
        if decoded == current:
            return False
        if len(_RETURN_PATH_CONTROL.findall(decoded)) > len(
            _RETURN_PATH_CONTROL.findall(current)
        ):
            return True
        if reject_separators and (
            decoded.count("/") > current.count("/")
            or decoded.count("\\") > current.count("\\")
        ):
            return True
        current = decoded
    return unquote(current) != current


def safe_hosted_return_path(value: object) -> str:
    """Accept only a bounded same-origin path for the hosted DMS login."""
    if (
        not isinstance(value, str)
        or len(value) > 4096
        or not value.startswith("/")
        or value.startswith("//")
        or "\\" in value
        or _RETURN_PATH_CONTROL.search(value)
    ):
        return "/"
    try:
        parsed = urlsplit(value)
    except ValueError:
        return "/"
    if (
        parsed.scheme
        or parsed.netloc
        or not parsed.path.startswith("/")
        or parsed.path.startswith("//")
        or _unsafe_return_encoding(parsed.path)
        or _unsafe_return_encoding(parsed.query, reject_separators=False)
        or _unsafe_return_encoding(parsed.fragment, reject_separators=False)
    ):
        return "/"
    return value


def _valid_world_scope_resolvers(resolvers: WorldScopeResolvers | None) -> bool:
    if not isinstance(resolvers, Mapping) or not resolvers:
        return False
    for key, resolver in resolvers.items():
        if (
            not isinstance(key, tuple)
            or len(key) != 2
            or not isinstance(key[0], str)
            or not key[0]
            or key[0] != key[0].upper()
            or not isinstance(key[1], str)
            or not key[1].startswith("/api/")
            or key[1] in {CURRENT_USER_PATH, LOGOUT_PATH}
            or not callable(resolver)
        ):
            return False
    return True


def validate_hosted_auth_configuration(
    environ: Mapping[str, str] | None = None,
    *,
    world_scope_resolvers: WorldScopeResolvers | None = None,
) -> tuple[str, ...]:
    """Return missing/invalid configuration fields without including values."""
    source = os.environ if environ is None else environ
    errors: list[str] = []
    if deployment_environment(source) != PRODUCTION_ENVIRONMENT:
        errors.append(DEPLOYMENT_ENVIRONMENT_ENV)
    if auth_mode(source) != HOSTED_MODE:
        errors.append(AUTH_MODE_ENV)
    origin = source.get(DMS_API_ORIGIN_ENV, "").strip()
    try:
        parsed_origin = urlsplit(origin)
        origin_valid = (
            parsed_origin.scheme.lower() == "https"
            and bool(parsed_origin.hostname)
            and parsed_origin.username is None
            and parsed_origin.password is None
            and parsed_origin.path in {"", "/"}
            and not parsed_origin.query
            and not parsed_origin.fragment
            and parsed_origin.port in {None, 443}
        )
    except ValueError:
        origin_valid = False
    if not origin_valid:
        errors.append(DMS_API_ORIGIN_ENV)
    if "https://buddy.dungeonmind.net" not in trusted_frontend_origins(source):
        errors.append(TRUSTED_FRONTEND_ORIGINS_ENV)
    if not hosted_world_access(source):
        errors.append(HOSTED_WORLD_ACCESS_ENV)
    if not _valid_world_scope_resolvers(world_scope_resolvers):
        errors.append(HOSTED_WORLD_ROUTE_POLICY_ERROR)

    database_coordinates: list[tuple[str, str, str]] = []
    database_owners: list[str] = []
    for name in (APPLICATION_STATE_DSN_ENV, WORLD_GRAPH_DSN_ENV):
        raw_dsn = source.get(name, "").strip()
        try:
            parsed_dsn = urlsplit(raw_dsn)
            database = unquote(parsed_dsn.path.lstrip("/")).split("/", 1)[0]
            if (
                parsed_dsn.scheme not in {"postgres", "postgresql"}
                or not parsed_dsn.hostname
                or not database
                or not parsed_dsn.username
            ):
                raise ValueError
            database_coordinates.append(
                (parsed_dsn.hostname.lower(), str(parsed_dsn.port or 5432), database)
            )
            database_owners.append(unquote(parsed_dsn.username).lower())
        except ValueError:
            errors.append(name)
    if len(database_coordinates) == 2 and database_coordinates[0] == database_coordinates[1]:
        errors.extend((APPLICATION_STATE_DSN_ENV, WORLD_GRAPH_DSN_ENV))
    if len(database_owners) == 2 and database_owners[0] == database_owners[1]:
        errors.extend((APPLICATION_STATE_DSN_ENV, WORLD_GRAPH_DSN_ENV))

    try:
        from apps.live_control_server.config import repo_root

        code_root = repo_root().resolve()
    except (OSError, RuntimeError):
        code_root = None
    for name in PERSISTENT_ROOT_ENVS:
        raw_path = source.get(name, "").strip()
        path = Path(raw_path)
        if not path.is_absolute() or not path.exists() or not path.is_dir():
            errors.append(name)
            continue
        try:
            resolved = path.resolve(strict=True)
            if code_root is not None and (resolved == code_root or resolved.is_relative_to(code_root)):
                errors.append(name)
        except (OSError, RuntimeError):
            errors.append(name)
    return tuple(errors)


def require_local_unproxied_loopback(request: Request) -> None:
    peer = request.client.host if request.client is not None else ""
    try:
        loopback = ipaddress.ip_address(peer).is_loopback
    except ValueError:
        loopback = False
    if not loopback or any(request.headers.getlist(name) for name in _FORWARDED_HEADERS):
        raise HTTPException(
            status_code=403,
            detail={"code": "hosted_auth_local_boundary"},
        )


def _invalid_world_request_body() -> HTTPException:
    return HTTPException(
        status_code=403,
        detail={"code": "hosted_world_context_required"},
    )


def _validated_world_selector(value: Any) -> str:
    if (
        not isinstance(value, str)
        or not value
        or value != value.strip()
        or any(ord(character) < 0x21 for character in value)
    ):
        raise _invalid_world_request_body()
    return value


def _collect_world_ids(value: Any) -> set[str]:
    found: set[str] = set()
    if isinstance(value, Mapping):
        for child_key, child_value in value.items():
            normalized = str(child_key).replace("-", "_").lower()
            compact = normalized.replace("_", "")
            if compact in {item.replace("_", "") for item in _WORLD_KEYS}:
                found.add(_validated_world_selector(child_value))
            found.update(_collect_world_ids(child_value))
    elif isinstance(value, list):
        for child in value:
            found.update(_collect_world_ids(child))
    return found


def _strict_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate request key")
        result[key] = value
    return result


async def _read_bounded_request_body(
    request: Request, *, max_bytes: int = MAX_WORLD_SCOPE_BODY_BYTES,
    report_size_limit: bool = False,
) -> bytes:
    def too_large():
        if report_size_limit:
            return HTTPException(413, "Upload exceeds the size limit.")
        return _invalid_world_request_body()

    content_lengths = request.headers.getlist("content-length")
    if len(content_lengths) > 1:
        raise _invalid_world_request_body()
    declared_length: int | None = None
    if content_lengths:
        raw_length = content_lengths[0].strip()
        if not raw_length.isascii() or not raw_length.isdecimal():
            raise _invalid_world_request_body()
        declared_length = int(raw_length)
        if declared_length > max_bytes:
            raise too_large()

    transfer_encodings = request.headers.getlist("transfer-encoding")
    if len(transfer_encodings) > 1 or (declared_length is not None and transfer_encodings):
        raise _invalid_world_request_body()
    if transfer_encodings and transfer_encodings[0].strip().lower() != "chunked":
        raise _invalid_world_request_body()

    body = bytearray()
    try:
        async for chunk in request.stream():
            if len(body) + len(chunk) > max_bytes:
                raise too_large()
            body.extend(chunk)
    except HTTPException:
        raise
    except Exception as exc:
        raise _invalid_world_request_body() from exc

    if declared_length is not None and declared_length != len(body):
        raise _invalid_world_request_body()
    result = bytes(body)
    # Keep the cached body available to the resolver and downstream route.
    setattr(request, "_body", result)
    return result


PLAYERS_PATH = "/api/live/worlds/{world_id}/players"
PLAYER_IMPORT_PATH = PLAYERS_PATH + "/extract"
PLAYER_PREVIEW_PATH = PLAYERS_PATH + "/reading/upload"
BUILD_PDF_SOURCES_PATH = "/api/live/agent/worlds/{world_id}/build-pdf-sources"
IMAGE_IMPORT_PATH = "/api/live/media/images/worlds/{world_id}/import"
MAP_IMPORT_PATH = "/api/live/media/images/worlds/{world_id}/import-map"


def _query_world_ids(request: Request) -> frozenset[str]:
    return frozenset(
        _validated_world_selector(value)
        for key in ("world_id", "worldId", "managed_world_id", "managedWorldId")
        for value in request.query_params.getlist(key)
    )


async def request_world_ids(request: Request, *, collect_body_worlds: bool = True, max_bytes: int = MAX_WORLD_SCOPE_BODY_BYTES) -> frozenset[str]:
    found = set(_query_world_ids(request))
    body = await _read_bounded_request_body(request, max_bytes=max_bytes)
    if not body:
        return frozenset(found)

    content_types = request.headers.getlist("content-type")
    if len(content_types) != 1:
        raise _invalid_world_request_body()
    content_type_parts = content_types[0].split(";")
    media_type = content_type_parts[0].strip().lower()
    json_media_type = media_type == "application/json" or (
        media_type.startswith("application/") and media_type.endswith("+json")
    )
    if not json_media_type:
        raise _invalid_world_request_body()

    charsets = [
        parameter.split("=", 1)[1].strip().strip('"').lower()
        for parameter in content_type_parts[1:]
        if parameter.strip().lower().startswith("charset=")
    ]
    if len(charsets) > 1 or (charsets and charsets[0] not in {"utf-8", "utf8"}):
        raise _invalid_world_request_body()
    content_encodings = request.headers.getlist("content-encoding")
    if len(content_encodings) > 1 or (
        content_encodings and content_encodings[0].strip().lower() != "identity"
    ):
        raise _invalid_world_request_body()

    try:
        payload = json.loads(body.decode("utf-8"), object_pairs_hook=_strict_json_object)
    except (json.JSONDecodeError, UnicodeDecodeError, ValueError, RecursionError) as exc:
        raise _invalid_world_request_body() from exc
    if not isinstance(payload, (Mapping, list)):
        raise _invalid_world_request_body()
    if collect_body_worlds:
        found.update(_collect_world_ids(payload))
    return frozenset(found)


def authorize_world_access(
    subject: str,
    world_ids: frozenset[str],
    *,
    access: Mapping[str, frozenset[str]],
) -> frozenset[str]:
    """Authorize the entire scope and return only IDs verified as owned by this subject."""
    if not subject or not world_ids:
        raise HTTPException(
            status_code=403,
            detail={"code": "hosted_world_context_required"},
        )
    dynamic_ids = {world_id for world_id in world_ids if subject not in access.get(world_id, frozenset())}
    if not dynamic_ids:
        return frozenset()
    # An explicit deployment capability gate protects existing installations;
    # shared DB policy remains the authoritative multiworker enable/revoke gate.
    if os.environ.get("DMB_HOSTED_OWNER_CREATION_CAPABILITY", "") != "1":
        raise HTTPException(status_code=403, detail={"code": "hosted_world_forbidden"})
    # The legacy static path does not depend on dynamic policy availability.
    # Dynamic admission is a separate, current, creator-and-owner-bound grant.
    from application_state.errors import ApplicationStateError
    from application_state.world_catalog.hosted_creation import owner_admission

    try:
        admitted, _ = owner_admission(subject, requested_ids=dynamic_ids)
    except ApplicationStateError as exc:
        raise HTTPException(
            status_code=503, detail={"code": "world_authorization_unavailable"}
        ) from exc
    if not dynamic_ids.issubset(admitted):
        raise HTTPException(
            status_code=403,
            detail={"code": "hosted_world_forbidden"},
        )
    return frozenset(dynamic_ids)


async def _resolve_authoritative_world_id(
    request: Request,
    resolver: WorldScopeResolver,
) -> str:
    try:
        result = resolver(request)
        if inspect.isawaitable(result):
            result = await result
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=403,
            detail={"code": "hosted_world_context_required"},
        ) from exc
    if (
        not isinstance(result, str)
        or not result.strip()
        or result != result.strip()
        or any(ord(character) < 0x21 for character in result)
    ):
        raise HTTPException(
            status_code=403,
            detail={"code": "hosted_world_context_required"},
        )
    return result


def require_hosted_write_origin(request: Request) -> None:
    require_cookie_write_origin(
        request,
        trusted_origins=trusted_frontend_origins(),
    )


def install_hosted_request_boundary(
    application: FastAPI,
    *,
    world_scope_resolvers: WorldScopeResolvers | None = None,
    collection_authorizers: WorldCollectionAuthorizers | None = None,
) -> None:
    """Mount the API boundary with code-owned resource-to-World resolvers.

    Each key is an exact (HTTP method, route path) pair. A resolver must look
    up the requested resource using server-side state and return its single
    authoritative World ID. Client World selectors are checked for consistency
    only; they never establish authorization. The default is intentionally
    empty because production resource bindings have not been reviewed.
    """
    if world_scope_resolvers and not _valid_world_scope_resolvers(
        world_scope_resolvers
    ):
        raise ValueError("world_scope_resolvers_invalid")
    route_resolvers = dict(world_scope_resolvers or {})
    from starlette.routing import compile_path

    world_path_resolvers = [
        (method, path, compile_path(path)[0], resolver)
        for (method, path), resolver in route_resolvers.items()
        if any(marker in path for marker in ("{candidate_id}", "{world_id}", "{document_id}", "{run_id}", "{asset_id}", "{draft_id}", "{encounter_id}", "{operation_id}", "{action_id}", "{request_id}", "{citation_id}"))
    ]
    collections = dict(collection_authorizers or {})
    # These exact collection capabilities are code-owned; none is a prefix
    # exemption or permission to list arbitrary World data.
    if any(
        key not in {
            ("GET", "/api/live/world-containers"),
            ("POST", "/api/live/world-containers"),
            ("POST", "/api/live/world-containers/inventory"),
            ("POST", "/api/live/world-containers/deletion"),
        } or not callable(authorizer)
        for key, authorizer in collections.items()
    ) or set(collections) & set(route_resolvers):
        raise ValueError("hosted_collection_policy_invalid")

    @application.middleware("http")
    async def hosted_request_boundary(request: Request, call_next):
        if request.url.path != "/api" and not request.url.path.startswith("/api/"):
            return await call_next(request)
        timing = (getattr(request.state, "agent_turn_http_timing", None)
                  or getattr(request.state, "agent_read_http_timing", None))
        measure = timing.phase if timing is not None else nullcontext

        environment = deployment_environment()
        mode = auth_mode()
        if environment in LOCAL_ENVIRONMENTS and mode == LOCAL_MODE:
            try:
                require_local_unproxied_loopback(request)
            except HTTPException as exc:
                return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
            return await call_next(request)

        if environment != PRODUCTION_ENVIRONMENT or mode != HOSTED_MODE:
            return JSONResponse(
                status_code=503,
                content={"detail": {"code": "hosted_auth_unavailable"}},
            )

        # Public release reads are exact, read-only capabilities. They never
        # authorize a World route, accept selectors, or bypass the local-mode
        # loopback boundary above. Both switches are deliberately default-off.
        if (request.method == "GET" and _GUEST_READ_PATH.fullmatch(request.url.path)
            and os.environ.get("DMB_GUEST_RELEASE_ENABLED") == "1"
            and os.environ.get("DMB_GUEST_RELEASE_PUBLIC_ENABLED") == "1"):
            try:
                if request.query_params or await _read_bounded_request_body(request, max_bytes=0):
                    raise HTTPException(status_code=400)
            except HTTPException:
                return JSONResponse(status_code=400, content={"detail": {"code": "invalid_guest_request"}},
                                    headers={"Cache-Control": "no-store"})
            response = await call_next(request)
            response.headers["Cache-Control"] = "no-store"
            response.headers["X-Content-Type-Options"] = "nosniff"
            return response

        # The route enforces its own secure cookie, origin and CSRF checks.
        if (os.environ.get("DMB_HOSTED_GUEST_GRAPH_ENABLED") == "1"
                and _GUEST_GRAPH_PATH.fullmatch(request.url.path)
                and ((request.method == "GET" and (request.url.path.endswith("/graph")
                                                   or "/operations/" in request.url.path
                                                   or request.url.path.endswith("/sources")))
                     or (request.method == "POST" and request.url.path.rsplit("/", 1)[-1]
                         in {"session", "world", "prepare", "confirm", "reset"}))):
            response = await call_next(request)
            response.headers["Cache-Control"] = "no-store"
            response.headers["X-Content-Type-Options"] = "nosniff"
            return response

        # Logout is intentionally allowed to clear an expired session. Its
        # route still enforces DMS's exact Origin contract before proxying.
        if (
            request.method.upper() == "GET"
            and request.url.path in {LOGIN_PATH, AUTH_SESSION_PATH}
        ):
            return await call_next(request)

        if request.url.path != LOGOUT_PATH:
            with measure("hosted_principal"):
                resolver = getattr(request.app.state, "dms_principal_resolver", None)
                if resolver is None:
                    return JSONResponse(
                        status_code=503,
                        content={"detail": {"code": "hosted_auth_unavailable"}},
                    )
                if hasattr(resolver, "resolve"):
                    resolution = await resolver.resolve(request)
                    if resolution.status == "unavailable":
                        return JSONResponse(
                            status_code=503,
                            content={
                                "detail": {
                                    "code": "authentication_service_unavailable",
                                    "message": "Buddy couldn’t verify your session. Try again in a moment.",
                                },
                            },
                        )
                    principal = resolution.principal
                else:
                    principal = await resolver(request)
            if principal is None:
                from apps.live_control_server.services.guest_build_access import (
                    admit_guest_build_request, matches_guest_build_route, require_guest_build_world,
                    admit_guest_conversation_request, matches_guest_conversation_route,
                )
                from application_state.index_graph.sessions import hosted_guest_world_enabled
                if (hosted_guest_world_enabled()
                        and os.getenv("DMB_HOSTED_GUEST_CONVERSATION_ENABLED") == "1"
                        and matches_guest_conversation_route(request.method, request.url.path)):
                    try:
                        guest_world = await admit_guest_conversation_request(request)
                        response = await call_next(request)
                        await run_in_threadpool(require_guest_build_world, request, guest_world)
                        response.headers["Cache-Control"] = "no-store"
                        response.headers["X-Content-Type-Options"] = "nosniff"
                        return response
                    except HTTPException as exc:
                        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail},
                                            headers={"Cache-Control": "no-store"})
                if hosted_guest_world_enabled() and matches_guest_build_route(request.method, request.url.path):
                    try:
                        guest_world = await admit_guest_build_request(request)
                        response = await call_next(request)
                        await run_in_threadpool(require_guest_build_world, request, guest_world)
                        response.headers["Cache-Control"] = "no-store"
                        response.headers["X-Content-Type-Options"] = "nosniff"
                        return response
                    except HTTPException as exc:
                        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail},
                                            headers={"Cache-Control": "no-store"})
                return JSONResponse(
                    status_code=401,
                    headers={"WWW-Authenticate": "Session"},
                    content={"detail": {"code": "authentication_required"}},
                )
            request.state.dms_principal = principal

        if request.method.upper() not in SAFE_METHODS:
            try:
                with measure("hosted_write_origin"):
                    require_hosted_write_origin(request)
            except HTTPException as exc:
                return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

        if request.url.path in {CURRENT_USER_PATH, LOGOUT_PATH}:
            return await call_next(request)

        collection = collections.get((request.method, request.url.path))
        if collection is not None:
            try:
                # Validate transport before applying each exact collection policy.
                limit = 16384 if request.url.path == "/api/live/world-containers/deletion" else 4096
                await request_world_ids(request, max_bytes=limit if request.method.upper() == "POST" else MAX_WORLD_SCOPE_BODY_BYTES)
                result = collection(request)
                if inspect.isawaitable(result):
                    result = await result
                if not isinstance(result, dict):
                    raise ValueError("invalid collection authorization result")
                request.state.hosted_world_collection = result
            except HTTPException as exc:
                return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
            except Exception:
                return JSONResponse(status_code=503, content={"detail": {"code": "world_authorization_unavailable"}})
            response = await call_next(request)
            response.headers["Cache-Control"] = "no-store"
            return response

        method = request.method.upper()
        route_path = request.url.path
        resolver = route_resolvers.get((method, route_path))
        if resolver is None:
            matches = [
                (path, match, candidate)
                for verb, path, pattern, candidate in world_path_resolvers
                if verb == method
                and (match := pattern.fullmatch(request.url.path))
            ]
            if len(matches) == 1:
                route_path, match, resolver = matches[0]
                params = match.groupdict()
                request.state.hosted_route_world_id = params.get("world_id")
                request.state.hosted_route_document_id = params.get("document_id")
                request.state.hosted_route_run_id = params.get("run_id")
                request.state.hosted_route_candidate_id = params.get("candidate_id")
                request.state.hosted_route_draft_id = params.get("draft_id")
                request.state.hosted_route_asset_id = params.get("asset_id")
        if resolver is None:
            return JSONResponse(
                status_code=403,
                content={"detail": {"code": HOSTED_WORLD_ROUTE_POLICY_ERROR}},
            )

        try:
            # These upload handlers stream and bound opaque bytes after World
            # and Origin authorization.
            if method == "POST" and route_path in {BUILD_PDF_SOURCES_PATH, IMAGE_IMPORT_PATH, MAP_IMPORT_PATH, PLAYERS_PATH, PLAYER_IMPORT_PATH, PLAYER_PREVIEW_PATH}:
                requested_world_ids = _query_world_ids(request)
            else:
                # Sealed Worldbuilding plans include both managed and native IDs.
                # The exact resolver validates both against the saved run and World binding.
                with measure("hosted_world_selectors"):
                    requested_world_ids = await request_world_ids(
                        request,
                        collect_body_worlds=(method, route_path) != (
                            "POST", "/api/live/extract-promote/worldbuilding/confirm",
                        ),
                    )
            with measure("hosted_world_access"):
                resolved_world_id = await _resolve_authoritative_world_id(request, resolver)
                if requested_world_ids and requested_world_ids != frozenset({resolved_world_id}):
                    raise HTTPException(
                        status_code=403,
                        detail={"code": "hosted_world_context_mismatch"},
                    )
                # This exact resolver already authorized the resolved World and
                # checked ownership. Alternate resolvers still need the grant.
                if (method, route_path) == ("POST", "/api/live/agent/turn"):
                    from .hosted_native_graph_access import resolve_hosted_chat_turn

                    grant_checked = resolver is resolve_hosted_chat_turn
                elif (method, route_path) == ("GET", "/api/live/agent/worlds/{world_id}/conversations/active/messages"):
                    from .hosted_native_graph_access import resolve_hosted_conversation_world

                    grant_checked = resolver is resolve_hosted_conversation_world
                else:
                    grant_checked = False
                if not grant_checked:
                    principal = getattr(request.state, "dms_principal", None)
                    await run_in_threadpool(
                        authorize_world_access,
                        principal.subject if principal is not None else "",
                        frozenset({resolved_world_id}),
                        access=hosted_world_access(),
                    )
        except HTTPException as exc:
            return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
        response = await call_next(request)
        if any(hasattr(request.state, marker) for marker in (
            "hosted_native_graph_world", "hosted_build_pdf_world", "hosted_build_page_world",
            "hosted_document_inventory_world", "hosted_plan_context_world", "hosted_combat_encounter_world", "hosted_conversation_world",
            "hosted_loose_ends_world",
        )):
            response.headers["Cache-Control"] = "no-store"
        return response


__all__ = [
    "AUTH_MODE_ENV",
    "CURRENT_USER_PATH",
    "DMS_API_ORIGIN_ENV",
    "DEPLOYMENT_ENVIRONMENT_ENV",
    "HOSTED_MODE",
    "HOSTED_WORLD_ACCESS_ENV",
    "AUTH_SESSION_PATH",
    "APPLICATION_STATE_DSN_ENV",
    "LOCAL_ENVIRONMENTS",
    "LOCAL_MODE",
    "LOGIN_PATH",
    "LOGOUT_PATH",
    "PRODUCTION_ENVIRONMENT",
    "PERSISTENT_ROOT_ENVS",
    "WORLD_GRAPH_DSN_ENV",
    "auth_mode",
    "authorize_world_access",
    "deployment_environment",
    "hosted_world_access",
    "install_hosted_request_boundary",
    "request_world_ids",
    "require_hosted_write_origin",
    "require_local_unproxied_loopback",
    "safe_hosted_return_path",
    "trusted_frontend_origins",
    "validate_hosted_auth_configuration",
]
