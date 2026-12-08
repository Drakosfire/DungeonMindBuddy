"""Safety checks for building from the reviewed runtime image."""
import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from scripts import check_app_recovery_image as builder

SHA = "a" * 40
IMAGE_ID = "sha256:" + "b" * 64
BUILT_IMAGE_ID = "sha256:" + "d" * 64


def invoke(label, tags="", extra=()):
    def fake_run(*args):
        if args[1] == "context":
            return json.dumps("unix:///var/run/docker.sock")
        if args[0] == "git":
            return SHA + "\n"
        assert args[:3] == ("docker", "--host", "unix:///var/run/docker.sock")
        if "inspect" in args:
            return json.dumps([{"Id": IMAGE_ID, "Config": {"Labels": {"org.opencontainers.image.revision": label}}}])
        return tags
    with patch.object(sys, "argv", ["builder", SHA, SHA, "runtime", *extra]), patch.object(builder, "run", fake_run), patch.object(subprocess, "run") as execution:
        with pytest.raises(SystemExit):
            builder.main()
        assert not execution.called


def test_rejects_runtime_with_wrong_revision_before_build():
    invoke("c" * 40)


def test_rejects_existing_output_tag_before_build():
    invoke(SHA, f"buddy-app-recovery:{SHA}-{SHA}\n")


def test_rejects_existing_pg19_output_tag_before_build():
    invoke(SHA, f"buddy-app-recovery:{SHA}-{SHA}-pg19\n", ("--postgres-major", "19"))


@pytest.mark.parametrize(("major", "suffix"), [(None, ""), ("16", ""), ("19", "-pg19")])
def test_builds_with_distinct_tool_and_runtime_revisions(major, suffix):
    tool_sha, runtime_sha = "a" * 40, "c" * 40
    calls = []
    commands = []

    def fake_run(*args):
        commands.append(args)
        if args[1] == "context":
            return json.dumps("unix:///var/run/docker.sock")
        if args[0] == "git":
            return args[3].removesuffix("^{commit}") + "\n"
        assert args[:3] == ("docker", "--host", "unix:///var/run/docker.sock")
        if "inspect" in args:
            return json.dumps([{"Id": IMAGE_ID, "Config": {"Labels": {"org.opencontainers.image.revision": runtime_sha}}}])
        if args[3] == "run":
            tool = args[args.index("--entrypoint") + 1].rsplit("/", 1)[-1]
            return f"{tool} (PostgreSQL) {major or '16'}.0\n"
        if args[3:5] == ("image", "tag"):
            return ""
        return f"buddy-app-recovery:{tool_sha}-{runtime_sha}\n" if major == "19" else ""

    def fake_subprocess(args, **kwargs):
        calls.append(args)
        if args[0] == "git":
            return subprocess.CompletedProcess(args, 0, stdout=b"fixture")
        Path(args[args.index("--iidfile") + 1]).write_text(BUILT_IMAGE_ID + "\n")
        return subprocess.CompletedProcess(args, 0)

    option = [] if major is None else ["--postgres-major", major]
    with patch.object(sys, "argv", ["builder", tool_sha, runtime_sha, "runtime", *option]), patch.object(builder, "run", fake_run), patch.object(subprocess, "run", fake_subprocess):
        builder.main()
    assert calls[0] == ["git", "show", f"{tool_sha}:Dockerfile.app-recovery"]
    assert calls[1] == ["git", "show", f"{runtime_sha}:scripts/application_state_authority.py"]
    build = calls[2]
    assert build[:3] == ["docker", "--host", "unix:///var/run/docker.sock"]
    assert f"BUDDY_RUNTIME_IMAGE={IMAGE_ID}" in build
    selected_major = major or "16"
    assert f"POSTGRES_CLIENT_IMAGE={builder.POSTGRES_CLIENT_IMAGES[selected_major]}" in build
    assert f"POSTGRES_CLIENT_MAJOR={selected_major}" in build
    assert f"org.opencontainers.image.revision={tool_sha}" in build
    assert f"org.dungeonmind.runtime.revision={runtime_sha}" in build
    assert f"org.dungeonmind.postgres.client.major={selected_major}" in build
    assert "--tag" not in build
    assert build[build.index("--file") + 1].endswith("/Dockerfile.app-recovery")
    tag_command = ("docker", "--host", "unix:///var/run/docker.sock", "image", "tag", BUILT_IMAGE_ID, f"buddy-app-recovery:{tool_sha}-{runtime_sha}{suffix}")
    assert commands[-1] == tag_command
    checks = [command for command in commands if len(command) > 3 and command[3] == "run"]
    assert [command[command.index("--entrypoint") + 1] for command in checks] == ["pg_dump", "pg_restore"]


def test_rejects_unsupported_client_major_before_inspection():
    with patch.object(sys, "argv", ["builder", SHA, SHA, "runtime", "--postgres-major", "17"]), patch.object(builder, "run") as inspection, patch.object(subprocess, "run") as execution:
        with pytest.raises(SystemExit):
            builder.main()
        inspection.assert_not_called()
        execution.assert_not_called()


@pytest.mark.parametrize("failure", ["wrong_version", "missing_dump", "missing_restore"])
def test_rejects_invalid_built_client_before_publishing_tag(failure):
    commands = []

    def fake_run(*args):
        commands.append(args)
        if args[0] == "git":
            return SHA + "\n"
        if args[1] == "context":
            return json.dumps("unix:///var/run/docker.sock")
        if "inspect" in args:
            return json.dumps([{"Id": IMAGE_ID, "Config": {"Labels": {"org.opencontainers.image.revision": SHA}}}])
        if args[3] == "run":
            tool = args[args.index("--entrypoint") + 1].rsplit("/", 1)[-1]
            if (failure, tool) in (("missing_dump", "pg_dump"), ("missing_restore", "pg_restore")):
                raise subprocess.CalledProcessError(1, args)
            return f"{tool} (PostgreSQL) {'16.16' if failure == 'wrong_version' else '19.0'}\n"
        return ""

    def fake_subprocess(args, **kwargs):
        if args[0] == "git":
            return subprocess.CompletedProcess(args, 0, stdout=b"old Dockerfile")
        Path(args[args.index("--iidfile") + 1]).write_text(BUILT_IMAGE_ID + "\n")
        return subprocess.CompletedProcess(args, 0)

    with patch.object(sys, "argv", ["builder", SHA, SHA, "runtime", "--postgres-major", "19"]), patch.object(builder, "run", fake_run), patch.object(subprocess, "run", fake_subprocess):
        with pytest.raises(SystemExit):
            builder.main()
    assert not any(command[3:5] == ("image", "tag") for command in commands)


def test_rejects_remote_docker_endpoint_before_image_inspection():
    def fake_run(*args):
        if args[0] == "git":
            return SHA + "\n"
        assert args[1] == "context"
        return json.dumps("ssh://remote-host")
    with patch.object(sys, "argv", ["builder", SHA, SHA, "runtime"]), patch.object(builder, "run", fake_run), patch.object(subprocess, "run") as execution:
        with pytest.raises(SystemExit):
            builder.main()
        assert not execution.called


def test_rejects_docker_host_override_before_inspection():
    with patch.object(sys, "argv", ["builder", SHA, SHA, "runtime"]), patch.dict(builder.os.environ, {"DOCKER_HOST": "ssh://remote-host"}), patch.object(builder, "run", return_value=SHA + "\n") as call, patch.object(subprocess, "run") as execution:
        with pytest.raises(SystemExit):
            builder.main()
        assert call.call_count == 2
        assert not execution.called
