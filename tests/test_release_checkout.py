"""Exercise the publisher's actual history decision at a shallow boundary."""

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
