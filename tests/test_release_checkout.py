"""Exercise the publisher's actual history decision at a shallow boundary."""

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

import yaml


def test_release_history_coverage(tmp_path):
    workflow = Path(".github/workflows/publish-buddy-image.yml")
    jobs = yaml.safe_load(workflow.read_text())["jobs"]
    steps = next(job["steps"] for job in jobs.values() if "steps" in job)
    index = next(i for i, step in enumerate(steps) if step.get("id") == "history")
    recent, decision, fallback = steps[index - 1:index + 2]
    assert recent["with"]["fetch-depth"] == 32
    assert fallback["with"] == {**recent["with"], "fetch-depth": 0}
    assert decision.get("if") == "inputs.serving_pr == ''"
    assert fallback["if"] == "inputs.serving_pr == '' && steps.history.outputs.full != 'false'"

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path, text=True).strip()

    git("init", "-q", "-b", "main", "source")
    for title in ("old", "boundary", "candidate", "tip"):
        git("-C", "source", "-c", "user.name=Test", "-c", "user.email=test@example.org",
            "commit", "--allow-empty", "-qm", title)
    tip, candidate, boundary, old = git("-C", "source", "rev-list", "HEAD").splitlines()
    git("clone", "-q", "--depth=3", (tmp_path / "source").as_uri(), "recent")

    def history(revision, parent=""):
        output = tmp_path / "outputs"
        output.write_text("")
        subprocess.run(
            [sys.executable, "-c", decision["run"]], cwd=tmp_path / "recent", check=True,
            env=dict(os.environ, GITHUB_OUTPUT=str(output), REVISION=revision,
                     SERVING_PARENT=parent),
        )
        return output.read_text().strip()

    assert history(candidate, boundary) == "full=false"
    assert history(tip) == "full=false"
    assert history(candidate, old) == "full=true"
    assert history(old) == "full=true"
    assert history(candidate, tip) == "full=true"


def test_targeted_serving_fetch_exposes_a_predecessor_beyond_the_shallow_boundary(tmp_path, monkeypatch):
    script = Path("scripts/verify_buddy_serving_release.py").resolve()
    spec = importlib.util.spec_from_file_location("verify_buddy_serving_release", script)
    verifier = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(verifier)

    source = tmp_path / "source"
    runner = tmp_path / "runner"
    git_output = subprocess.check_output

    def git(path, *args):
        return git_output(
            ["git", "-c", "user.name=Test", "-c", "user.email=test@example.org", *args],
            cwd=path, text=True,
        ).strip()

    git(tmp_path, "init", "-q", "-b", "main", str(source))
    for title in ("deployed", "identical serving base", "new main tip"):
        git(source, "commit", "--allow-empty", "-qm", title)
    _, boundary, deployed = git(source, "rev-list", "HEAD").splitlines()
    branch = "codex/serving-release"
    git(source, "switch", "-q", "-c", branch, boundary)
    (source / "release.txt").write_text("candidate")
    git(source, "add", "release.txt")
    git(source, "commit", "-qm", "serving candidate")
    candidate = git(source, "rev-parse", "HEAD")
    git(source, "branch", "unrelated")
    git(source, "tag", "unrelated")
    git(tmp_path, "clone", "-q", "--depth=2", "--single-branch", "--no-tags", "--branch", "main", source.as_uri(), str(runner))
    assert git(runner, "rev-parse", "--is-shallow-repository") == "true"

    def output(command, **kwargs):
        if command == ["gh", "api", "repos/Drakosfire/DungeonMindBuddy/pulls/123"]:
            return json.dumps({"merged": True, "merge_commit_sha": candidate, "base": {"ref": branch}})
        return git_output(command, **kwargs)

    monkeypatch.chdir(runner)
    monkeypatch.setenv("GH_TOKEN", "unused-local-fixture")
    monkeypatch.setattr(verifier.subprocess, "check_output", output)
    verifier.verify(revision=candidate, parent=deployed, pr="123", branch=branch, repository="Drakosfire/DungeonMindBuddy")
    assert git(runner, "rev-parse", "refs/remotes/origin/" + branch) == candidate
    assert set(git(runner, "for-each-ref", "--format=%(refname:short)", "refs/remotes", "refs/tags").splitlines()) == {
        "origin/main", "origin/" + branch,
    }
