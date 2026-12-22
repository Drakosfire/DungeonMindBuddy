"""Capture reproducible developer-readiness inventory from an exact Git tree."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
LOCKFILE_NAMES = {"uv.lock", "package-lock.json", "pnpm-lock.yaml", "yarn.lock"}


def git(repo: Path, *args: str) -> bytes:
    return subprocess.check_output(["git", "--no-replace-objects", "-C", str(repo), *args])


def snapshot(repo: Path, revision: str) -> dict:
    commit = git(repo, "rev-parse", "--verify", "--end-of-options", f"{revision}^{{commit}}")
    commit_id = commit.decode("ascii").strip()
    tree = git(repo, "ls-tree", "-r", "-z", commit_id)
    blobs: dict[str, str] = {}
    for entry in tree.split(b"\0"):
        if not entry:
            continue
        header, path = entry.split(b"\t", 1)
        _, kind, object_id = header.split()
        if kind == b"blob":
            blobs[path.decode("utf-8", errors="surrogateescape")] = object_id.decode("ascii")

    policy_id = blobs.get("AGENTS.md")
    policy = None
    if policy_id is not None:
        policy_bytes = git(repo, "cat-file", "blob", policy_id)
        policy = {
            "blob": policy_id,
            "bytes": len(policy_bytes),
            "lines": len(policy_bytes.splitlines()),
        }

    return {
        "schema": "dmb_developer_readiness_inventory_v1",
        "revision": commit_id,
        "tree": git(repo, "rev-parse", f"{commit_id}^{{tree}}").decode("ascii").strip(),
        "counts": {
            "tracked_files": len(blobs),
            "markdown_documents": sum(path.endswith(".md") for path in blobs),
            "top_level_handoffs": sum(
                path.startswith("Docs/Plans/")
                and path.count("/") == 2
                and "HANDOFF" in path.rsplit("/", 1)[1]
                and path.endswith(".md")
                for path in blobs
            ),
            "archived_plan_files": sum(path.startswith("Docs/Plans/archive/") for path in blobs),
            "cursor_files": sum(path.startswith(".cursor/") for path in blobs),
            "cursor_rules": sum(
                path.startswith(".cursor/rules/") and path.endswith(".mdc") for path in blobs
            ),
        },
        "root_agent_policy": policy,
        "lockfiles": {
            path: blob for path, blob in blobs.items() if path.rsplit("/", 1)[-1] in LOCKFILE_NAMES
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision", nargs="?", default="HEAD")
    parser.add_argument("--repo", type=Path, default=ROOT, help="Buddy Git checkout")
    args = parser.parse_args()
    try:
        result = snapshot(args.repo, args.revision)
    except subprocess.CalledProcessError as exc:
        parser.exit(exc.returncode, f"Could not inventory {args.revision!r} in {args.repo}\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
