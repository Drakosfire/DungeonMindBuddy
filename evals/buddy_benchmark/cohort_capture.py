"""Parallel ordinary retrieval with a single pinned, read-only Core snapshot."""

from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager, nullcontext
import json
import multiprocessing
import os
from pathlib import Path
from time import monotonic
from urllib.parse import quote, urlparse

import psycopg
from psycopg.rows import dict_row

from .artifacts import immutable_save, row_inventory

APP_DSN = "DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL"
CORE_DSN = "DUNGEONMIND_WORLD_GRAPH_AUTHORITY_DATABASE_URL"


def require_read_only_core(dsn):
    """Require a read-only session and a login without durable write privileges."""
    with psycopg.connect(dsn) as conn:
        read_only, trusted_login = conn.execute("""
            SELECT current_setting('transaction_read_only') = 'on',
                   NOT (r.rolsuper OR r.rolcreaterole OR r.rolcreatedb
                       OR r.rolreplication OR r.rolbypassrls)
                   AND current_user = session_user
                   AND NOT EXISTS (
                       SELECT FROM pg_auth_members WHERE member = r.oid
                   )
                   AND NOT has_database_privilege(current_database(), 'CREATE')
                   AND NOT EXISTS (
                       SELECT FROM pg_database d WHERE d.datname = current_database() AND d.datdba = r.oid
                   )
                   AND NOT EXISTS (
                       SELECT FROM pg_namespace n
                       WHERE n.nspname !~ '^pg_' AND n.nspname <> 'information_schema'
                       AND (n.nspowner = r.oid OR has_schema_privilege(n.oid, 'CREATE'))
                   )
                   AND NOT EXISTS (
                       SELECT FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                       WHERE n.nspname !~ '^pg_' AND n.nspname <> 'information_schema'
                       AND (c.relowner = r.oid OR CASE
                           WHEN c.relkind = 'S' THEN has_sequence_privilege(c.oid, 'USAGE,UPDATE')
                           WHEN c.relkind IN ('r','p','v','m','f') THEN
                               has_table_privilege(c.oid, 'INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER')
                               OR has_any_column_privilege(c.oid, 'INSERT,UPDATE')
                           ELSE false END)
                   )
                   AND NOT EXISTS (
                       SELECT FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
                       WHERE n.nspname !~ '^pg_' AND n.nspname <> 'information_schema'
                       AND (p.proowner = r.oid OR (p.prosecdef AND has_function_privilege(p.oid, 'EXECUTE')))
                   )
            FROM pg_roles r WHERE r.rolname = current_user
        """).fetchone()
        if not (read_only and trusted_login):
            raise ValueError("Cohort Core requires a read-only session and a dedicated non-writing login")


@contextmanager
def readonly(dsn):
    with psycopg.connect(dsn, options="-c default_transaction_read_only=on", row_factory=dict_row) as conn:
        yield conn


def _endpoint(dsn, expected):
    url = urlparse(dsn)
    if (url.hostname not in {"localhost", "127.0.0.1", "::1"}
            or (url.hostname, url.port, url.path[1:]) !=
            (expected["host"], expected["port"], expected["database"])):
        raise ValueError("Cohort database differs from the pinned isolated endpoint")
    with readonly(dsn) as conn:
        actual = conn.execute("""
            SELECT current_database() AS name, oid::text AS oid,
                   (SELECT system_identifier::text FROM pg_control_system()) AS system
            FROM pg_database WHERE datname = current_database()
        """).fetchone()
    if (actual["name"], actual["oid"], actual["system"]) != (expected["database"], expected["oid"], expected["system_identifier"]):
        raise ValueError("Cohort database identity differs from its pin")


_BROWSER_OWNER_BOUNDARIES = {"ingest_name_review", "play_choice", "image_preview", "build_fixture", "work_plan_disconnect"}
_RESPONSE_DRIVERS = {
    "request": {},
    "build_fixture": {"build_fixture": True},
    "live_build": {"build_fixture": True, "live_build": True},
    "live_plan": {"live_plan": True},
    "browser_control": {},
}


