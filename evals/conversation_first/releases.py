"""Build private, deterministic evaluator children of pinned Buddy releases."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
import re
import subprocess
import tempfile


def git(root, *args, **kwargs):
    # Git hooks and wrappers may redirect even a command with an explicit cwd.
    env = kwargs.pop("env", os.environ)
    clean = {
        k: v
        for k, v in env.items()
        if not k.startswith("GIT_") or k.startswith(("GIT_AUTHOR_", "GIT_COMMITTER_"))
    }
    kwargs.setdefault("stdout", subprocess.PIPE)
    result = subprocess.run(
        ["git", *args], cwd=root, env=clean, text=True, check=True, **kwargs
    )
    return result.stdout.strip() if result.stdout is not None else None


def revision(root, pin):
    if (
        not re.fullmatch("[a-f0-9]{40}", pin)
        or git(root, "cat-file", "-t", pin) != "commit"
    ):
        raise ValueError("Expected full release commit")
    return pin


def compact(root, target, baseline, candidate, harness, reference):
    """Materialize only the snapshots and ancestry used by release admission."""
    pins = {revision(root, p) for p in (baseline, candidate, harness, reference)}
    if git(root, "merge-base", baseline, candidate) != baseline:
        raise ValueError("Releases must be ordered ancestors")
    target.mkdir(mode=0o700)
    git(target, "init", "--quiet")
    objects = set(
        git(
            root,
            "rev-list",
            "--objects",
            "--no-object-names",
            "--no-walk",
            *sorted(pins),
        ).splitlines()
    )
    # Include intervening commit headers for the gate's independent merge-base.
    history = git(
        root, "rev-list", "--boundary", baseline + ".." + candidate
    ).splitlines()
    boundary = {r[1:] for r in history if r.startswith("-")}
    lineage = {r for r in history if not r.startswith("-")}
    objects.update(boundary)
    objects.update(lineage)
    # Git writes the pack only inside the new, private lab. Avoid updating
    # shared pack indexes or moving files from a different filesystem.
    with tempfile.TemporaryFile(dir=target) as stream:
        git(
            root,
            "pack-objects",
            "--quiet",
            "--window=0",
            "--stdout",
            stdout=stream,
            input="\n".join(sorted(objects)) + "\n",
        )
        stream.seek(0)
        git(target, "index-pack", "--stdin", stdin=stream)
    (target / ".git/shallow").write_text(
        "\n".join(sorted((pins - lineage) | boundary)) + "\n"
    )
    return target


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
    git(output, "init", "--quiet")
    local = output / ".git"
    (local / "objects/info/alternates").write_text(
        str(root.resolve() / ".git/objects") + "\n"
    )
    (local / "shallow").write_bytes((root / ".git/shallow").read_bytes())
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
    if candidate in ("75936e3f0a1ec73c8379949af6516ddfd88786b2", "7dad6cd9908a74f17cd3e6f944fd59f18af53ca7"):
        # The deployed workflow only parsed controller decisions. Native World
        # snapshots must use the same reader in capture and report replay.
        suite.append("evals/buddy_benchmark/workflow.py")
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


def prepare(
    root: Path,
    lab: Path,
    baseline: str,
    candidate: str,
    harness: str,
    *,
    reference=None,
):
    if baseline == candidate:
        raise ValueError("Expected distinct releases")
    lab.mkdir(mode=0o700)
    if any(ch in str(lab.resolve()) for ch in "\r\n"):
        raise ValueError("Invalid lab path")
    root = compact(
        root,
        lab / "snapshots",
        baseline,
        candidate,
        harness,
        baseline if reference is None else reference,
    )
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
