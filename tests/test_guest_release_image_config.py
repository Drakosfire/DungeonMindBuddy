"""Release helper must bind guest build settings to the image it returns."""
import hashlib
import os
from pathlib import Path
import subprocess

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/prepare_buddy_release_image.sh"
SHA = "a" * 40
IMAGE = "sha256:" + "b" * 64


@pytest.fixture
def fake_tools(tmp_path):
    bindir = tmp_path / "bin"
    bindir.mkdir()
    (bindir / "git").write_text(f'''#!/bin/sh
case "$1" in
  rev-parse) echo {SHA} ;;
  status) : ;;
esac
''')
    (bindir / "docker").write_text('''#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
with open(os.environ["DOCKER_CALLS"], "a") as f:
    f.write(json.dumps(args) + "\\n")
if args[:2] == ["image", "ls"]:
    print(os.environ.get("FAKE_EXISTING", ""))
elif args[:2] == ["image", "inspect"]:
    fmt = args[3]
    if fmt == "{{.Id}}": print(os.environ["FAKE_IMAGE"])
    elif "revision" in fmt: print(os.environ["FAKE_REVISION"])
    else: print(os.environ.get("FAKE_CONFIG", "<no value>"))
''')
    for path in bindir.iterdir():
        path.chmod(0o755)
    return bindir, tmp_path / "calls"


def run_helper(fake_tools, **values):
    bindir, calls = fake_tools
    env = os.environ.copy()
    for key in ("VITE_HOSTED_GUEST_BUILD", "VITE_HOSTED_GUEST_GRAPH", "VITE_GUEST_RELEASE_REVIEW", "VITE_GUEST_RELEASE_PAGE", "VITE_GUEST_HOME_PUBLIC_ID"):
        env.pop(key, None)
    env.update(PATH=f"{bindir}:{env['PATH']}", DOCKER_CALLS=str(calls),
               FAKE_IMAGE=IMAGE, FAKE_REVISION=SHA, **values)
    result = subprocess.run(["bash", str(SCRIPT), SHA], env=env, text=True, capture_output=True)
    import json
    return result, [json.loads(line) for line in calls.read_text().splitlines()] if calls.exists() else []


def test_default_build_preserves_legacy_tag(fake_tools):
    result, calls = run_helper(fake_tools, FAKE_CONFIG="review=0;page=0;home=")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == IMAGE
    build = next(c for c in calls if c[0] == "build")
    assert "dungeonmindbuddy:" + SHA in build
    assert "VITE_GUEST_RELEASE_REVIEW=0" in build
    assert "VITE_GUEST_RELEASE_PAGE=0" in build


def test_configured_build_is_separately_identified(fake_tools):
    config = "review=1;page=0;home="
    result, calls = run_helper(fake_tools, VITE_GUEST_RELEASE_REVIEW="1", FAKE_CONFIG=config)
    assert result.returncode == 0, result.stderr
    build = next(c for c in calls if c[0] == "build")
    assert "dungeonmindbuddy:" + SHA + "-guest-" + hashlib.sha256(config.encode()).hexdigest()[:16] in build
    assert "VITE_GUEST_RELEASE_REVIEW=1" in build
    assert "org.dungeonmindbuddy.guest-build=" + config in build


def test_mismatched_config_is_rejected_even_with_matching_source(fake_tools):
    result, _ = run_helper(fake_tools, VITE_GUEST_RELEASE_REVIEW="1", FAKE_CONFIG="review=0;page=0;home=")
    assert result.returncode == 1
    assert "configuration does not match" in result.stderr


def test_matching_existing_configured_image_is_reused(fake_tools):
    config = "review=1;page=1;home=12345678-1234-1234-1234-123456789abc"
    tag = "dungeonmindbuddy:" + SHA + "-guest-" + hashlib.sha256(config.encode()).hexdigest()[:16]
    result, calls = run_helper(
        fake_tools, VITE_GUEST_RELEASE_REVIEW="1", VITE_GUEST_RELEASE_PAGE="1",
        VITE_GUEST_HOME_PUBLIC_ID="12345678-1234-1234-1234-123456789abc",
        FAKE_CONFIG=config, FAKE_EXISTING=tag,
    )
    assert result.returncode == 0, result.stderr
    assert not any(c[0] == "build" for c in calls)


def test_default_tag_rejects_a_labeled_configured_image(fake_tools):
    result, _ = run_helper(fake_tools, FAKE_CONFIG="review=1;page=0;home=")
    assert result.returncode == 1
    assert "configuration does not match" in result.stderr


def test_unlabelled_image_is_not_accepted(fake_tools):
    result, _ = run_helper(fake_tools)
    assert result.returncode == 1
    assert "configuration does not match" in result.stderr


@pytest.mark.parametrize("values", [
    {"VITE_GUEST_RELEASE_REVIEW": "true"},
    {"VITE_GUEST_RELEASE_PAGE": "1", "VITE_GUEST_HOME_PUBLIC_ID": "NOT-A-UUID"},
    {"VITE_GUEST_HOME_PUBLIC_ID": "12345678-1234-1234-1234-123456789abc"},
])
def test_invalid_configuration_does_not_invoke_docker(fake_tools, values):
    result, calls = run_helper(fake_tools, **values)
    assert result.returncode == 2
    assert calls == []


