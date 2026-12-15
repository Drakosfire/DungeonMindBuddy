"""Seed and run the registered Right Action fixtures in an isolated local lab."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

from .artifacts import immutable_save
from .build_page_edit import FIXTURE as PAGE_FIXTURE
from .clarification_fixture import TITLE, require_starting_manifest, starting_markdown
from .plan_cards import FIXTURE as PLAN_FIXTURE
from .right_action_capture import capture_right_action
from .right_action_coverage import MATRIX, TIERS, coverage_report


def _pin(path):
    path = Path(path).resolve()
    return {"path": str(path), "sha256": sha256(path.read_bytes()).hexdigest()}


def _absolute_pins(value, base):
    if not isinstance(value, dict):
        return value
    return {key: str((base / item).resolve()) if key in {"path", "bundle"}
            else _absolute_pins(item, base) for key, item in value.items()}


def _seed_targets(dsn):
    import psycopg

    from application_state.cli import upgrade_to_head
    from application_state.content.pages import create_committed_lore_page
    from application_state.content.service import commit_plan, create_world_plan
    from application_state.world_catalog.service import create_world, list_worlds

    upgrade_to_head(dsn=dsn)
    if list_worlds():
        raise ValueError("Right Action requires an empty App fixture template")
    build_world = create_world(name="[TEST] Right Action page edit").record.world_id
    with psycopg.connect(dsn) as connection:
        state, revision = create_committed_lore_page(
            connection, world_id=build_world, title=TITLE, markdown=starting_markdown()
        )
    build = {"kind": "build", "object_id": str(revision.work_object_id),
             "expected_revision": state.page.object_revision, "expected_content_sha256": revision.content_sha256}
    require_starting_manifest(build_world, build)

    plan_world = create_world(name="[TEST] Right Action Plan cards").record.world_id
    fixture = json.loads(PLAN_FIXTURE.read_bytes())
    plan = create_world_plan(title="Ferry Crossing", world_id=plan_world)
    plan, revision = commit_plan(str(plan.work_object_id), fixture["starting_markdown"],
                                 expected_revision=plan.object_revision, expected_world_id=plan_world)
    plan_work = {"kind": "plan", "object_id": str(plan.work_object_id),
                 "expected_revision": plan.object_revision, "expected_revision_n": revision.revision_n,
                 "expected_content_sha256": revision.content_sha256}
    return {"build": (build_world, build), "plan": (plan_world, plan_work)}


def _write_execution(output, recipe, targets, isolation):
    from apps.live_control_server.services.plan_jev_dispatch import request_budget

    clarification_file = PAGE_FIXTURE.with_name("clarification.json")
    page = json.loads(PAGE_FIXTURE.read_bytes())
    plan = json.loads(PLAN_FIXTURE.read_bytes())
    specs = [(case, clarification_file, "primary", {"clarification": True})
             for case in json.loads(clarification_file.read_bytes())["cases"]]
    discussion_file = PAGE_FIXTURE.with_name("discussion.json")
    specs.extend((case, discussion_file, "primary", {"discussion": True})
                 for case in json.loads(discussion_file.read_bytes())["cases"])
    specs.extend((page, PAGE_FIXTURE, variant, {
        "selection_text": page["selection"], "confirm_save": True, option: True,
    }) for variant, option in (("primary", "lose_confirm_ack"), ("stale_target", "stale_page_edit")))
    specs.append((plan, PLAN_FIXTURE, "primary", {"selection_text": plan["selection"]}))

    members = []
    policy = request_budget()
    for case, fixture, variant, options in specs:
        surface = case["surface"]
        world, work = targets[surface]
        build = surface == "build"
        name = f"{case['id']}-{variant}"
        immutable_save(output, name, {
            "schema": "dmb_ordinary_benchmark_v1", "world": world,
            "conversation_mode": "build_sequence" if build else "fresh_per_case",
            "pins": [_pin(fixture)], "runtime": recipe["runtime"],
            "browser_capture": recipe["browser_capture"] | options, "provider_policy": policy,
            "isolation": isolation, "cases": [case],
            "request_template": {
                "schema": "dmb_agent_turn_request_v1",
                "surface": {"surface_id": surface, "instance_id": work["object_id"]},
                "owner_scope": {"kind": "world", "world_id": world},
                "primary_work": work, "client_work_state": "saved_clean",
                "graph_request": {"mode": "world", "world_id": world} if build else {"mode": "none"},
            },
        })
        members.append({"id": case["id"], "variant": variant, "capture": _pin(output / f"{name}.json")})
    immutable_save(output, "execution-manifest", {
        "schema": "dmb_right_action_execution_v1", "matrix": _pin(MATRIX), "members": members,
    })


def run_lab(recipe_path, output, *, case_id=None, tier=None, surface=None, workers=1):
    from .cohort_capture import APP_DSN, CORE_DSN, _endpoint, require_read_only_core
    from .disposable_database import disposable_benchmark_database
    from .workflow import read_pin, verify_runtime

    recipe_path = Path(recipe_path).resolve()
    base = recipe_path.parent
    recipe_bytes = recipe_path.read_bytes()
    recipe = _absolute_pins(json.loads(recipe_bytes), base)
    if (set(recipe) != {"schema", "app_template", "native", "runtime", "browser_capture"}
            or recipe["schema"] != "dmb_right_action_lab_v1"
            or set(recipe["browser_capture"]) != {"bundle", "bundle_inventory"}):
        raise ValueError("Invalid Right Action lab recipe")
    app, core = recipe["app_template"], recipe["native"]
    app_dsn, core_dsn = os.environ[APP_DSN], os.environ[CORE_DSN]
    _endpoint(app_dsn, app)
    _endpoint(core_dsn, core)
    require_read_only_core(core_dsn)
    if (app["system_identifier"], app["oid"]) == (core["system_identifier"], core["oid"]):
        raise ValueError("App template and Core must be distinct")
    verify_runtime(recipe["runtime"], base)
    read_pin(recipe["browser_capture"]["bundle_inventory"], base)
    read_pin(core["inventory"], base)

    output = Path(output).resolve()
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    immutable_save(output, "recipe-pin", {
        "path": str(recipe_path), "sha256": sha256(recipe_bytes).hexdigest(),
    })
    url = urlsplit(app_dsn)
    def record_cleanup(removed):
        immutable_save(output, "seed-cleanup", {"app": removed, "status": "removed"})

    with disposable_benchmark_database(url._replace(path="/postgres").geturl(), app,
                                       on_removed=record_cleanup) as clone:
        dsn = url._replace(path="/" + clone["database"]).geturl()
        with patch.dict(os.environ, {APP_DSN: dsn}):
            targets = _seed_targets(dsn)
            _write_execution(output, recipe, targets, {"app": clone, "native": core})
            capture_right_action(output / "execution-manifest.json", output / "execution",
                                 case_id=case_id, tier=tier, surface=surface, workers=workers)
    report = coverage_report(output / "execution" / "coverage-manifest.json")
    immutable_save(output, "coverage", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recipe", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--case")
    parser.add_argument("--tier", choices=TIERS)
    parser.add_argument("--surface", choices=("build", "plan"))
    parser.add_argument("--workers", type=int, choices=(1, 2), default=1)
    args = parser.parse_args()
    run_lab(args.recipe, args.output, case_id=args.case, tier=args.tier, surface=args.surface, workers=args.workers)


if __name__ == "__main__":
    main()
