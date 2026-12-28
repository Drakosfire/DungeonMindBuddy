#!/usr/bin/env python3
"""Verify the source lineage of guest releases."""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

SHA = re.compile(r"[0-9a-f]{40}\Z")
BRANCH = re.compile(r"codex/[a-z0-9][a-z0-9._/-]{0,180}\Z")


def validate_pr(record: dict[str, Any], *, revision: str, branch: str) -> None:
    base = record.get("base")
    if (record.get("merged") is not True or record.get("merge_commit_sha") != revision
            or not isinstance(base, dict) or base.get("ref") != branch):
        raise ValueError("PR is not merged at the requested revision into the configured serving branch")


def validate_serving_parent(*, revision: str, parent: str) -> None:
    """Require the live source to be the first parent or an identical ancestor.

    A serving branch merge can have the deployed source as its second parent
    while retaining exactly that source tree. The immutable rollback image is
    still checked against the supplied parent by the staging helper.
    """
    first_parent = subprocess.check_output(
        ["git", "rev-parse", f"{revision}^1"], text=True,
    ).strip()
    if first_parent == parent:
        return
    try:
        subprocess.run(["git", "merge-base", "--is-ancestor", parent, first_parent],
                       check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        expected_tree = subprocess.check_output(
            ["git", "rev-parse", f"{parent}^{{tree}}"], text=True,
        ).strip()
        first_parent_tree = subprocess.check_output(
            ["git", "rev-parse", f"{first_parent}^{{tree}}"], text=True,
        ).strip()
    except subprocess.CalledProcessError as exc:
        raise ValueError("serving parent is not an ancestor of the candidate base") from exc
    if expected_tree != first_parent_tree:
        raise ValueError("candidate base differs from the currently serving source tree")


def fetch_serving_ref(branch: str) -> str:
    if not BRANCH.fullmatch(branch) or '..' in branch or branch.endswith(('/', '.', '.lock')):
        raise ValueError("a configured codex serving branch is required")
    ref = f"refs/remotes/origin/{branch}"
    if not os.environ.get("GH_TOKEN"):
        raise ValueError("GitHub token unavailable for serving-source verification")
    fetch = ["git", "fetch", "--no-tags"]
    shallow = subprocess.check_output(["git", "rev-parse", "--is-shallow-repository"], text=True).strip()
    if shallow == "true":
        # A shared shallow boundary can hide a valid serving predecessor.
        fetch.append("--unshallow")
    with tempfile.TemporaryDirectory(prefix="buddy-serving-fetch-") as directory:
        askpass = Path(directory) / "askpass"
        askpass.write_text('#!/bin/sh\ncase "$1" in *Username*) printf "%s\\n" x-access-token ;; *) printf "%s\\n" "$GH_TOKEN" ;; esac\n')
        askpass.chmod(0o700)
        env = {**os.environ, "GIT_ASKPASS": str(askpass), "GIT_TERMINAL_PROMPT": "0"}
        subprocess.run([*fetch, "origin", f"+refs/heads/{branch}:{ref}"], check=True, env=env)
    return ref


def validate_main_successor(*, revision: str, parent: str) -> None:
    """Require main to preserve every serving overlay change outside documentation."""
    bases = subprocess.check_output(["git", "merge-base", "--all", parent, revision], text=True).splitlines()
    first_parents = subprocess.check_output(["git", "rev-list", "--first-parent", revision], text=True).splitlines()
    if len(bases) != 1 or bases[0] not in first_parents:
        raise ValueError("serving source does not share a unique first-parent main ancestor")
    base = bases[0]
    if base == revision:
        raise ValueError("candidate cannot precede the live serving source")
    if base == parent:
        return
    overlay_paths = _changed_paths(base, parent)
    runtime_paths = {path for path in overlay_paths
                     if not (path.startswith(b"Docs/") and path.endswith(b".md"))}
    if runtime_paths and runtime_paths & _changed_paths(parent, revision):
        raise ValueError("main candidate differs from changes in the serving overlay outside Markdown documentation")


def _changed_paths(old: str, new: str) -> set[bytes]:
    changed = subprocess.check_output(["git", "diff", "--no-renames", "--name-only", "-z", old, new])
    return set(changed.split(b"\0")) - {b""}


def verify_main(*, revision: str, parent: str, branch: str) -> None:
    if not SHA.fullmatch(revision) or not SHA.fullmatch(parent) or revision == parent:
        raise ValueError("exact, distinct candidate and serving-parent revisions are required")
    if subprocess.run(["git", "cat-file", "-e", f"{parent}^{{commit}}"], capture_output=True).returncode != 0:
        ref = fetch_serving_ref(branch)
        subprocess.run(["git", "merge-base", "--is-ancestor", parent, ref], check=True)
    validate_main_successor(revision=revision, parent=parent)


def verify(*, revision: str, parent: str, pr: str, branch: str, repository: str) -> None:
    if not SHA.fullmatch(revision) or not SHA.fullmatch(parent) or revision == parent:
        raise ValueError("exact, distinct candidate and serving-parent revisions are required")
    prs = pr.split(",")
    if any(not re.fullmatch(r"[1-9][0-9]{0,9}", number) for number in prs):
        raise ValueError("a comma-separated sequence of numeric merged serving PRs is required")
    if len(set(prs)) != len(prs):
        raise ValueError("serving PRs must be distinct")
    if not BRANCH.fullmatch(branch) or '..' in branch or branch.endswith(('/', '.', '.lock')):
        raise ValueError("a configured codex serving branch is required")
    if repository.lower() != "drakosfire/dungeonmindbuddy":
        raise ValueError("unexpected repository")
    merges = []
    for number in prs:
        record = json.loads(subprocess.check_output(
            ["gh", "api", f"repos/{repository}/pulls/{number}"], text=True,
        ))
        merge = record.get("merge_commit_sha")
        if not isinstance(merge, str) or not SHA.fullmatch(merge):
            raise ValueError("serving PR is missing its exact merge revision")
        validate_pr(record, revision=merge, branch=branch)
        merges.append(merge)
    if merges[-1] != revision:
        raise ValueError("last serving PR does not match the candidate revision")
    ref = fetch_serving_ref(branch)
    actual = subprocess.check_output(["git", "rev-parse", ref], text=True).strip()
    if actual != revision:
        raise ValueError("candidate must be the configured serving branch tip")
    for merge in merges:
        validate_serving_parent(revision=merge, parent=parent)
        parent = merge


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--revision", required=True)
    parser.add_argument("--parent", required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--pr")
    source.add_argument("--main", action="store_true")
    args = parser.parse_args()
    try:
        branch = os.environ.get("BUDDY_SERVING_RELEASE_BRANCH", "")
        if args.main:
            verify_main(revision=args.revision, parent=args.parent, branch=branch)
        else:
            verify(revision=args.revision, parent=args.parent, pr=args.pr, branch=branch,
                   repository=os.environ.get("GITHUB_REPOSITORY", ""))
    except (ValueError, OSError, subprocess.CalledProcessError, json.JSONDecodeError) as exc:
        print(f"Serving release rejected: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