def test_guest_graph_build_has_distinct_configuration_and_tag(fake_tools):
    config = "review=0;page=0;home=;graph=1"
    result, calls = run_helper(fake_tools, VITE_HOSTED_GUEST_GRAPH="1", FAKE_CONFIG=config)
    assert result.returncode == 0, result.stderr
    build = next(c for c in calls if c[0] == "build")
    assert "VITE_HOSTED_GUEST_GRAPH=1" in build
    assert "dungeonmindbuddy:" + SHA + "-guest-" + hashlib.sha256(config.encode()).hexdigest()[:16] in build
    assert "org.dungeonmindbuddy.guest-build=" + config in build


def test_invalid_guest_graph_flag_does_not_invoke_docker(fake_tools):
    result, calls = run_helper(fake_tools, VITE_HOSTED_GUEST_GRAPH="true")
    assert result.returncode == 2
    assert calls == []


def test_publisher_keeps_graph_builds_distinct_and_default_off():
    workflow = (SCRIPT.parents[1] / ".github/workflows/publish-buddy-image.yml").read_text()
    dockerfile = (SCRIPT.parents[1] / "Dockerfile.production").read_text()
    assert "ARG VITE_HOSTED_GUEST_GRAPH=0" in dockerfile
    install, compile_step = dockerfile.split("RUN npm ci --omit=dev", 1)
    assert "ARG VITE_" not in install
    assert "ARG VITE_HOSTED_GUEST_GRAPH=0" in compile_step.split("RUN npm run build", 1)[0]
    assert "hosted_guest_graph:" in workflow
    assert "default: false" in workflow
    assert "VITE_HOSTED_GUEST_GRAPH=\"$GUEST_GRAPH\"" in workflow
    assert 'tag="$REVISION-guest-graph"' in workflow
    assert 'docker image push "$repository:$tag"' in workflow


def test_guest_graph_release_rejects_older_source_and_accepts_complete_contract(tmp_path):
    script = SCRIPT.parent / "verify_guest_graph_release.sh"
    assert subprocess.run(["bash", str(script), str(tmp_path)], capture_output=True).returncode != 0
    files = {
        "Dockerfile.production": "ARG VITE_HOSTED_GUEST_GRAPH=0\n",
        "apps/live-control-ui/src/App.tsx": "VITE_HOSTED_GUEST_GRAPH\n",
        "src/application_state/index_graph/sessions.py": "DMB_HOSTED_GUEST_GRAPH_ENABLED\n",
        "apps/live_control_server/services/hosted_auth.py": "DMB_HOSTED_GUEST_GRAPH_ENABLED\n",
    }
    for name, content in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    assert subprocess.run(["bash", str(script), str(tmp_path)], capture_output=True).returncode == 0
    (tmp_path / "apps/live_control_server/services/hosted_auth.py").write_text("")
    assert subprocess.run(["bash", str(script), str(tmp_path)], capture_output=True).returncode != 0


