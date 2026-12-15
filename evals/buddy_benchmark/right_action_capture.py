"""Serial, isolated mounted execution for registered Right Action cases."""

from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
import multiprocessing
import os
from time import monotonic
from pathlib import Path

from .artifacts import immutable_save
from .right_action_coverage import MATRIX, TIERS, matrix_cases, mounted_case_contracts


def selected_members(path, *, case_id=None, tier=None, surface=None):
    from .workflow import read_pin

    path = Path(path).resolve()
    config = json.loads(path.read_bytes())
    if config.get("schema") != "dmb_right_action_execution_v1":
        raise ValueError("Unknown Right Action execution manifest")
    matrix = read_pin(config["matrix"], path.parent)
    if matrix != MATRIX.read_bytes():
        raise ValueError("Execution manifest differs from the current canonical matrix")
    cases = matrix_cases(matrix)
    if case_id is not None and case_id not in cases:
        raise ValueError(f"Unknown Right Action case {case_id}")
    if tier is not None and tier not in TIERS:
        raise ValueError(f"Unknown Right Action tier {tier}")
    contracts = mounted_case_contracts()
    members = {}
    for member in config["members"]:
        case, variant = member["id"], member["variant"]
        if (case not in cases or case not in contracts or variant not in contracts[case][2]
                or (case, variant) in members):
            raise ValueError(f"Unknown or duplicate mounted member {case}/{variant}")
        members[case, variant] = member["capture"]

    registered_cases = {case for case, _ in members}
    selected = {
        case: contracts[case] for case in cases if case in registered_cases
        and (case_id is None or case == case_id)
        and (tier is None or cases[case] == tier)
        and (surface is None or contracts[case][1] == surface)
    }
    if not selected:
        raise ValueError("No registered mounted members match the selectors")
    jobs, registrations = [], []
    for case, (kind, owner_surface, variants) in selected.items():
        registrations.append({"id": case, "surface": owner_surface, "required_variants": sorted(variants)})
        for variant in sorted(variants):
            if (case, variant) not in members:
                raise ValueError(f"Missing required mounted member {case}/{variant}")
            pin = members[case, variant]
            jobs.append((case, variant, kind, (path.parent / pin["path"]).resolve(), pin["sha256"]))
    smoke = members.get(("CLARIFY-1", "primary"))
    if smoke is None:
        raise ValueError("Mounted execution requires a pinned CLARIFY-1 provider smoke member")
    smoke_job = ("CLARIFY-1", "primary", "clarification", (path.parent / smoke["path"]).resolve(), smoke["sha256"])
    return config["matrix"] | {"path": str((path.parent / config["matrix"]["path"]).resolve())}, jobs, registrations, smoke_job


def preflight(jobs):
    from apps.live_control_server.services.plan_jev_dispatch import request_budget

    from .browser_capture import browser_inputs
    from .build_page_edit import FIXTURE
    from .clarification_fixture import require_starting_manifest
    from .cohort_capture import APP_DSN, CORE_DSN, _endpoint, require_read_only_core
    from .plan_cards import FIXTURE as PLAN_CARDS
    from .workflow import load_manifest, read_pin, validate_template, verify_runtime

    for name in (APP_DSN, CORE_DSN, "TYPESAFE_JEV_API_KEY", "OPENAI_API_KEY"):
        if not os.environ.get(name, "").strip():
            raise ValueError(f"Missing configured input {name}")
    policy = request_budget()
    fixtures = json.loads(FIXTURE.with_name("clarification.json").read_bytes())["cases"]
    fixtures.extend(json.loads(FIXTURE.with_name("discussion.json").read_bytes())["cases"])
    fixtures.append(json.loads(FIXTURE.read_bytes()))
    fixtures.append(json.loads(PLAN_CARDS.read_bytes()))
    fixtures_by_id = {fixture["id"]: fixture for fixture in fixtures}
    require_read_only_core(os.environ[CORE_DSN])
    for case, variant, kind, manifest, digest in jobs:
        member, base = load_manifest(manifest, expected_sha256=digest)
        if not member.get("pins"):
            raise ValueError("Capture requires pinned runtime/source evidence")
        if member["provider_policy"] != policy:
            raise ValueError("Mounted capture provider policy differs from the configured routes")
        spec = member["browser_capture"]
        template = member["request_template"]
        plan = kind == "plan_cards"
        validate_template(template, member["world"], build_sequence=not plan)
        if ("build_history" in member or "build_editor_snapshot" in member
                or any("lore_confirmation" in row for row in member["cases"])):
            raise ValueError("Right Action members require a fresh standalone capture")
        fixture = fixtures_by_id[case]
        if ([(row["id"], row["question"]) for row in member["cases"]] != [(case, fixture["question"])]
                or member.get("conversation_mode") != ("fresh_per_case" if plan else "build_sequence")
                or template["surface"]["surface_id"] != fixture["surface"]):
            raise ValueError(f"Mounted capture member differs from {case}/{variant}")
        if kind in {"clarification", "discussion"}:
            if spec.get(kind) is not True:
                raise ValueError(f"Expected the mounted {kind} driver for {case}")
            require_starting_manifest(member["world"], template["primary_work"])
        elif plan:
            if (set(spec) != {"bundle", "bundle_inventory", "selection_text"}
                    or spec["selection_text"] != fixture["selection"]
                    or template["client_work_state"] != "saved_clean"
                    or template["primary_work"]["expected_content_sha256"]
                        != sha256(fixture["starting_markdown"].encode()).hexdigest()):
                raise ValueError("Expected the mounted Plan card review fixture")
        else:
            key = "stale_page_edit" if variant == "stale_target" else "lose_confirm_ack"
            if (spec.get("confirm_save") is not True or spec.get(key) is not True
                    or set(spec) != {"bundle", "bundle_inventory", "selection_text", "confirm_save", key}
                    or spec["selection_text"] != fixture["selection"]
                    or template["primary_work"]["expected_content_sha256"]
                        != sha256(fixture["starting_markdown"].encode()).hexdigest()):
                raise ValueError(f"Expected the mounted {variant} Build page edit driver")
        app, core = (member["isolation"][owner] for owner in ("app", "native"))
        if (app["system_identifier"], app["oid"]) == (core["system_identifier"], core["oid"]):
            raise ValueError("App template must be distinct from read-only Core")
        _endpoint(os.environ[APP_DSN], app)
        _endpoint(os.environ[CORE_DSN], core)
        read_pin(core["inventory"], base)
        verify_runtime(member["runtime"], base)
        browser_inputs(member, base, build_fixture=not plan, live_plan=plan)

    return policy["providerRoles"]


