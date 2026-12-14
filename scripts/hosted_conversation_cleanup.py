#!/usr/bin/env python3
"""Inventory hosted test chats or erase an explicit run inventory.

Provide the existing hosted session's Cookie header in BUDDY_SESSION_COOKIE
through your runner's secret environment. Never put it in the manifest.

Inventory all owned Worlds (read-only):
    python scripts/hosted_conversation_cleanup.py inventory
Restrict inventory with one or more --world options.

After saving run evidence, provide a JSON manifest derived from the run's
recorded IDs or a separately verified backlog, with this shape:
    {"world_id": "disposable-world", "conversation_ids": ["<uuid>"]}
Preview exact IDs:
    python scripts/hosted_conversation_cleanup.py cleanup run.json
Permanently delete and verify exact IDs:
    python scripts/hosted_conversation_cleanup.py cleanup run.json --apply

Inventory title matches are leads only. Inventory output is deliberately
incompatible with the cleanup manifest.
"""

from __future__ import annotations

import argparse
from http.client import HTTPSConnection, HTTPException
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import urlencode
from uuid import UUID, uuid4


HOST = "buddy.dungeonmind.net"
ORIGIN = f"https://{HOST}"
WORLD_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,62}")


class CleanupError(Exception):
    """An API or input error that stops cleanup."""


def world_id(value):
    if not isinstance(value, str) or not WORLD_ID.fullmatch(value) or value.startswith("guest-"):
        raise CleanupError("Expected a non-guest Buddy World ID.")
    return value


def conversation_id(value):
    if not isinstance(value, str) or str(UUID(value)) != value:
        raise CleanupError("Expected a canonical conversation UUID.")
    return value


def manifest(value):
    if not isinstance(value, dict) or set(value) != {"world_id", "conversation_ids"}:
        raise CleanupError("Manifest must contain world_id and conversation_ids.")
    ids = value["conversation_ids"]
    if not isinstance(ids, list) or not ids:
        raise CleanupError("Manifest must contain at least one exact conversation ID.")
    ids = [conversation_id(item) for item in ids]
    if len(set(ids)) != len(ids):
        raise CleanupError("Manifest contains duplicate conversation IDs.")
    return world_id(value["world_id"]), ids


class HostedBuddy:
    def __init__(self, cookie):
        if not cookie or any(not 32 <= ord(char) <= 126 for char in cookie):
            raise CleanupError("Set BUDDY_SESSION_COOKIE to a valid hosted Cookie header.")
        self.cookie = cookie
        self.connection = HTTPSConnection(HOST, timeout=30)

    def request(self, path, *, command=None, allow_missing=False):
        headers = {"Accept": "application/json", "Cookie": self.cookie}
        method, body = "GET", None
        if command is not None:
            headers.update({"Origin": ORIGIN, "Content-Type": "application/json"})
            method, body = "POST", json.dumps(command)
        try:
            self.connection.request(method, path, body, headers)
            response = self.connection.getresponse()
            payload = response.read()
        except (OSError, HTTPException) as exc:
            raise CleanupError(f"{method} {path} could not be confirmed ({type(exc).__name__}).") from exc
        if response.status == 404 and allow_missing:
            if json.loads(payload) == {"detail": "Conversation not found in this World"}:
                return None
        if response.status != 200:
            raise CleanupError(f"{method} {path} returned HTTP {response.status}.")
        result = json.loads(payload)
        if not isinstance(result, dict):
            raise CleanupError(f"{method} {path} returned an unexpected response.")
        return result


def conversations_path(world):
    return f"/api/live/agent/worlds/{world}/conversations"


def check_summary(row, world, target):
    if (row["world_id"] != world or row["conversation_id"] != target
            or not isinstance(row["title"], str)):
        raise CleanupError("Conversation response differs from its World or ID.")