def _capture_member(manifest, output, app_dsn, manifest_sha256, *,
                    browser_case=None, detailed_trace=False, shared_app=None, context_only=True,
                    driver="request", dedicated_app=False, project_core_inventory=False):
    from .workflow import capture, load_manifest

    started = monotonic()
    scratch = output.parent / "scratch" / output.name
    scratch.mkdir(parents=True, exist_ok=False)
    for key in ("DMB_MANAGED_WORLD_DATA_ROOT", "DUNGEONMIND_LIVE_SESSION_DIR", "DUNGEONMIND_WORLD_GRAPH_ROOT"):
        directory = scratch / key
        directory.mkdir()
        os.environ[key] = str(directory)
    os.environ[APP_DSN] = app_dsn
    member, _ = load_manifest(manifest, expected_sha256=manifest_sha256)
    ingest_review = "ingest_name_review" in member.get("browser_capture", {})
    if driver in {"build_fixture", "browser_control"}:
        # Each cohort member runs in a fresh worker. A provider-free member
        # cannot inherit the credentials needed by a later ordinary member.
        for name in ("TYPESAFE_JEV_API_KEY", "OPENAI_API_KEY"):
            os.environ.pop(name, None)
    capture(manifest, output, context_only=context_only and not ingest_review,
            cohort_manifest_sha256=None if dedicated_app else manifest_sha256,
            expected_manifest_sha256=manifest_sha256 if dedicated_app else None, clone_app=dedicated_app,
            project_core_inventory=project_core_inventory,
            browser_case=browser_case, writer_transport=context_only and browser_case is not None and not ingest_review,
            detailed_trace=detailed_trace, cohort_app=shared_app, **_RESPONSE_DRIVERS[driver])
    return monotonic() - started


def protected_work_revisions(dsn, object_ids):
    """Read only the fixture pages that later members depend on."""
    with readonly(dsn) as conn:
        rows = conn.execute(
            "SELECT work_object_id, current_revision_id FROM content.work_object "
            "WHERE work_object_id = ANY(%s::uuid[])",
            (object_ids,),
        ).fetchall()
    return {str(row["work_object_id"]): str(row["current_revision_id"]) for row in rows}


