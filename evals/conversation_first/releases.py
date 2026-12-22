"""Build private, deterministic evaluator children of pinned Buddy releases."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
import re
import subprocess


def git(root, *args, **kwargs):
    # Git hooks and wrappers may redirect even a command with an explicit cwd.
    env = kwargs.pop("env", os.environ)
    clean = {
        k: v
        for k, v in env.items()
        if not k.startswith("GIT_") or k.startswith(("GIT_AUTHOR_", "GIT_COMMITTER_"))
    }
    return subprocess.check_output(
        ["git", *args], cwd=root, env=clean, text=True, **kwargs
    ).strip()


def revision(root, pin):
    if (
        not re.fullmatch("[a-f0-9]{40}", pin)
        or git(root, "cat-file", "-t", pin) != "commit"
    ):
        raise ValueError("Expected full release commit")
    return pin


def overlay(
    root: Path,
    output: Path,
    release: str,
    candidate: str,
    harness: str,
    *,
    supplemental=False,
):
    """Do not execute a product, install dependencies or inherit a dirty index."""
    for pin in (release, candidate, harness):
        revision(root, pin)
    if supplemental and release != candidate:
        raise ValueError("Supplemental runs require the candidate")
    if git(root, "merge-base", release, candidate) != release:
        raise ValueError("Releases must be ordered ancestors")
    output.mkdir(mode=0o700)
    git(
        root,
        "clone",
        "--quiet",
        "--shared",
        "--no-checkout",
        str(root.resolve()),
        str(output.resolve()),
    )
    git(output, "read-tree", release)
    # Keep non-suite documentation from the release, just as the paired gate does.
    if release != candidate:
        changed = git(
            output,
            "diff",
            "--name-only",
            "--no-renames",
            "-z",
            release,
            candidate,
            "--",
            "evals",
        )
        paths = [p for p in changed.split("\0") if p and not p.endswith(".md")]
        if paths:
            git(
                output,
                "--literal-pathspecs",
                "restore",
                "--source=" + candidate,
                "--staged",
                "--",
                *paths,
            )
    suite = ["evals/think_with_me"]
    if not supplemental:
        suite.append(":(glob)evals/twm*")
    git(output, "restore", "--source=" + harness, "--staged", "--", *suite)
    tree = git(output, "write-tree")
    env = os.environ.copy()
    for role in ("AUTHOR", "COMMITTER"):
        env.update(
            {
                f"GIT_{role}_NAME": "Buddy benchmark",
                f"GIT_{role}_EMAIL": "benchmark@localhost",
                f"GIT_{role}_DATE": "2000-01-01T00:00:00Z",
            }
        )
    child = git(
        output,
        "-c",
        "commit.gpgSign=false",
        "commit-tree",
        tree,
        "-p",
        release,
        "-m",
        "Private conversation evaluator",
        env=env,
    )
    git(output, "checkout", "--quiet", "--detach", child)
    git(output, "checkout-index", "--all")
    if git(output, "status", "--porcelain") or git(
        output, "diff", "--name-only", release, child, "--", ".", ":(exclude)evals"
    ):
        raise ValueError("Evaluator changed product files")
    return child


def prepare(root: Path, lab: Path, baseline: str, candidate: str, harness: str):
    if baseline == candidate:
        raise ValueError("Expected distinct releases")
    lab.mkdir(mode=0o700)
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = {
            arm: pool.submit(
                overlay,
                root,
                lab / (arm + "-src"),
                release,
                candidate,
                harness,
                supplemental=arm == "supplemental",
            )
            for arm, release in (
                ("control", baseline),
                ("candidate", candidate),
                ("supplemental", candidate),
            )
        }
        return {arm: job.result() for arm, job in jobs.items()}
