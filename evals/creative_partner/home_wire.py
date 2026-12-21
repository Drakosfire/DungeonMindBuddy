"""Count actual outbound attempts independently of Buddy's provider journal."""

from contextlib import contextmanager, ExitStack
from hashlib import sha256
import json
from threading import Lock
from unittest.mock import patch
import httpx
import httpx2

from evals.buddy_benchmark.artifacts import immutable_save

TARGETS = {
    "https://ai-gateway.vercel.sh/typesafe/v1/systemone": "jev-1.14.0",
    "https://api.openai.com/v1/responses": "gpt-6-luna",
}
LIMIT = 6


class Wire:
    def __init__(self, folder, *, order=None):
        self.order = order
        self.folder = folder
        self.lock = Lock()
        self.active = None
        self.used = set()
        self.requests = []
        self.refused = False

    def accept(self, request):
        with self.lock:
            try:
                target = str(request.url)
                model = TARGETS.get(target)
                if (
                    self.refused
                    or not self.active
                    or request.method != "POST"
                    or model is None
                    or len(self.requests) >= LIMIT
                    or json.loads(request.content)["model"] != model
                ):
                    raise ValueError(
                        "Provider outside registered request, target or budget"
                    )
                digest = sha256(request.content).hexdigest()
                if any(r["sha256"] == digest for r in self.requests):
                    raise ValueError("Repeated provider request")
                self.requests.append(dict(model=model, sha256=digest))
                immutable_save(
                    self.folder / self.active,
                    str(len(self.requests)),
                    dict(model=model, body_hex=request.content.hex(), sha256=digest),
                )
            except Exception:
                self.refused = True
                raise

    @contextmanager
    def turn(self, key):
        with self.lock:
            if self.order is not None and self.order[
                len(self.used) : len(self.used) + 1
            ] != (key,):
                raise ValueError("Unregistered Send order")
            if self.active or key in self.used or len(self.used) >= 28 or self.refused:
                raise ValueError("Repeated or excess Send")
            self.used.add(key)
            self.active = key
            self.requests = []
        try:
            yield
        finally:
            with self.lock:
                self.active = None
                immutable_save(self.folder / key, "requests", self.requests)
        if self.refused or not self.requests:
            raise ValueError("Incomplete provider capture")

    @contextmanager
    def observe(self):
        def wrap(original):
            async def checked(transport, request):
                self.accept(request)
                return await original(transport, request)

            return checked

        with ExitStack() as stack:
            for cls in {httpx.AsyncHTTPTransport, httpx2.AsyncHTTPTransport}:
                stack.enter_context(
                    patch.object(
                        cls, "handle_async_request", wrap(cls.handle_async_request)
                    )
                )
            yield
            if self.refused or self.active:
                raise ValueError("Incomplete provider boundary")


def verify(rows, calls, observations):
    """Bind network order to distinct first provider events. Keep usage-only gaps visible."""
    order = {}
    for event in observations:
        if event["kind"] in ("prompt_reference", "provider_call"):
            key = event["provider_attempt_id"]
            order.setdefault(key, [])
            if event["kind"] == "prompt_reference":
                order[key].append(event["payload_sha256"])
            elif (
                event.get("review_request_sha256") and event["outcome"] == "authorized"
            ):
                order[key].append(event["review_request_sha256"])
    if not rows or set(order) != set(calls):
        raise ValueError("Missing provider evidence")
    proofs = []
    for (key, pins), row in zip(order.items(), rows, strict=True):
        if calls[key]["model"] != row["model"] or pins != [row["sha256"]]:
            if (
                pins
                or calls[key]["model"] != row["model"]
                or calls[key]["outcomes"] != ["response_received"]
            ):
                raise ValueError("Provider identity or digest mismatch")
        proofs.append(
            dict(attempt=key, binding="digest" if pins else "usage-only", **row)
        )
    return proofs