def capture_cohort(manifest_path, output, *, workers, browser=False, detailed_trace=False, clone_app=False,
                   context_only=True):
    """Capture independent member manifests, then prove Core parity once."""
    from .workflow import BuildSequenceStopped, load_manifest, read_pin
    from .disposable_database import disposable_benchmark_database

    if not context_only and (browser or not clone_app):
        raise ValueError("Response cohorts require an owned App clone and per-member drivers")
    if detailed_trace and not browser:
        raise ValueError("Detailed cohort tracing requires browser mode")
    if not 1 <= workers <= 8:
        raise ValueError("Cohort workers must be between 1 and 8")
    if clone_app and (workers != 1 or (context_only and not browser)):
        raise ValueError("A shared App clone requires one worker and a supported capture mode")
    path = Path(manifest_path).resolve()
    config = json.loads(path.read_text())
    if (config.get("schema") != "dmb_context_capture_cohort_v1"
            or not isinstance(config.get("members"), list) or not config["members"]):
        raise ValueError("Cohort requires pinned ordinary capture member manifests")
    core_dsn = os.environ[CORE_DSN]
    app_url = urlparse(os.environ[APP_DSN])
    native = None
    expected_inventory = None
    cases = set()
    app_identities = set()
    protected_objects = config.get("protected_work_objects", [])
    if not context_only:
        from uuid import UUID

        if not isinstance(protected_objects, list) or not protected_objects:
            raise ValueError("Response cohorts require protected fixture work objects")
        protected_objects = [str(UUID(value)) for value in protected_objects]
        if len(protected_objects) != len(set(protected_objects)):
            raise ValueError("Duplicate protected fixture work object")
    app_template = None
    jobs = []
    fixture = None
    composed = None
    output = Path(output).resolve()
    for entry in config["members"]:
        member_path = (path.parent / entry["path"]).resolve()
        member, base = load_manifest(member_path, expected_sha256=entry["sha256"])
        if "build_fixture_restore" in entry:
            from .cohort_fixture import load_build_fixture

            if (jobs or context_only or entry.get("driver", "request") != "request"
                    or member.get("conversation_mode") != "build_sequence"
                    or "build_history" not in member):
                raise ValueError("Build fixture restore requires the first serial ordinary Build member")
            restore = entry["build_fixture_restore"]
            seed = restore.get("seed")
            if not isinstance(seed, dict) or set(seed) != {
                "page_revision", "page_sha256", "active_conversation_id", "pointer_revision", "working_copy"
            }:
                raise ValueError("Build fixture restore requires a pinned seed page and pointer")
            bundle, page = load_build_fixture(
                {key: value for key, value in restore.items() if key != "seed"},
                path.parent, world=member["world"], history_pin=member["build_history"],
                history_base=base,
            )
            obj = page["object"]
            document_id = obj["work_object_id"]
            if document_id not in protected_objects:
                raise ValueError("The restored Build page must be a protected work object")
            work = (member.get("request_template") or {}).get("primary_work") or {}
            if (work.get("kind"), work.get("object_id"), work.get("expected_revision"),
                work.get("expected_content_sha256")) != (
                    "build", document_id, obj["object_revision"], page["revision"]["content_sha256"]
                ):
                raise ValueError("Build fixture page must match the first ordinary request")
            fixture = (bundle, page, seed)
        if "composed_page_fixture" in entry:
            from .cohort_fixture import load_composed_page_fixture

            if jobs or fixture is not None or context_only or entry.get("driver") not in {"live_build", "build_fixture"}:
                raise ValueError("Composed Page fixture requires the first serial mounted Build member")
            work = (member.get("request_template") or {}).get("primary_work") or {}
            composed = load_composed_page_fixture(
                entry["composed_page_fixture"], path.parent, world=member["world"], work=work,
            )
            if composed[1] in protected_objects:
                raise ValueError("The composed Page under test cannot be a protected work object")
        app = member["isolation"]["app"]
        current_native = member["isolation"]["native"]
        locator = {k: v for k, v in current_native.items() if k != "inventory"}
        inventory = read_pin(current_native["inventory"], base)
        if native is None:
            native, expected_inventory = locator, inventory
        elif (native, expected_inventory) != (locator, inventory):
            raise ValueError("Cohort members must share the exact pinned Core inventory")
        identity = (app["system_identifier"], app["oid"])
        if identity == (native["system_identifier"], native["oid"]):
            raise ValueError("App and Core databases must differ")
        if clone_app:
            if app_template is None:
                app_template = app
                _endpoint(os.environ[APP_DSN], app_template)
            elif app != app_template:
                raise ValueError("Every member must pin the same shared App template")
        elif identity in app_identities:
            raise ValueError("Cohort requires separate App databases for each member")
        app_identities.add(identity)
        ids = {case["id"] for case in member["cases"]}
        driver = entry.get("driver", "request")
        if not isinstance(driver, str) or driver not in _RESPONSE_DRIVERS or (context_only and driver != "request"):
            raise ValueError("Invalid response cohort member driver")
        mounted_response = driver != "request"
        spec = member.get("browser_capture")
        if mounted_response and driver == "browser_control" and (
                not isinstance(spec, dict) or not ({"ingest_name_review", "play_choice"} & spec.keys())):
            raise ValueError("Browser controls require a pinned Ingest name review or Play Choice")
        if (browser or mounted_response) and (len(member["cases"]) != 1 or not isinstance(spec, dict)):
            raise ValueError("Each browser cohort member requires one case and its pinned browser capture")
        if cases & ids:
            raise ValueError("Repeated case identity in cohort")
        cases |= ids
        app_dsn = app_url._replace(path="/" + quote(app["database"], safe="")).geturl()
        if not clone_app:
            _endpoint(app_dsn, app)
        jobs.append(((member_path, output / "members" / min(ids), app_dsn, entry["sha256"]), ids, driver))

    _endpoint(core_dsn, native)
    require_read_only_core(core_dsn)
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    before = row_inventory(core_dsn, readonly=readonly)
    if before != json.loads(expected_inventory):
        raise ValueError("Native corpus differs from pinned inventory")
    immutable_save(output, "native-before", before)
    try:
        ownership = (disposable_benchmark_database(app_url._replace(path="/postgres").geturl(), app_template)
                     if clone_app else nullcontext())
        with ownership as shared_app, ProcessPoolExecutor(
                max_workers=workers, max_tasks_per_child=1,
                mp_context=multiprocessing.get_context("spawn")) as executor:
            if shared_app is not None:
                immutable_save(output, "owned-app", {"database": shared_app, "manifest": str(path)})
                shared_dsn = app_url._replace(path="/" + quote(shared_app["database"], safe="")).geturl()
                from application_state.cli import upgrade_to_head
                from unittest.mock import patch

                with patch.dict(os.environ, {APP_DSN: shared_dsn}):
                    upgrade_to_head()
                if fixture is not None:
                    from .cohort_fixture import restore_build_fixture

                    bundle, page, seed = fixture
                    receipt = restore_build_fixture(shared_dsn, shared_app, bundle, page, seed=seed)
                    immutable_save(output, "build-fixture-restored", receipt)
                if composed is not None:
                    from .cohort_fixture import prepare_composed_page_fixture

                    page_fixture, document_id = composed
                    receipt = prepare_composed_page_fixture(shared_dsn, shared_app, page_fixture, document_id)
                    immutable_save(output, "composed-page-fixture-prepared", receipt)
                jobs = [((manifest, member, shared_dsn, digest), ids, driver)
                        for (manifest, member, _, digest), ids, driver in jobs]
            if not context_only:
                fixture_before = protected_work_revisions(shared_dsn, protected_objects)
                if fixture_before.keys() != set(protected_objects):
                    raise ValueError("Protected fixture work object is missing")
                immutable_save(output, "protected-work-before", fixture_before)
            submissions = (
                (job[1], ids, executor.submit(_capture_member, *job, context_only=context_only, **(
                    {"shared_app": shared_app} if shared_app is not None else {}
                ), **(
                    {"browser_case": next(iter(ids)), "detailed_trace": detailed_trace}
                    if browser or driver != "request" else {}
                ), **({"driver": driver} if driver != "request" else {})))
                for job, ids, driver in jobs
            )
            futures = list(submissions) if context_only else submissions
            outcomes = {}
            for member, ids, future in futures:
                try:
                    error = future.exception()
                except KeyboardInterrupt:
                    if not context_only:
                        outcomes[member.name] = {"status": "interrupted"}
                        for job, _, _ in jobs:
                            outcomes.setdefault(job[1].name, {"status": "not_started"})
                        immutable_save(output, "members", outcomes)
                    raise
                if error is not None and (context_only or not isinstance(error, BuildSequenceStopped)):
                    outcomes[member.name] = {"status": "failed", "error_type": type(error).__name__}
                    if not context_only:
                        break
                    continue
                try:
                    rows = json.loads((member / "report.json").read_text())["cases"]
                    if context_only:
                        statuses = {
                            row["case_id"]: (
                                row["delivery"]["status"] if row.get("capture_boundary") in _BROWSER_OWNER_BOUNDARIES
                                else row.get("context", {}).get("status", "missing")
                            ) for row in rows
                        }
                    else:
                        statuses = {row["case_id"]: row["delivery"]["status"]
                                    if row.get("capture_status") == "complete" or row.get("capture_boundary") in _BROWSER_OWNER_BOUNDARIES else row["capture_status"]
                                    for row in rows}
                except (OSError, ValueError, KeyError, TypeError, AttributeError):
                    outcomes[member.name] = {"status": "failed", "error_type": "InvalidMemberReport"}
                    if not context_only:
                        break
                    continue
                observed_statuses = {"captured"} if context_only else {"pass", "fail"}
                captured = len(rows) == len(statuses) and statuses.keys() == ids and all(
                    statuses[row["case_id"]] in (
                        {"pass", "fail"} if row.get("capture_boundary") in _BROWSER_OWNER_BOUNDARIES else observed_statuses
                    ) for row in rows)

                if (not context_only and isinstance(error, BuildSequenceStopped)
                        and len(rows) == len(statuses) and statuses.keys() == ids):
                    deliveries = list(statuses.values())
                    if "fail" in deliveries:
                        index = deliveries.index("fail")
                        captured = (all(value == "pass" for value in deliveries[:index])
                                    and all(value == "not_started" for value in deliveries[index + 1:]))
                outcomes[member.name] = {"status": "completed" if captured else "failed",
                                         "case_statuses": statuses}
                if not context_only:
                    fixture_after = protected_work_revisions(shared_dsn, protected_objects)
                    immutable_save(member, "protected-work-after", fixture_after)
                    if fixture_after != fixture_before:
                        outcomes[member.name]["status"] = "fixture_changed"
                        break
                    if not captured:
                        break
            for job, _, _ in jobs:
                outcomes.setdefault(job[1].name, {"status": "not_started"})
            immutable_save(output, "members", outcomes)
    finally:
        _endpoint(core_dsn, native)
        require_read_only_core(core_dsn)
        after = row_inventory(core_dsn, readonly=readonly)
        immutable_save(output, "native-after", after)
        if before != after:
            raise ValueError("Native authority changed during cohort capture")
    if any(row["status"] != "completed" for row in outcomes.values()):
        raise RuntimeError("One or more cohort members failed; inspect retained outcomes")
