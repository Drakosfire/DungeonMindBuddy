"""Private B03 transport receipts. No provider entry point or scoring inputs."""

from collections import Counter
from contextlib import ExitStack, contextmanager
from hashlib import sha256
import json
import re
from uuid import UUID
from threading import Lock
from time import monotonic_ns
from unittest.mock import patch

import httpx
import httpx2

from evals.buddy_benchmark.artifacts import immutable_save

JEV = "jev-1.14.0"
LUNA = "gpt-6-luna"
LIMITS = {JEV: 24, LUNA: 2}
TARGETS = {
    "https://ai-gateway.vercel.sh/typesafe/v1/systemone": JEV,
    "https://api.openai.com/v1/responses": LUNA,
}


def identify(method, url, body):
    model = TARGETS.get(url)
    data = json.loads(body)
    if method != "POST" or not model or data["model"] != model:
        raise ValueError("Unregistered provider request")
    if model == LUNA:
        from apps.live_control_server.services.pi_evidence_review import (
            FORMAT,
            INSTRUCTIONS,
            SCHEMA,
        )

        messages = data.get("input")
        if (
            not isinstance(messages, list)
            or len(messages) != 1
            or messages[0].get("role") != "user"
            or set(messages[0]) != {"role", "content"}
        ):
            raise ValueError("Unexpected evidence message")
        state = json.loads(messages[0]["content"])
        if (
            not isinstance(state, dict)
            or set(state)
            != {
                "question",
                "dialogue_reference",
                "saved_pages",
                "completed_sessions",
                "remaining",
            }
            or not state["question"]
            or state["dialogue_reference"] != []
            or not state["remaining"]
            or state["completed_sessions"]["truncated"] is not False
            or not (state["saved_pages"] or state["completed_sessions"]["records"])
            or len(
                json.dumps(state, ensure_ascii=False, separators=(",", ":")).encode()
            )
            > 24000
        ):
            raise ValueError("Missing evidence for fresh review")
        if (
            data
            != dict(
                model=LUNA,
                input=data["input"],
                instructions=INSTRUCTIONS,
                max_output_tokens=1024,
                tools=[],
                stream=False,
                service_tier="fast",
                reasoning={"effort": "low"},
                text={
                    "format": dict(
                        type="json_schema", name=FORMAT, schema=SCHEMA, strict=True
                    )
                },
            )
            or FORMAT != "world_evidence_review"
        ):
            raise ValueError("Only evidence review may leave the writer sink")
    return model


def check(rows):
    counts = Counter()
    seen = set()
    end = 0
    for row in rows:
        model = identify(row["method"], row["url"], bytes.fromhex(row["body_hex"]))
        digest = sha256(bytes.fromhex(row["body_hex"])).hexdigest()
        counts[model] += 1
        if (
            not counts[JEV]
            or counts[model] > LIMITS[model]
            or digest in seen
            or row["started_ns"] < end
        ):
            raise ValueError("Invalid provider order, duplicate or budget")
        seen.add(digest)
        end = row.get("ended_ns", 0)
    return counts


class PacketWire:
    """One process-wide fence around one Send. Stop permanently on any refusal."""

    def __init__(self, directory):
        self.directory = directory
        self.rows = []
        self.lock = Lock()
        self.open = False
        self.failed = False
        self.pending = None

    def deny(self, *args):
        self.failed = True
        raise ValueError("Unexpected B03 transport")

    def wrap(self, original):
        async def send(transport, request):
            if not self.lock.acquire(blocking=False):
                self.deny()
            try:
                if not self.open or self.failed:
                    self.deny()
                row = dict(
                    method=request.method,
                    url=str(request.url),
                    body_hex=request.content.hex(),
                    started_ns=monotonic_ns(),
                )
                if str(request.url) == "https://api.openai.com/v1/responses":
                    if self.pending is None or self.pending.body != request.content:
                        self.deny()
                    row.update(review_id=self.pending.attempt_id)
                    self.pending = None
                self.rows.append(row)
                key = f"provider-{len(self.rows)}"
                immutable_save(self.directory, key + "-request", row)
                check(self.rows)
                response = await original(transport, request)
                row.update(ended_ns=monotonic_ns(), status=response.status_code)
                immutable_save(self.directory, key + "-receipt", row)
                if response.status_code != 200:
                    await response.aclose()
                    self.deny()
                return response
            except BaseException:
                self.failed = True
                raise
            finally:
                self.lock.release()

        return send

    @contextmanager
    def guard(self):
        from apps.live_control_server.services.pi_evidence_review import EvidenceReview

        admit = EvidenceReview.admit

        def observe(review, prepared):
            admit(review, prepared)
            if (
                not self.open
                or self.pending is not None
                or json.loads(json.loads(prepared.body)["input"][0]["content"])
                != review.state
            ):
                self.deny()
            self.pending = prepared

        with ExitStack() as stack:
            stack.enter_context(patch.object(EvidenceReview, "admit", observe))
            for cls in {httpx.HTTPTransport, httpx2.HTTPTransport}:
                stack.enter_context(patch.object(cls, "handle_request", self.deny))
            for cls in {httpx.AsyncHTTPTransport, httpx2.AsyncHTTPTransport}:
                stack.enter_context(
                    patch.object(
                        cls, "handle_async_request", self.wrap(cls.handle_async_request)
                    )
                )
            yield
            if self.failed or self.open or not self.rows or self.pending is not None:
                raise ValueError("Incomplete B03 provider boundary")

    @contextmanager
    def send(self):
        if self.failed or self.open or self.rows:
            self.deny()
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=False)
        self.open = True
        try:
            yield
        finally:
            self.open = False
            immutable_save(self.directory, "provider-rows", self.rows)
        if self.failed or not self.rows:
            raise ValueError("Missing B03 provider response")