def test_serving_source_requires_exact_merged_pr_tip_and_parent(monkeypatch):
    import importlib.util
    import json
    script = SCRIPT.parent / "verify_buddy_serving_release.py"
    spec = importlib.util.spec_from_file_location("verify_buddy_serving_release", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    revision, parent, branch = "a" * 40, "b" * 40, "codex/serving-release"
    metadata = {"merged": True, "merge_commit_sha": revision, "base": {"ref": branch}}
    calls = []
    monkeypatch.setenv("GH_TOKEN", "not-a-real-token")
    def output(command, **kwargs):
        calls.append(command)
        if command[0] == "gh":
            return json.dumps(metadata)
        if command[-1].endswith("^1"):
            return parent + "\n"
        if command[-1].endswith("^{tree}"):
            return ("e" if command[-1].startswith(parent) else "f") * 40 + "\n"
        return revision + "\n"
    monkeypatch.setattr(module.subprocess, "check_output", output)
    monkeypatch.setattr(module.subprocess, "run", lambda command, **kwargs: calls.append(command))
    module.verify(revision=revision, parent=parent, pr="4607", branch=branch, repository="Drakosfire/DungeonMindBuddy")
    assert any(command[:2] == ["git", "fetch"] for command in calls)
    for bad in ({**metadata, "merged": False}, {**metadata, "merge_commit_sha": "c" * 40}, {**metadata, "base": {"ref": "codex/other"}}):
        with pytest.raises(ValueError):
            module.validate_pr(bad, revision=revision, branch=branch)
    with pytest.raises(ValueError):
        module.verify(revision=revision, parent=parent, pr="4607", branch="main", repository="Drakosfire/DungeonMindBuddy")
    with pytest.raises(ValueError):
        module.verify(revision=revision, parent=parent, pr="4607", branch=branch, repository="Other/Repo")
    metadata["merged"] = True
    with pytest.raises(ValueError):
        module.verify(revision=revision, parent="c" * 40, pr="4607", branch=branch, repository="Drakosfire/DungeonMindBuddy")
    def old_tip(command, **kwargs):
        if command[0] == "gh":
            return json.dumps(metadata)
        if command[-1].endswith("^1"):
            return parent + "\n"
        return "d" * 40 + "\n"
    monkeypatch.setattr(module.subprocess, "check_output", old_tip)
    with pytest.raises(ValueError):
        module.verify(revision=revision, parent=parent, pr="4607", branch=branch, repository="Drakosfire/DungeonMindBuddy")


def test_serving_parent_requires_ancestor_with_identical_tree(tmp_path):
    import importlib.util

    script = SCRIPT.parent / "verify_buddy_serving_release.py"
    spec = importlib.util.spec_from_file_location("verify_buddy_serving_release_git", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    def git(*args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", *args],
            cwd=tmp_path, text=True, stderr=subprocess.PIPE,
        ).strip()

    git("init", "-q")
    tracked = tmp_path / "source.txt"
    tracked.write_text("deployed\n")
    git("add", "source.txt")
    git("commit", "-q", "-m", "deployed")
    deployed = git("rev-parse", "HEAD")
    tracked.write_text("intermediate\n")
    git("commit", "-qam", "intermediate")
    different_ancestor = git("rev-parse", "HEAD")
    tracked.write_text("deployed\n")
    git("commit", "-qam", "identical serving tree")
    base = git("rev-parse", "HEAD")
    tracked.write_text("candidate\n")
    git("commit", "-qam", "candidate")
    candidate = git("rev-parse", "HEAD")
    unrelated = git("commit-tree", git("rev-parse", f"{deployed}^{{tree}}"), "-m", "unrelated")
    original = os.getcwd()
    try:
        os.chdir(tmp_path)
        module.validate_serving_parent(revision=candidate, parent=base)
        module.validate_serving_parent(revision=candidate, parent=deployed)
        with pytest.raises(ValueError, match="differs"):
            module.validate_serving_parent(revision=candidate, parent=different_ancestor)
        with pytest.raises(ValueError, match="not an ancestor"):
            module.validate_serving_parent(revision=candidate, parent=unrelated)
    finally:
        os.chdir(original)


def test_ordered_serving_prs_cannot_skip_a_changed_tree(tmp_path, monkeypatch):
    import importlib.util
    import json

    spec = importlib.util.spec_from_file_location(
        "verify_buddy_serving_sequence", SCRIPT.parent / "verify_buddy_serving_release.py",
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.chdir(tmp_path)
    git_output = subprocess.check_output

    def git(*args):
        return git_output(
            ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", *args],
            text=True, stderr=subprocess.PIPE,
        ).strip()

    git("init", "-q")
    source = tmp_path / "source.txt"
    commits = []
    for stage in ("live", "first release", "second release"):
        source.write_text(stage + "\n")
        git("add", "source.txt")
        git("commit", "-q", "-m", stage)
        commits.append(git("rev-parse", "HEAD"))

    parent, intermediate, revision = commits
    branch = "codex/serving-release"
    records = {
        "4607": {"merged": True, "merge_commit_sha": intermediate, "base": {"ref": branch}},
        "4608": {"merged": True, "merge_commit_sha": revision, "base": {"ref": branch}},
    }

    def output(command, **kwargs):
        if command[:2] == ["gh", "api"]:
            return json.dumps(records[command[-1].rsplit("/", 1)[-1]])
        return git_output(command, **kwargs)

    monkeypatch.setattr(module.subprocess, "check_output", output)
    monkeypatch.setattr(module, "fetch_serving_ref", lambda _: "HEAD")
    options = dict(
        parent=parent, revision=revision, branch=branch, repository="Drakosfire/DungeonMindBuddy",
    )
    module.verify(pr="4607,4608", **options)
    for prs, error in (("4608", "differs"), ("4608,4607", "last serving PR"),
                       ("4607,4607,4608", "distinct")):
        with pytest.raises(ValueError, match=error):
            module.verify(pr=prs, **options)
    records["4607"]["base"]["ref"] = "codex/another-branch"
    with pytest.raises(ValueError, match="configured serving branch"):
        module.verify(pr="4607,4608", **options)


def test_main_successor_preserves_serving_overlay_outside_docs(tmp_path, monkeypatch):
    import importlib.util

    spec = importlib.util.spec_from_file_location("verify_buddy_main", SCRIPT.parent / "verify_buddy_serving_release.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    def git(*args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", *args],
            cwd=tmp_path, text=True, stderr=subprocess.PIPE,
        ).strip()

    def commit(path, content):
        file = tmp_path / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(content)
        git("add", path)
        git("commit", "-qm", path)
        return git("rev-parse", "HEAD")

    git("init", "-q")
    base = commit("src/app.py", "base\n")
    candidate = commit("src/app.py", "main successor\n")
    git("checkout", "-q", "--detach", base)
    overlay = commit("Docs/Runbooks/RUNBOOK-buddy-production-deployment.md", "serving note\n")
    monkeypatch.chdir(tmp_path)
    module.verify_main(revision=candidate, parent=base, branch="")
    module.verify_main(revision=candidate, parent=overlay, branch="")
    runtime = commit("src/app.py", "serving runtime change\n")
    with pytest.raises(ValueError, match="outside Markdown"):
        module.verify_main(revision=candidate, parent=runtime, branch="")
    git("checkout", "-q", "--detach", candidate)
    commit("src/app.py", "serving runtime change\n")
    carried_forward = commit("src/retrieval.py", "next retrieval change\n")
    module.verify_main(revision=carried_forward, parent=runtime, branch="")
    git("checkout", "-q", "--detach", base)
    runtime_only = commit("src/app.py", "runtime only\n")
    with pytest.raises(ValueError, match="outside Markdown"):
        module.verify_main(revision=candidate, parent=runtime_only, branch="")
    with pytest.raises(ValueError, match="cannot precede"):
        module.verify_main(revision=base, parent=candidate, branch="")
    with pytest.raises(ValueError, match="exact, distinct"):
        module.verify_main(revision=candidate, parent="main", branch="")

    # A deletion must remain deleted; restoring it loses the serving overlay.
    git("checkout", "-q", "--detach", base)
    git("rm", "-q", "src/app.py")
    git("commit", "-qm", "serving deletion")
    deleted = git("rev-parse", "HEAD")
    git("checkout", "-q", "--detach", candidate)
    git("rm", "-q", "src/app.py")
    git("commit", "-qm", "retain deletion")
    deletion_retained = git("rev-parse", "HEAD")
    module.verify_main(revision=deletion_retained, parent=deleted, branch="")
    with pytest.raises(ValueError, match="outside Markdown"):
        module.verify_main(revision=candidate, parent=deleted, branch="")

    # Compare both paths of a rename, including its destination.
    git("checkout", "-q", "--detach", base)
    git("mv", "src/app.py", "src/renamed.py")
    git("commit", "-qm", "serving rename")
    renamed = git("rev-parse", "HEAD")
    git("checkout", "-q", "--detach", base)
    git("mv", "src/app.py", "src/renamed.py")
    git("commit", "-qm", "retain rename")
    same_rename = commit("src/next.py", "next\n")
    module.verify_main(revision=same_rename, parent=renamed, branch="")
    git("checkout", "-q", "--detach", base)
    git("mv", "src/app.py", "src/other.py")
    git("commit", "-qm", "different rename")
    with pytest.raises(ValueError, match="outside Markdown"):
        module.verify_main(revision=git("rev-parse", "HEAD"), parent=renamed, branch="")

    # Mode and type changes count even when the path and content are unchanged.
    git("checkout", "-q", "--detach", base)
    (tmp_path / "src/app.py").chmod(0o755)
    git("add", "src/app.py")
    git("commit", "-qm", "serving executable")
    executable = git("rev-parse", "HEAD")
    git("checkout", "-q", "--detach", candidate)
    commit("src/app.py", "base\n")
    (tmp_path / "src/app.py").chmod(0o755)
    git("add", "src/app.py")
    git("commit", "-qm", "retain executable")
    module.verify_main(revision=git("rev-parse", "HEAD"), parent=executable, branch="")
    with pytest.raises(ValueError, match="outside Markdown"):
        module.verify_main(revision=candidate, parent=executable, branch="")
    git("checkout", "-q", "--detach", base)
    (tmp_path / "src/app.py").unlink()
    (tmp_path / "src/app.py").symlink_to("target")
    git("add", "src/app.py")
    git("commit", "-qm", "serving symlink")
    symlink = git("rev-parse", "HEAD")
    with pytest.raises(ValueError, match="outside Markdown"):
        module.verify_main(revision=candidate, parent=symlink, branch="")
    git("checkout", "-q", "--detach", base)
    (tmp_path / "src/app.py").unlink()
    (tmp_path / "src/app.py").symlink_to("target")
    git("add", "src/app.py")
    git("commit", "-qm", "retain symlink")
    symlink_retained = commit("src/next.py", "next\n")
    module.verify_main(revision=symlink_retained, parent=symlink, branch="")

    # A common ancestor reached only through a merge's second parent is refused.
    git("checkout", "-q", "--detach", candidate)
    git("merge", "-q", "--no-ff", "-s", "ours", "-m", "merge side", symlink)
    with pytest.raises(ValueError, match="first-parent"):
        module.verify_main(revision=git("rev-parse", "HEAD"), parent=symlink, branch="")


def test_guest_build_flag_is_bound_to_image_config(fake_tools):
    config = "review=0;page=0;home=;graph=1;build=1"
    result, calls = run_helper(fake_tools, VITE_HOSTED_GUEST_GRAPH="1", VITE_HOSTED_GUEST_BUILD="1", FAKE_CONFIG=config)
    assert result.returncode == 0, result.stderr
    build = next(c for c in calls if c[0] == "build")
    assert "VITE_HOSTED_GUEST_BUILD=1" in build
    assert "org.dungeonmindbuddy.guest-build=" + config in build


def test_guest_build_requires_guest_graph(fake_tools):
    result, _ = run_helper(fake_tools, VITE_HOSTED_GUEST_BUILD="1")
    assert result.returncode == 2


def test_publisher_guest_build_is_explicit_and_bound_to_graph():
    workflow = (SCRIPT.parents[1] / ".github/workflows/publish-buddy-image.yml").read_text()
    assert "hosted_guest_build:" in workflow
    assert '[[ "$GUEST_BUILD" == 0 || "$GUEST_BUILD" == 1 ]]' in workflow
    assert '[[ "$GUEST_BUILD" == 0 || "$GUEST_GRAPH" == 1 ]]' in workflow
    assert 'VITE_HOSTED_GUEST_BUILD="$GUEST_BUILD"' in workflow
    assert 'guest_config="$guest_config;build=1"' in workflow
    assert 'tag="$tag-build"' in workflow
    assert '"$PWD" "$GUEST_BUILD" "$GUEST_PLAN"' in workflow


def test_publisher_guest_plan_requires_build_and_serving_parent():
    workflow = (SCRIPT.parents[1] / ".github/workflows/publish-buddy-image.yml").read_text()
    assert "hosted_guest_plan:" in workflow
    assert '[[ "$GUEST_PLAN" == 0 || "$GUEST_BUILD" == 1 ]]' in workflow
    assert '[[ "$GUEST_PLAN" == 0 || -n "$SERVING_PARENT" ]]' in workflow
    assert '[[ "$SERVING_PARENT" =~ ^[0-9a-f]{40}$ && "$SERVING_PARENT" != "$REVISION" ]]' in workflow
    assert 'git rev-list --first-parent HEAD | grep -Fx "$REVISION"' in workflow
    assert 'python3 scripts/verify_buddy_serving_release.py --revision "$REVISION" --parent "$SERVING_PARENT" --main' in workflow
    assert 'python3 scripts/verify_buddy_serving_release.py --revision "$REVISION" --parent "$SERVING_PARENT" --pr "$SERVING_PR"' in workflow
    assert 'VITE_HOSTED_GUEST_PLAN="$GUEST_PLAN"' in workflow
    assert 'guest_config="$guest_config;plan=1"' in workflow


def test_plan_release_verifier_requires_plan_ui_and_server(tmp_path):
    script = SCRIPT.parent / "verify_guest_graph_release.sh"
    files = {
        "Dockerfile.production": "ARG VITE_HOSTED_GUEST_GRAPH=0\nARG VITE_HOSTED_GUEST_BUILD=0\nARG VITE_HOSTED_GUEST_PLAN=0\n",
        "apps/live-control-ui/src/App.tsx": "VITE_HOSTED_GUEST_GRAPH\nVITE_HOSTED_GUEST_BUILD\nVITE_HOSTED_GUEST_PLAN\n",
        "src/application_state/index_graph/sessions.py": "DMB_HOSTED_GUEST_GRAPH_ENABLED\nDMB_HOSTED_GUEST_BUILD_ENABLED\n",
        "apps/live_control_server/services/hosted_auth.py": "DMB_HOSTED_GUEST_GRAPH_ENABLED\nadmit_guest_build_request\n",
        "apps/live_control_server/services/guest_build_access.py": "DMB_HOSTED_GUEST_PLAN_ENABLED\n",
    }
    for name, content in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    assert subprocess.run(["bash", str(script), str(tmp_path), "1", "1"], capture_output=True).returncode == 0
    assert subprocess.run(["bash", str(script), str(tmp_path), "0", "1"], capture_output=True).returncode != 0
    (tmp_path / "apps/live_control_server/services/guest_build_access.py").write_text("# no Plan boundary\n")
    assert subprocess.run(["bash", str(script), str(tmp_path), "1", "1"], capture_output=True).returncode != 0


def test_guest_build_release_requires_both_ui_and_server_boundary(tmp_path):
    script = SCRIPT.parent / "verify_guest_graph_release.sh"
    files = {
        "Dockerfile.production": "ARG VITE_HOSTED_GUEST_GRAPH=0\nARG VITE_HOSTED_GUEST_BUILD=0\n",
        "apps/live-control-ui/src/App.tsx": "VITE_HOSTED_GUEST_GRAPH\nVITE_HOSTED_GUEST_BUILD\n",
        "src/application_state/index_graph/sessions.py": "DMB_HOSTED_GUEST_GRAPH_ENABLED\nDMB_HOSTED_GUEST_BUILD_ENABLED\n",
        "apps/live_control_server/services/hosted_auth.py": "DMB_HOSTED_GUEST_GRAPH_ENABLED\nadmit_guest_build_request\n",
        "apps/live_control_server/services/guest_build_access.py": "# boundary\n",
    }
    for name, content in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    assert subprocess.run(["bash", str(script), str(tmp_path), "1"], capture_output=True).returncode == 0
    (tmp_path / "apps/live_control_server/services/guest_build_access.py").unlink()
    assert subprocess.run(["bash", str(script), str(tmp_path), "1"], capture_output=True).returncode != 0
    assert subprocess.run(["bash", str(script), str(tmp_path), "0"], capture_output=True).returncode == 0
    assert subprocess.run(["bash", str(script), str(tmp_path), "invalid"], capture_output=True).returncode != 0


def test_publisher_binds_guest_play_and_media():
    workflow = (SCRIPT.parents[1] / ".github/workflows/publish-buddy-image.yml").read_text()
    assert '[[ "$GUEST_PLAY" == 0 || "$GUEST_PLAN" == 1 ]]' in workflow
    assert '[[ "$GUEST_MEDIA" == 0 || "$GUEST_BUILD" == 1 ]]' in workflow
    assert '[[ "$GUEST_PLAY" == "$GUEST_MEDIA" ]]' in workflow
    for feature in ("PLAY", "MEDIA"):
        assert f'VITE_HOSTED_GUEST_{feature}="$GUEST_{feature}"' in workflow
        assert f'hosted_guest_{feature.lower()}:' in workflow
        assert f'guest_config="$guest_config;{feature.lower()}=1"' in workflow


def test_play_media_verifier_checks_dependencies_and_source():
    root = SCRIPT.parents[1]
    script = SCRIPT.parent / "verify_guest_graph_release.sh"
    def run(build, plan, play, media):
        return subprocess.run(["bash", str(script), str(root), build, plan, play, media], capture_output=True).returncode
    assert run("1", "1", "1", "1") == 0
    assert run("1", "0", "1", "0") != 0
    assert run("0", "0", "0", "1") != 0
    assert run("1", "1", "invalid", "0") != 0


def test_guest_buddy_release_identity_and_dependencies():
    root = SCRIPT.parents[1]
    workflow = (root / '.github/workflows/publish-buddy-image.yml').read_text()
    assert '[[ "$GUEST_BUDDY" == 0 || "$GUEST_PLAY" == 1 ]]' in workflow
    assert 'VITE_HOSTED_GUEST_BUDDY="$GUEST_BUDDY"' in workflow
    assert 'VITE_HOSTED_GUEST_BUILD_BUDDY="$GUEST_BUDDY"' in workflow
    assert 'guest_config="$guest_config;buddy=1"' in workflow
    assert 'tag="$tag-buddy"' in workflow
    verifier = SCRIPT.parent / 'verify_guest_graph_release.sh'
    assert subprocess.run(['bash', str(verifier), str(root), '1', '1', '1', '1', '1'], capture_output=True).returncode == 0
    assert subprocess.run(['bash', str(verifier), str(root), '1', '1', '0', '1', '1'], capture_output=True).returncode != 0


def test_guest_play_buddy_release_identity_and_dependencies():
    root = SCRIPT.parents[1]
    workflow = (root / '.github/workflows/publish-buddy-image.yml').read_text()
    assert '[[ "$GUEST_PLAY_BUDDY" == 0 || "$GUEST_BUDDY" == 1 ]]' in workflow
    assert 'VITE_HOSTED_GUEST_PLAY_BUDDY="$GUEST_PLAY_BUDDY"' in workflow
    assert 'guest_config="$guest_config;play-buddy=1"' in workflow
    verifier = SCRIPT.parent / 'verify_guest_graph_release.sh'
    assert subprocess.run(['bash', str(verifier), str(root), '1', '1', '1', '1', '1', '1'], capture_output=True).returncode == 0
    assert subprocess.run(['bash', str(verifier), str(root), '1', '1', '1', '1', '0', '1'], capture_output=True).returncode != 0


def test_guest_build_proposals_release_identity_and_dependencies():
    root = SCRIPT.parents[1]
    workflow = (root / '.github/workflows/publish-buddy-image.yml').read_text()
    assert '[[ "$GUEST_BUILD_PROPOSALS" == 0 || "$GUEST_PLAY_BUDDY" == 1 ]]' in workflow
    assert 'VITE_HOSTED_GUEST_BUILD_PROPOSALS="$GUEST_BUILD_PROPOSALS"' in workflow
    assert 'guest_config="$guest_config;build-proposals=1"' in workflow
    verifier = SCRIPT.parent / 'verify_guest_graph_release.sh'
    assert subprocess.run(['bash', str(verifier), str(root), '1', '1', '1', '1', '1', '1', '1'], capture_output=True).returncode == 0
    assert subprocess.run(['bash', str(verifier), str(root), '1', '1', '1', '1', '1', '0', '1'], capture_output=True).returncode != 0


def test_ui_cache_inputs_and_restore(tmp_path):
    import json
    import os
    import subprocess

    import yaml

    path = SCRIPT.parents[1] / ".github/workflows/publish-buddy-image.yml"
    workflow = yaml.load(path.read_text(), Loader=yaml.BaseLoader)
    publish_steps = workflow["jobs"]["publish"]["steps"]
    steps = {step.get("id"): step for step in publish_steps}
    checkout = next(step for step in publish_steps if step.get("name") == "Select the exact release source")
    assert publish_steps.index(checkout) < publish_steps.index(steps["ui"]) < publish_steps.index(steps["restored"])
    assert "if" not in steps["ui"]
    assert "restore-keys" not in steps["restored"]["with"]
    flags = {name: False for name in workflow["on"]["workflow_dispatch"]["inputs"]
             if name.startswith("hosted_guest_")}

    def key(**changes):
        output = tmp_path / "outputs"
        output.write_text("")
        subprocess.run(["bash", "-c", steps["ui"]["run"]], check=True,
                       env=dict(os.environ, FLAGS=json.dumps({**flags, **changes}),
                                GITHUB_OUTPUT=str(output)))
        return output.read_text().strip()

    baseline = key()
    assert baseline.startswith("key=buddy-ui-amd64-v1-")
    assert key(
        hosted_guest_graph=True, revision="new", serving_pr="42", serving_parent="parent", activate=True,
    ) == key(hosted_guest_graph=True)
    assert flags and all(key(**{name: True}) != baseline for name in flags)
    for source in ("apps/live-control-ui", "Dockerfile.production", ".dockerignore"):
        assert f"HEAD:{source}" in steps["ui"]["run"]

    script = steps["build"]["run"]
    decision = script[script.index('cache="$RUNNER_TEMP'):script.index("docker buildx build")]

    def restore(hit):
        return subprocess.check_output(
            ["bash", "-euo", "pipefail", "-c", decision + 'echo "${context[*]}"'],
            env=dict(os.environ, RUNNER_TEMP=str(tmp_path), UI_HIT=hit), text=True,
        ).strip()

    cache = tmp_path / "buddy-ui"
    index = cache / "build/apps/live-control-ui/dist/index.html"
    assert restore("true") == ""
    index.parent.mkdir(parents=True)
    index.write_text("ready")
    manifest = steps["extract"]["run"].splitlines()[-1]
    subprocess.run(["bash", "-c", manifest], cwd=cache, check=True,
                   env=dict(os.environ, dist=str(index.parent.relative_to(cache))))
    assert restore("false") == ""
    assert restore("true") == f"--build-context ui-build={cache}"
    index.write_text("corrupt")
    assert restore("true") == ""


def test_locked_python_release_cache_keys_and_restores_exact_bundle(tmp_path):
    import tarfile

    import yaml

    root = SCRIPT.parents[1]
    workflow = yaml.load(
        (root / ".github/workflows/publish-buddy-image.yml").read_text(), Loader=yaml.BaseLoader,
    )
    steps = {step.get("id"): step for step in workflow["jobs"]["publish"]["steps"]}
    source = tmp_path / "source"
    source.mkdir()
    git = ["git", "-C", str(source), "-c", "user.name=Test", "-c", "user.email=test@example.org"]
    subprocess.run([*git, "init", "-q"], check=True)

    for name in ("Dockerfile.production", ".dockerignore", "pyproject.toml", "uv.lock"):
        (source / name).write_bytes((root / name).read_bytes())

    def key():
        subprocess.run([*git, "add", "."], check=True)
        subprocess.run([*git, "commit", "-qm", "release"], check=True)
        output = tmp_path / "key"
        output.write_text("")
        subprocess.run(
            ["bash", "-c", steps["python_inputs"]["run"]], cwd=source, check=True,
            env=dict(os.environ, GITHUB_OUTPUT=str(output)),
        )
        return output.read_text().strip()

    baseline = key()
    assert baseline.startswith("key=buddy-python-amd64-v1-")
    (source / "README.md").write_text("unrelated release change")
    assert key() == baseline
    with (source / "uv.lock").open("a") as lock:
        lock.write("\n# changed lock")
    assert key() != baseline
    (source / "Dockerfile.production").write_text("FROM scratch\n")
    assert key() == ""

    runner = tmp_path / "runner"
    cache = runner / "buddy-python"
    cache.mkdir(parents=True)
    cfg = tmp_path / "pyvenv.cfg"
    cfg.write_text("home = /usr/local/bin\n")
    (tmp_path / "python").symlink_to("/usr/local/bin/python3")
    archive = cache / "runtime.tar"
    with tarfile.open(archive, "w") as bundle:
        bundle.add(cfg, arcname="app/.venv/pyvenv.cfg")
        bundle.add(tmp_path / "python", arcname="app/.venv/bin/python")
    (cache / "manifest").write_text(hashlib.sha256(archive.read_bytes()).hexdigest() + "  runtime.tar\n")

    output = tmp_path / "context"
    output.write_text("")
    env = dict(os.environ, RUNNER_TEMP=str(runner), GITHUB_OUTPUT=str(output))
    cmd = ["bash", "-c", steps["python_context"]["run"]]
    subprocess.run(cmd, check=True, env=env)
    context = Path(output.read_text().strip().removeprefix("path="))
    assert (context / "app/.venv/pyvenv.cfg").read_text() == cfg.read_text()
    assert (context / "app/.venv/bin/python").is_symlink()
    assert "restore-keys" not in steps["python_restored"]["with"]

    output.write_text("")
    with archive.open("ab") as corrupt:
        corrupt.write(b"damaged")
    assert subprocess.run(cmd, env=env, capture_output=True).returncode != 0
    assert output.read_text() == ""


def test_rulesengine_cache_uses_checked_executable_and_exact_recipe(tmp_path):
    import re

    import yaml

    root = SCRIPT.parents[1]
    workflow = yaml.load(
        (root / ".github/workflows/publish-buddy-image.yml").read_text(), Loader=yaml.BaseLoader,
    )
    steps = {step.get("id"): step for step in workflow["jobs"]["publish"]["steps"]}
    output = tmp_path / "key"
    output.write_text("")
    subprocess.run(
        ["bash", "-c", steps["rulesengine_inputs"]["run"]], cwd=root, check=True,
        env=dict(os.environ, GITHUB_OUTPUT=str(output)),
    )
    pins = subprocess.check_output(
        ["git", "rev-parse", "HEAD:Dockerfile.production", "HEAD:.dockerignore"], cwd=root,
    )
    assert output.read_text() == f"key=buddy-rulesengine-amd64-v1-{hashlib.sha256(pins).hexdigest()}\n"
    assert "restore-keys" not in steps["rulesengine_restored"]["with"]

    # The Dockerfile is the complete executable recipe: no local files or build arguments enter this stage.
    dockerfile = (root / "Dockerfile.production").read_text()
    stage = re.search(r"^FROM .* AS attack-build\n[\s\S]+?(?=^FROM |\Z)", dockerfile, re.M)
    assert stage is not None
    recipe = [
        line.strip() for line in stage.group().splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    assert len(recipe) == 4
    assert re.fullmatch(r"FROM rust:[^ ]+@sha256:[a-f0-9]{64} AS attack-build", recipe[0])
    assert recipe[1] == "WORKDIR /engine"
    assert re.fullmatch(
        r"ADD --checksum=sha256:[a-f0-9]{64} "
        r"https://codeload\.github\.com/Drakosfire/RulesEngine/tar\.gz/[a-f0-9]{40} /engine/source\.tar\.gz",
        recipe[2],
    )
    assert recipe[3] == (
        "RUN tar xzf source.tar.gz --strip-components=1 && cargo build --locked --release "
        "--features controls --bin attacks"
    )

    script = steps["build"]["run"]
    decision = script[script.index('cache="$RUNNER_TEMP'):script.index("docker buildx build")]

    def context(hit):
        return subprocess.check_output(
            ["bash", "-euo", "pipefail", "-c", decision + 'echo "${context[*]}"'],
            env=dict(os.environ, RUNNER_TEMP=str(tmp_path), UI_HIT="false", RULESENGINE_HIT=hit),
            text=True,
        ).strip()

    cache = tmp_path / "buddy-rulesengine"
    binary = cache / "engine/target/release/attacks"
    assert context("true") == ""
    binary.parent.mkdir(parents=True)
    binary.write_bytes(b"fixture executable")
    binary.chmod(0o755)
    (cache / "manifest").write_text(f"{hashlib.sha256(binary.read_bytes()).hexdigest()}  engine/target/release/attacks\n")
    assert context("false") == ""
    assert context("true") == f"--build-context attack-build={cache}"
    binary.write_bytes(b"damaged")
    assert context("true") == ""


@pytest.mark.parametrize("failures,message,attempts,success", [
    (0, "unknown blob", 1, True),
    (2, "unknown blob", 3, True),
    (5, "unknown blob", 5, False),
    (1, "denied", 1, False),
    (1, "denied\nunknown blob", 1, False),
])
def test_publish_retries_only_unknown_blob(tmp_path, failures, message, attempts, success):
    import yaml

    path = SCRIPT.parents[1] / ".github/workflows/publish-buddy-image.yml"
    workflow = yaml.load(path.read_text(), Loader=yaml.BaseLoader)
    step = next(s for s in workflow["jobs"]["publish"]["steps"] if s.get("id") == "receipt")
    script = step["run"]
    push = script[script.index("for attempt in"):script.index("candidate=$(docker")]
    stub = """
set -euo pipefail
repository=registry/app
tag=checked
sleep() { :; }
docker() {
    echo "$*" >> calls
    if (( $(wc -l < calls) <= failures )); then
        echo "old digest: invalid"
        echo "$message" >&2
        return 37
    fi
    echo "checked digest: $IMAGE"
}
"""
    result = subprocess.run(
        ["bash", "-c", stub + push + '\ntest "$digest" = "$IMAGE"'],
        cwd=tmp_path, capture_output=True, text=True,
        env=dict(os.environ, DOCKER_CONFIG=str(tmp_path), IMAGE=IMAGE,
                 failures=str(failures), message=message),
    )
    assert result.returncode == (0 if success else 37), result.stderr
    assert (tmp_path / "calls").read_text().splitlines() == ["image push registry/app:checked"] * attempts
