"""Measure only time waiting for provider response headers, without payload retention."""

import json
from hashlib import sha256
from pathlib import Path
import runpy
import sys
from time import monotonic_ns

ENDPOINTS = {
    "https://api.openai.com/v1/responses",
    "https://ai-gateway.vercel.sh/typesafe/v1/systemone",
}


def observe(original, stream):
    async def timed(self, request):
        if str(request.url) not in ENDPOINTS or request.method != "POST":
            return await original(self, request)
        previous = request.extensions.get("trace")
        key = sha256(request.content).hexdigest()
        start = None

        async def trace(name, info):
            nonlocal start
            if previous is not None:
                await previous(name, info)
            now = monotonic_ns()
            if name == "http11.receive_response_headers.started":
                start = now
            if name == "http11.receive_response_headers.complete" and start is not None:
                stream.write(json.dumps([key, start, now]) + "\n")
                stream.flush()
                start = None

        request.extensions["trace"] = trace
        try:
            return await original(self, request)
        finally:
            if previous is None:
                request.extensions.pop("trace", None)
            else:
                request.extensions["trace"] = previous

    return timed


def windows(root, arm):
    from .measurement import Interval
    from collections import defaultdict, deque

    reads = defaultdict(deque)
    for path in sorted((root / "run").glob("group-*/*/context-trace.json")):
        (attempt,) = json.loads(path.read_bytes())["body"]["attempts"]
        for item in attempt["observations"]:
            if item["kind"] == "prompt_reference":
                reads[item["payload_sha256"]].append(item["provider_attempt_id"])
    result = []
    for line in (root / "wait.jsonl").read_bytes().splitlines():
        key, start, end = json.loads(line)
        if reads[key]:
            result.append(
                Interval("model", arm + ":" + reads[key].popleft(), start, end)
            )
    return result


def worker():
    import httpx
    import httpx2

    _, output, module, *args = sys.argv
    if module not in ("evals.twm_slices", "evals.think_with_me.supplemental_run"):
        raise ValueError("Unknown worker")
    sys.argv = [module, *args]
    with Path(output).open("x") as stream:
        for cls in {httpx.AsyncHTTPTransport, httpx2.AsyncHTTPTransport}:
            cls.handle_async_request = observe(cls.handle_async_request, stream)
        runpy.run_module(module, run_name="__main__", alter_sys=True)


if __name__ == "__main__":
    worker()