def verify(rows, events, ready, prepared):
    """Validate paid calls in journal order, then the separate local writer stop."""
    if not rows or not check(rows):
        raise ValueError("Missing provider receipts")
    groups = {}
    for index, event in enumerate(events):
        if type(event["sequence"]) is not int or event["sequence"] != index:
            raise ValueError("Invalid trace sequence")
        if event["kind"] in ("prompt_reference", "provider_call"):
            key = event["provider_attempt_id"]
            if not key or key in groups and key != next(reversed(groups)):
                raise ValueError("Interleaved provider attempts")
            groups.setdefault(key, []).append(event)
    result = []
    bases = set()
    start = ready["request_started_monotonic_ns"]
    for (key, group), row in zip(groups.items(), [*rows, None], strict=True):
        local = row is None
        model = LUNA if local else TARGETS[row["url"]]
        provider = "openai" if model == LUNA else "typesafe"
        digest = (
            prepared["body_sha256"]
            if local
            else sha256(bytes.fromhex(row["body_hex"])).hexdigest()
        )
        if any((e["provider"], e["model"]) != (provider, model) for e in group):
            raise ValueError("Mismatched provider")
        if local or model == JEV:
            prompt, *group = group
            if (
                prompt["kind"] != "prompt_reference"
                or prompt["payload_sha256"] != digest
            ):
                raise ValueError("Unbound provider request")
        outcomes = (
            ["authorized", "unknown", "failed"]
            if local
            else ["authorized", "response_received", "response_received"]
        )
        if (
            any(e["kind"] != "provider_call" for e in group)
            or [e["outcome"] for e in group] != outcomes
        ):
            raise ValueError("Incomplete provider lifecycle")
        auth, receipt, usage = group
        if any(
            e.get(k) is not None
            for e in (group if local else group[:2])
            for k in ("input_tokens", "output_tokens")
        ):
            raise ValueError("Unexpected usage")
        if local:
            if key != ready["provider_attempt_id"]:
                raise ValueError("Writer identity mismatch")
            continue
        if model == LUNA:
            basis = auth.get("review_basis")
            if (
                not basis
                or str(UUID(basis)) != basis
                or str(UUID(key)) != key
                or row.get("review_id") != key
                or auth.get("review_response_sha256") is not None
                or any(
                    usage.get(k) is not None
                    for k in (
                        "review_basis",
                        "review_request_sha256",
                        "review_response_sha256",
                    )
                )
                or basis in bases
                or receipt.get("review_basis") != basis
                or any(e.get("review_request_sha256") != digest for e in group[:2])
                or not re.fullmatch(
                    "[a-f0-9]{64}", receipt.get("review_response_sha256") or ""
                )
            ):
                raise ValueError("Unbound evidence review")
            bases.add(basis)
        tokens = {k: usage[k] for k in ("input_tokens", "output_tokens")}
        if (
            any(type(t) is not int or t < 0 for t in tokens.values())
            or row["status"] != 200
            or not start
            <= row["started_ns"]
            <= row["ended_ns"]
            <= ready["ready_monotonic_ns"]
        ):
            raise ValueError("Missing usage or invalid timing")
        result.append(
            dict(
                attempt=key,
                model=model,
                sha256=digest,
                dispatch_ms=(row["started_ns"] - start) / 1e6,
                **tokens,
            )
        )
    return result
