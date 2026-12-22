"""Private B08 first-attempt OpenAI transport accounting. No executable entry."""

from contextlib import ExitStack, contextmanager
from hashlib import sha256
import json
from threading import Lock
from time import monotonic_ns
from unittest.mock import patch

import httpx
import httpx2

from evals.buddy_benchmark.artifacts import immutable_save
from .inventory import require

MODEL = "gpt-5.4-mini"
URL = "https://api.openai.com/v1/responses"
PASSES = ("actor", "location", "collective", "edge")
MAX_BATCHES = 16


def identify(body, index):
    data = json.loads(body)
    fmt = data["text"]["format"]
    require(
        data["model"] == MODEL
        and fmt["type"] == "json_schema"
        and fmt["strict"] is True
        and index in range(len(PASSES) + MAX_BATCHES),
        "B08 model, schema or budget",
    )
    content = data["input"]
    if index < len(PASSES):
        stage = PASSES[index]
        require(
            set(data) <= {"model", "text", "input", "instructions", "reasoning"}
            and data["instructions"] == "Category-decomposed graph memory extraction."
            and fmt["name"] == f"category_graph_{stage}_pass"
            and isinstance(content, list)
            and len(content) == 1
            and content[0]
            == dict(type="message", role="user", content=content[0]["content"])
            and isinstance(content[0]["content"], str)
            and content[0]["content"],
            "B08 extraction order",
        )
        return stage
    from apps.live_control_server.services.automatic_markdown_grounding import (
        _instructions_for_claims,
    )

    claims = json.loads(content)
    require(
        set(data) == {"model", "text", "input", "instructions", "store"}
        and data["store"] is False
        and fmt["name"] == "_Response"
        and isinstance(claims, list)
        and 1 <= len(claims) <= 12
        and [c["index"] for c in claims] == list(range(len(claims)))
        and data["instructions"] == _instructions_for_claims(content),
        "B08 grounding",
    )
    return "grounding"


def replay(rows):
    from llm.planner_pricing import usage_cost_usd

    require(rows, "B08 missing receipts")
    ids, bodies, report = set(), set(), []
    end = 0
    for index, row in enumerate(rows):
        raw = bytes.fromhex(row["body"])
        stage = identify(raw, index)
        response = row["response"]
        require(
            row["url"] == URL
            and row["method"] == "POST"
            and row["status"] == 200
            and row["retry"] == "0"
            and end <= row["start"] < row["end"]
            and response["id"]
            and response["id"] not in ids
            and raw not in bodies
            and (
                response["model"] == MODEL or response["model"].startswith(MODEL + "-")
            )
            and (index == len(rows) - 1 or response["status"] == "completed")
            and response["status"] in ("completed", "incomplete", "failed"),
            "B08 provider receipt",
        )
        end = row["end"]
        ids.add(response["id"])
        bodies.add(raw)
        usage = response["usage"]
        inp, out, cached = (
            usage["input_tokens"],
            usage["output_tokens"],
            usage["input_tokens_details"]["cached_tokens"],
        )
        require(
            all(type(n) is int and n >= 0 for n in (inp, out, cached))
            and cached <= inp
            and inp + out == usage["total_tokens"],
            "B08 usage",
        )
        report.append(
            dict(
                stage=stage,
                request=sha256(raw).hexdigest(),
                response_id=response["id"],
                requested=MODEL,
                returned=response["model"],
                status=response["status"],
                uncached=inp - cached,
                cached=cached,
                output=out,
                elapsed_ns=end - row["start"],
                estimate=usage_cost_usd(
                    model_id=MODEL,
                    input_tokens=inp,
                    output_tokens=out,
                    cached_tokens=cached,
                ),
            )
        )
    return report


@contextmanager
def capture(directory):
    """Guard one synchronous reader attempt, including errors swallowed by the SDK."""
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    rows = []
    lock = Lock()
    failed = False

    def deny(*args, **kwargs):
        nonlocal failed
        failed = True
        raise ValueError("B08 unexpected transport")

    def wrap(original):
        def send(transport, request):
            nonlocal failed
            if not lock.acquire(blocking=False):
                deny()
            try:
                if (
                    failed
                    or (rows and rows[-1]["response"]["status"] != "completed")
                    or request.method != "POST"
                    or str(request.url) != URL
                    or request.headers.get("x-stainless-retry-count") != "0"
                ):
                    deny()
                raw = request.content
                identify(raw, len(rows))
                if any(r["body"] == raw.hex() for r in rows):
                    deny()
                key = f"call-{len(rows) + 1}"
                row = dict(
                    method=request.method,
                    url=str(request.url),
                    body=raw.hex(),
                    retry=request.headers.get("x-stainless-retry-count"),
                    start=monotonic_ns(),
                )
                immutable_save(directory, key + "-request", row)
                rows.append(row)
                response = original(transport, request)
                try:
                    payload = response.read()
                    row.update(status=response.status_code, end=monotonic_ns())
                    immutable_save(
                        directory, key + "-receipt", dict(**row, payload=payload.hex())
                    )
                    row["response"] = json.loads(payload)
                    replay(rows)
                    return response
                except BaseException:
                    response.close()
                    raise
            except BaseException:
                failed = True
                raise
            finally:
                lock.release()

        return send

    with ExitStack() as stack:
        for cls in {httpx.HTTPTransport, httpx2.HTTPTransport}:
            stack.enter_context(
                patch.object(cls, "handle_request", wrap(cls.handle_request))
            )
        for cls in {httpx.AsyncHTTPTransport, httpx2.AsyncHTTPTransport}:
            stack.enter_context(patch.object(cls, "handle_async_request", deny))
        try:
            yield rows
        finally:
            immutable_save(directory, "rows", rows)
            immutable_save(
                directory, "transport", dict(failed=failed, requests=len(rows))
            )
        require(not failed and rows, "B08 incomplete transport")


def readback(directory):
    """Bind the ordered summary to every private request and raw receipt."""
    rows = json.loads((directory / "rows.json").read_text())
    state = json.loads((directory / "transport.json").read_text())
    require(
        state["failed"] is False and state["requests"] == len(rows),
        "B08 failed transport",
    )
    files = {"rows.json", "transport.json"}
    for index, row in enumerate(rows, 1):
        key = f"call-{index}"
        req, res = key + "-request.json", key + "-receipt.json"
        files.update((req, res))
        request = json.loads((directory / req).read_text())
        receipt = json.loads((directory / res).read_text())
        payload = json.loads(bytes.fromhex(receipt.pop("payload")))
        require(
            set(request) == {"method", "url", "body", "retry", "start"}
            and set(receipt) == set(request) | {"status", "end"}
            and request.items() <= receipt.items()
            and dict(**receipt, response=payload) == row,
            "B08 wire drift",
        )
    require({p.name for p in directory.iterdir()} == files, "B08 wire inventory")
    return replay(rows)