def inventory(api, worlds):
    if not worlds:
        catalog = api.request("/api/live/world-containers")
        worlds = [world_id(record["world_id"]) for record in catalog["records"]]
    results = []
    for world in dict.fromkeys(worlds):
        seen = set()
        candidates = []
        for status in ("all", "trashed"):
            before = None
            while True:
                query = {"status": status, "limit": 50}
                if before is not None:
                    query["before"] = before
                page = api.request(f"{conversations_path(world)}?{urlencode(query)}")
                if (page["schema"] != "dmb_conversation_library_v1"
                        or page["world_id"] != world or page["status"] != status):
                    raise CleanupError("Conversation listing does not match the requested World and status.")
                items = page["items"]
                for row in items:
                    target = conversation_id(row["conversation_id"])
                    check_summary(row, world, target)
                    if target in seen:
                        raise CleanupError(f"Conversation listing changed while scanning {world}. Run inventory again.")
                    seen.add(target)
                    if row["title"].startswith("[TEST]"):
                        candidates.append({
                            "conversation_id": target, "title": row["title"], "status": row["status"],
                        })
                before = page["next_before"]
                if before is None:
                    break
                if not items or before != items[-1]["conversation_id"]:
                    raise CleanupError("Conversation listing cursor does not match the last item.")
        results.append({"world_id": world, "total": len(seen), "test_title_candidate_count": len(candidates),
                        "test_title_candidates": candidates})
    return {"total": sum(row["total"] for row in results),
            "test_title_candidate_count": sum(row["test_title_candidate_count"] for row in results),
            "worlds": results}


def cleanup(api, world, targets, *, apply, report):
    path = conversations_path(world)
    snapshot = api.request(f"{path}/active/messages?limit=1")
    revision = snapshot["pointer_revision"]
    active = snapshot["active_conversation_id"]
    if (snapshot["schema"] != "dmb_active_conversation_messages_v4" or snapshot["world_id"] != world
            or type(revision) is not int or revision < 0):
        raise CleanupError("Active pointer does not match the requested World.")
    if active is not None:
        conversation_id(active)

    for target in targets:
        name_path = f"{path}/{target}/name"
        row = api.request(name_path, allow_missing=True)
        if row is None:
            report({"world_id": world, "conversation_id": target, "result": "already_absent"})
            continue
        check_summary(row, world, target)
        if not apply:
            report({"world_id": world, "conversation_id": target, "result": "would_delete", "title": row["title"]})
            continue

        command = {
            "world_id": world,
            "conversation_id": target,
            "command_id": str(uuid4()),
            "expected_pointer_revision": revision,
            "expected_active_conversation_id": active,
        }
        report({"world_id": world, "conversation_id": target, "result": "submitted",
                "command_id": command["command_id"]})
        receipt = api.request(f"{path}/{target}/delete", command=command)
        next_active = None if active == target else active
        if (receipt["command_kind"] != "delete" or receipt["world_id"] != world
                or receipt["conversation_id"] != target or receipt["command_id"] != command["command_id"]
                or type(receipt["pointer_revision"]) is not int or receipt["pointer_revision"] != revision + 1
                or receipt["active_conversation_id"] != next_active):
            raise CleanupError("Deletion receipt did not match the requested conversation and pointer.")
        if api.request(name_path, allow_missing=True) is not None:
            raise CleanupError(f"Conversation {target} remained visible after deletion.")
        report({"world_id": world, "conversation_id": target, "result": "verified_absent"})
        revision, active = receipt["pointer_revision"], next_active


def emit(value):
    print(json.dumps(value), flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="action", required=True)
    scan = commands.add_parser("inventory", help="Read-only scan of owned Worlds")
    scan.add_argument("--world", action="append", default=[])
    delete = commands.add_parser("cleanup", help="Preview or erase exact IDs from a run manifest")
    delete.add_argument("manifest", type=Path)
    delete.add_argument("--apply", action="store_true", help="Permanently delete the exact manifest IDs")
    args = parser.parse_args(argv)
    try:
        api = HostedBuddy(os.environ.get("BUDDY_SESSION_COOKIE"))
        try:
            if args.action == "inventory":
                emit(inventory(api, [world_id(world) for world in args.world]))
            else:
                world, targets = manifest(json.loads(args.manifest.read_text(encoding="utf-8")))
                cleanup(api, world, targets, apply=args.apply, report=emit)
        finally:
            api.connection.close()
    except (CleanupError, OSError, ValueError, KeyError, TypeError) as exc:
        # API payloads and request credentials are never echoed.
        detail = str(exc) if isinstance(exc, CleanupError) else type(exc).__name__
        print(f"Cleanup stopped: {detail}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