def capture_right_action(path, output, *, case_id=None, tier=None, surface=None, project_core_inventory=True,
                         workers=1):
    from .cohort_capture import APP_DSN, _capture_member
    from .right_action_smoke import classify_smoke, provider_receipt

    admitted_at = monotonic()
    if type(workers) is not int or workers not in {1, 2}:
        raise ValueError("Mounted Right Action supports one or two workers")
    output = Path(output).resolve()
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    try:
        matrix, jobs, registrations, smoke_job = selected_members(path, case_id=case_id, tier=tier, surface=surface)
        roles = preflight(dict.fromkeys((smoke_job, *jobs)))
    except Exception as error:
        immutable_save(output, "smoke", {"status": "configuration_error", "error_type": type(error).__name__})
        raise

    outcomes = [{"id": case, "variant": variant, "status": "not_started",
                 "capture_manifest": {"path": str(manifest), "sha256": digest}}
                for case, variant, _, manifest, digest in jobs]
    def collect(job, outcome, target, capture_path, future=None):
        case, variant, kind, _, _ = job
        outcome["status"] = "interrupted"
        try:
            if future is not None:
                outcome["worker_seconds"] = future.result()
            routes, _, _ = provider_receipt(capture_path / case, roles)
            outcome["routes"] = routes
            if any(row["status"] in {"provider_failure", "invalid_output", "route_denied"}
                   for row in routes.values()):
                raise RuntimeError("Mounted member provider route failed")
            assessment = retain_member_assessment(capture_path / case, case, kind, variant)
            outcome.update(status="captured", assessment=assessment, collected_offset_seconds=monotonic() - admitted_at)
        except Exception as error:
            if "routes" not in outcome:
                try:
                    outcome["routes"], _, _ = provider_receipt(capture_path / case, roles)
                except (OSError, ValueError, KeyError, TypeError):
                    outcome["route_evidence"] = "unverified"
            outcome.update(status="capture_failed", error_type=type(error).__name__)
            raise RuntimeError(f"Mounted member {case}/{variant} did not yield complete capture evidence") from error
        finally:
            immutable_save(target, "outcome", outcome)

    try:
        with ProcessPoolExecutor(max_workers=workers, max_tasks_per_child=1,
                                 mp_context=multiprocessing.get_context("spawn")) as executor:
            smoke_path = output / "smoke-capture"
            smoke_case, _, _, smoke_manifest, smoke_digest = smoke_job
            capture_error = None
            smoke_seconds = None
            try:
                smoke_seconds = executor.submit(_capture_member, smoke_manifest, smoke_path, os.environ[APP_DSN], smoke_digest,
                                browser_case=smoke_case, context_only=False, driver="live_build",
                                dedicated_app=True, project_core_inventory=project_core_inventory).result()
            except Exception as error:
                capture_error = error
            try:
                receipt = classify_smoke(smoke_path / smoke_case, roles)
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
                receipt = {"case": smoke_case, "status": "unverified", "evidence_error_type": type(error).__name__}
            if capture_error is not None:
                if receipt["status"] not in {"provider_failure", "invalid_output", "route_denied"}:
                    receipt["status"] = "capture_failed"
                receipt["error_type"] = type(capture_error).__name__
            if smoke_seconds is not None:
                receipt["worker_seconds"] = smoke_seconds
            immutable_save(output, "smoke", receipt)
            if capture_error is not None:
                raise RuntimeError(f"Mounted provider smoke failed: {receipt['status']}") from capture_error
            if receipt["status"] != "passed":
                raise RuntimeError(f"Mounted provider smoke failed: {receipt['status']}")

            pending = []
            for job, outcome in zip(jobs, outcomes, strict=True):
                case, variant, _, _, _ = job
                target = output / "members" / f"{case}-{variant}"
                if job == smoke_job:
                    outcome.update(reused_smoke=True, worker_seconds=smoke_seconds)
                    collect(job, outcome, target, smoke_path)
                else:
                    pending.append((job, outcome, target))

            for start in range(0, len(pending), workers):
                submitted = []
                errors = []
                for job, outcome, target in pending[start:start + workers]:
                    case, variant, kind, manifest, digest = job
                    try:
                        future = executor.submit(_capture_member, manifest, target, os.environ[APP_DSN], digest,
                                                 browser_case=case, context_only=False,
                                                 driver="live_plan" if kind == "plan_cards" else "live_build",
                                                 dedicated_app=True, project_core_inventory=project_core_inventory)
                    except Exception as error:
                        outcome.update(status="submission_failed", error_type=type(error).__name__)
                        immutable_save(target, "outcome", outcome)
                        errors.append(error)
                        break
                    outcome["status"] = "interrupted"
                    submitted.append((job, outcome, target, future))
                for job, outcome, target, future in submitted:
                    try:
                        collect(job, outcome, target, target, future)
                    except Exception as error:
                        errors.append(error)
                if errors:
                    raise errors[0]
    finally:
        immutable_save(output, "members", {"core_inventory": "postgres" if project_core_inventory else "client",
                                            "workers": workers, "cases": outcomes})
        immutable_save(output, "coverage-manifest", {
            "schema": "dmb_right_action_coverage_v1", "matrix": matrix, "cases": registrations,
            "assessments": [outcome["assessment"] for outcome in outcomes if "assessment" in outcome],
        })


