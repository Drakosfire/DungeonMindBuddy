"""Report prerequisites for Buddy's local launcher without starting services."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess


ROOT = Path(__file__).resolve().parents[1]
APP_DATABASE_ENV = "DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL"
PORT_VARIABLES = ("DUNGEONMIND_SERVER_PORT", "BUDDY_API_PORT", "BUDDY_UI_PORT")


def probe(*argv: str, cwd: Path = ROOT) -> str | None:
    try:
        result = subprocess.run(
            argv, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, timeout=5, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


def check(name: str, status: str, detail: str, remedy: str | None = None) -> dict:
    result = {"name": name, "status": status, "detail": detail}
    if remedy:
        result["remedy"] = remedy
    return result


def port_checks(ports: tuple[str, str, str]) -> list[dict]:
    for port in ports:
        if not re.fullmatch(r"[1-9][0-9]{0,4}", port) or int(port) > 65535:
            return [check("ports", "blocked", "A configured port is invalid.",
                          "Use decimal ports from 1 to 65535 for the server, API and UI.")]
    if len(set(ports)) != len(ports):
        return [check("ports", "blocked", "Two services have the same port.",
                      "Set DUNGEONMIND_SERVER_PORT, BUDDY_API_PORT and BUDDY_UI_PORT to distinct ports.")]

    listener_tool = shutil.which("ss")
    if listener_tool:
        listeners = probe(listener_tool, "-H", "-ltn")
    else:
        return [check("ports", "attention", "Listener inspection requires ss.",
                      "Install iproute2 or inspect the ports with an available local tool.")]
    if listeners is None:
        return [check("ports", "attention", "Could not read the local listener table.",
                      "Check ss output locally before starting the launcher.")]

    occupied = set()
    for line in listeners.splitlines():
        fields = line.split()
        if len(fields) >= 4:
            occupied.add(fields[3].rsplit(":", 1)[-1])
    return [
        check(name, "attention", f"Port {port} has a listener with unverified ownership.",
              f"Use an owned port or set {name} before starting an isolated workspace.")
        if port in occupied else check(name, "ok", f"Port {port} has no visible TCP listener.")
        for name, port in zip(PORT_VARIABLES, ports, strict=True)
    ]


def inspect(server_root: Path, ports: tuple[str, str, str]) -> list[dict]:
    checks = []
    for executable in ("uv", "node", "npm", "curl", "flock", "setsid", "lsof", "ps"):
        if shutil.which(executable) is None:
            checks.append(check(executable, "blocked", "Command is unavailable on PATH.",
                                f"Install {executable} or add its installed location to PATH."))

    if shutil.which("uv"):
        python = probe("uv", "python", "find", "--no-cache", "--offline", "--no-python-downloads", "3.13")
        checks.append(
            check("python", "ok", "uv can resolve Python 3.13 locally.")
            if python else check("python", "blocked", "uv could not resolve Python 3.13 locally.",
                                 "Install the interpreter with uv python install 3.13, then retry.")
        )

    if shutil.which("node"):
        node = probe("node", "--version")
        expected_node = json.loads((ROOT / "apps/pi-worker/package.json").read_text())["engines"]["node"]
        checks.append(
            check("node_version", "ok", f"Node {node[1:]} matches the Pi worker toolchain.")
            if node == f"v{expected_node}" else
            check("node_version", "blocked", f"The local toolchain must use Node {expected_node}.",
                  f"Select Node {expected_node}; detected {node or 'no working Node executable'}.")
        )

    if not any((server_root / entry).is_file() for entry in ("dev_server.py", "app.py")):
        checks.append(check("dungeonmind_server", "blocked", f"No server entry point found under {server_root}.",
                            "Put DungeonMindServer beside Buddy or set DUNGEONMIND_SERVER_ROOT to its checkout."))
    else:
        revision = probe("git", "rev-parse", "--short", "HEAD", cwd=server_root)
        checks.append(check("dungeonmind_server", "ok", f"Server checkout {revision or 'revision unknown'} at {server_root}."))

    bundle = ROOT / "apps/pi-worker/dist/worker.mjs"
    if bundle.is_file():
        checks.append(check("pi_worker", "ok", "Pi worker bundle exists."))
    else:
        checks.append(check("pi_worker", "blocked", "Pi worker bundle is missing.",
                            "Run npm --prefix apps/pi-worker ci --ignore-scripts and npm --prefix apps/pi-worker run build."))

    if os.environ.get(APP_DATABASE_ENV):
        checks.append(check("application_state", "attention", f"{APP_DATABASE_ENV} is set but unverified.",
                            "Use the local Play runbook to check the owned application database."))
    else:
        checks.append(check("application_state", "attention", f"{APP_DATABASE_ENV} is not exported.",
                            "Configure the owned application database using the local Play runbook. Doctor does not read dotenv files."))

    return checks + port_checks(ports)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server-root", type=Path, required=True, help=argparse.SUPPRESS)
    parser.add_argument("--ports", nargs=3, required=True, help=argparse.SUPPRESS)
    parser.add_argument("--json", action="store_true", help="Emit machine-readable checks")
    args = parser.parse_args()
    checks = inspect(args.server_root.resolve(), tuple(args.ports))
    blocked = any(item["status"] == "blocked" for item in checks)
    attention = any(item["status"] == "attention" for item in checks)
    status = "blocked" if blocked else "attention" if attention else "ok"
    if args.json:
        print(json.dumps({"schema": "dmb_local_doctor_v1", "status": status, "checks": checks}, indent=2))
    else:
        for item in checks:
            if item["status"] == "ok":
                continue
            print(f"{item['status'].upper()} {item['name']}. {item['detail']}")
            if "remedy" in item:
                print(f"  {item['remedy']}")
        print(f"Local prerequisites: {status}")
    return int(blocked)


if __name__ == "__main__":
    raise SystemExit(main())
