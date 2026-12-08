#!/usr/bin/env python3
"""Build a local APP recovery image from an exact, label-matched Buddy SHA."""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

FILES = ("Dockerfile.app-recovery", "scripts/application_state_authority.py")
POSTGRES_CLIENT_IMAGES = {
    "16": "postgres:16@sha256:63e83b5a3dc36a917dccb76fe1bd2ac51f1ec9c1deb47ff20d4f04233bf6eae9",
    "19": "postgres@sha256:4ea94de574c17f0372722806c949757050fbb1cd7648410fe45d6bba275cc00e",
}


def run(*args: str) -> str:
    return subprocess.run(args, check=True, text=True, stdout=subprocess.PIPE).stdout


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sha", help="full reviewed recovery-tool commit SHA")
    parser.add_argument("runtime_sha", help="full Buddy runtime commit SHA")
    parser.add_argument("runtime", help="local runtime image tagged with that SHA")
    parser.add_argument(
        "--postgres-major", choices=tuple(POSTGRES_CLIENT_IMAGES), default="16",
        help="PostgreSQL client major to package (default: 16)",
    )
    args = parser.parse_args()
    if not all(re.fullmatch(r"[0-9a-f]{40}", value) for value in (args.sha, args.runtime_sha)):
        parser.error("sha must be a full lowercase commit SHA")
    resolved = run("git", "rev-parse", "--verify", f"{args.sha}^{{commit}}").strip()
    if resolved != args.sha:
        parser.error("SHA does not resolve exactly")
    runtime_resolved = run("git", "rev-parse", "--verify", f"{args.runtime_sha}^{{commit}}").strip()
    if runtime_resolved != args.runtime_sha:
        parser.error("runtime SHA does not resolve exactly")
    for key in ("DOCKER_HOST", "DOCKER_CONTEXT", "BUILDX_BUILDER", "BUILDKIT_HOST", "DOCKER_BUILDKIT"):
        if os.environ.get(key):
            parser.error(f"refusing Docker endpoint or builder override: {key}")
    endpoint = json.loads(run("docker", "context", "inspect", "--format", "{{json .Endpoints.docker.Host}}"))
    if endpoint != "unix:///var/run/docker.sock":
        parser.error("Docker context must use the local default Unix socket")
    image = json.loads(run("docker", "--host", "unix:///var/run/docker.sock", "image", "inspect", args.runtime))[0]
    labels = image.get("Config", {}).get("Labels") or {}
    if labels.get("org.opencontainers.image.revision") != args.runtime_sha:
        parser.error("runtime image revision label does not match runtime SHA")
    runtime_image_id = image.get("Id", "")
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", runtime_image_id):
        parser.error("runtime image has no valid immutable image ID")
    tag = f"buddy-app-recovery:{args.sha}-{args.runtime_sha}"
    if args.postgres_major != "16":
        tag += f"-pg{args.postgres_major}"
    existing = run("docker", "--host", "unix:///var/run/docker.sock", "image", "ls", "--format", "{{.Repository}}:{{.Tag}}")
    if tag in existing.splitlines():
        parser.error("recovery image tag already exists; choose an unused local image store")
    with tempfile.TemporaryDirectory(prefix="buddy-app-recovery-") as tmp:
        root = Path(tmp)
        for name in FILES:
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(subprocess.run(
                ["git", "show", f"{args.sha if name == FILES[0] else args.runtime_sha}:{name}"], check=True, stdout=subprocess.PIPE
            ).stdout)
        image_id_file = root / "image-id"
        subprocess.run([
            "docker", "--host", "unix:///var/run/docker.sock", "build", "--file", str(root / FILES[0]), "--build-arg", f"BUDDY_RUNTIME_IMAGE={runtime_image_id}",
            "--build-arg", f"POSTGRES_CLIENT_IMAGE={POSTGRES_CLIENT_IMAGES[args.postgres_major]}",
            "--build-arg", f"POSTGRES_CLIENT_MAJOR={args.postgres_major}",
            "--label", f"org.opencontainers.image.revision={args.sha}",
            "--label", f"org.dungeonmind.runtime.revision={args.runtime_sha}",
            "--label", f"org.dungeonmind.postgres.client.major={args.postgres_major}",
            "--iidfile", str(image_id_file), str(root),
        ], check=True, env={**os.environ, "DOCKER_BUILDKIT": "0"})
        built_image_id = image_id_file.read_text(encoding="utf-8").strip()
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", built_image_id):
            parser.error("build did not return a valid immutable image ID")
        for tool in ("pg_dump", "pg_restore"):
            try:
                output = run(
                    "docker", "--host", "unix:///var/run/docker.sock", "run", "--rm", "--network", "none",
                    "--entrypoint", tool, built_image_id, "--version",
                ).strip()
            except subprocess.CalledProcessError:
                parser.error(f"built image cannot run PostgreSQL {args.postgres_major} {tool}")
            expected = rf"^{tool} \(PostgreSQL\) {args.postgres_major}(?:\.|\s|$)"
            if not re.match(expected, output):
                parser.error(f"built image does not contain PostgreSQL {args.postgres_major} {tool}")
        existing = run("docker", "--host", "unix:///var/run/docker.sock", "image", "ls", "--format", "{{.Repository}}:{{.Tag}}")
        if tag in existing.splitlines():
            parser.error("recovery image tag already exists; choose an unused local image store")
        run("docker", "--host", "unix:///var/run/docker.sock", "image", "tag", built_image_id, tag)
    print(f"Built {tag} from runtime {runtime_image_id}")


if __name__ == "__main__":
    main()