def retain_member_assessment(directory, case, kind, variant):
    from .workflow import action_report

    def pin(path):
        return {"path": str(path), "sha256": sha256(path.read_bytes()).hexdigest()}

    if kind in {"clarification", "discussion"}:
        observation = directory / f"{kind}-observation.json"
        delivery = {}
        if kind == "discussion":
            delivery = {key: pin(directory / f"{key}.json") for key in ("request", "history-after")}
            readback = directory / "build-proposal-readback.json"
            if readback.exists():
                delivery["proposal"] = pin(readback)
        immutable_save(directory, f"{kind}-assessment", {
            "schema": "dmb_aw_assessment_v1",
            "cases": [{"id": case, "kind": kind, "observation": pin(observation), **delivery,
                       "turn_inventory": pin(directory / "turn-inventory.json")}],
        })
        path = directory / f"{kind}-assessment.json"
    elif kind == "plan_cards":
        from uuid import UUID
        from .plan_cards import EVIDENCE, FIXTURE, writer_reference

        observation = {
            name: pin((directory.parent if name == "browser-timing" else directory) / f"{name}.json")
            for name in EVIDENCE
        } | {"fixture_sha256": sha256(FIXTURE.read_bytes()).hexdigest()}
        trace = json.loads((directory / "context-trace.json").read_bytes())
        answer = json.loads((directory / "answer-http.json").read_bytes())
        reference = writer_reference(trace, answer["body"].get("plan_proposal"))
        if reference:
            prompts = directory.parent / "runtime-artifacts/out/agent_request_evidence"
            prompt = prompts / f"{UUID(reference['evidence_id'])}.json"
            if prompt.is_file() and not prompt.is_symlink():
                observation["writer_prompt"] = pin(prompt)
        immutable_save(directory, "plan-cards-observation", observation)
        immutable_save(directory, "plan-cards-assessment", {
            "schema": "dmb_aw_assessment_v1",
            "cases": [{"id": case, "kind": kind, "observation": pin(directory / "plan-cards-observation.json"),
                       "turn_inventory": pin(directory / "turn-inventory.json")}],
        })
        path = directory / "plan-cards-assessment.json"
    else:
        path = directory / "page-edit-assessment.json"
    assessment = pin(path)
    rows = action_report(path, expected_sha256=assessment["sha256"])["cases"]
    if [(row["id"], row["kind"], row.get("variant", "primary")) for row in rows] != [(case, kind, variant)]:
        raise ValueError(f"Mounted assessment differs from {case}/{variant}")
    return assessment
