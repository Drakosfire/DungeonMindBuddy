"""One serialized, bounded pipe per web process. Only reviewed local code."""

import atexit
import json
import os
import select
import subprocess
import threading
import time
from pathlib import Path

from application_state.errors import ApplicationStateConflictError as Conflict

BUNDLE = Path(__file__).with_name("attack_bundle")
_lock = threading.Lock()
_worker = None


@atexit.register
def stop():
    global _worker
    if _worker is not None:
        _worker.kill()
        _worker.wait()
        _worker.stdin.close()
        _worker.stdout.close()
        _worker = None


def ask(data):
    global _worker
    raw = json.dumps(data, allow_nan=False, separators=(",", ":")).encode() + b"\n"
    if len(raw) > 4194304:
        raise Conflict("Cast is too large. Use manual tracking.")
    with _lock:
        try:
            if _worker is None:
                _worker = subprocess.Popen(
                    [
                        os.environ.get(
                            "BUDDY_ATTACK_WORKER", "/usr/local/bin/buddy-attacks"
                        ),
                        str(BUNDLE),
                        "--stdio",
                    ],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    bufsize=0,
                    env={},
                )
                os.set_blocking(_worker.stdin.fileno(), False)
            worker = _worker
            end = time.monotonic() + 3
            buf = memoryview(raw)
            while buf:
                if not select.select(
                    [], [worker.stdin], [], max(0, end - time.monotonic())
                )[1]:
                    raise TimeoutError
                buf = buf[os.write(worker.stdin.fileno(), buf) :]
            reply = bytearray()
            while not reply.endswith(b"\n"):
                if (
                    len(reply) > 4194304
                    or not select.select(
                        [worker.stdout], [], [], max(0, end - time.monotonic())
                    )[0]
                ):
                    raise TimeoutError
                chunk = os.read(worker.stdout.fileno(), 65536)
                if not chunk:
                    raise EOFError
                reply.extend(chunk)
            return json.loads(reply)
        except (OSError, EOFError, ValueError) as exc:
            stop()
            raise Conflict("RulesEngine unavailable. Retry or track manually.") from exc
