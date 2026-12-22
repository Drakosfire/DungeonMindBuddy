"""First-attempt transport and offline playback for the four current planner cases."""

from contextlib import closing
from hashlib import sha256
import json
from time import monotonic_ns
import httpx
from evals.buddy_benchmark.artifacts import immutable_save
from .inventory import require

MODEL = "gpt-5.4-mini"
URL = "https://api.openai.com/v1/responses"
LIMIT = 28


class PlannerWire(httpx.BaseTransport):
    def __init__(self, folder, prompt, instructions, tools, *, live=None):
        self.folder = folder
        self.prompt = prompt
        self.instructions = instructions
        self.tools = tools
        self.live = live
        self.calls = []
        self.previous = None
        self.used = 0
        self.blocked = False

    def handle_request(self, request):
        try:
            return self.record(request)
        except BaseException:
            self.blocked = True
            raise

    def record(self, request):
        from src.agent.planner import (
            STATBLOCK_VIA_RESPONSES_SYSTEM,
            planner_turn_text_format,
        )
        from llm.planner_pricing import usage_cost_usd

        i = len(self.calls)
        require(
            not self.blocked
            and i < LIMIT
            and str(request.url) == URL
            and request.method == "POST"
            and request.headers.get("x-stainless-retry-count") == "0",
            "B07 call boundary",
        )
        body = json.loads(request.content)
        require(body["model"] == MODEL, "B07 model")
        payload = body["input"]
        stat = body["instructions"] == STATBLOCK_VIA_RESPONSES_SYSTEM
        if stat:
            require(
                self.previous
                and self.used < 2
                and set(body) == {"model", "input", "instructions"}
                and len(payload) == 1
                and payload[0]
                == dict(type="message", role="user", content=payload[0]["content"]),
                "B07 statblock",
            )
            self.used += 1
        else:
            expected = dict(
                model=MODEL,
                input=payload,
                instructions=self.instructions,
                tools=self.tools,
                tool_choice="auto",
                truncation="auto",
                text=planner_turn_text_format(),
            )
            if self.previous:
                expected["previous_response_id"] = self.previous
                require(
                    payload
                    and all(p["type"] == "function_call_output" for p in payload),
                    "B07 continuation",
                )
            else:
                expected["input"] = [
                    dict(type="message", role="user", content=self.prompt)
                ]
            require(i - self.used < 26 and expected == body, "B07 planner input")
        key = f"call-{i:02}"
        raw = request.content.hex()
        if self.live is not None:
            immutable_save(self.folder, key + "-request", raw)
            start = monotonic_ns()
            with closing(self.live.handle_request(request)) as response:
                row = dict(
                    start=start,
                    body=response.read().hex(),
                    status=response.status_code,
                    end=monotonic_ns(),
                )
            immutable_save(self.folder, key, row)
        else:
            require(
                json.loads((self.folder / (key + "-request.json")).read_text()) == raw,
                "B07 changed replay request",
            )
            row = json.loads((self.folder / (key + ".json")).read_text())
        data = bytes.fromhex(row["body"])
        reply = json.loads(data)
        require(
            row["status"] == 200
            and row["start"] < row["end"]
            and (not i or self.calls[-1]["end"] <= row["start"])
            and reply["status"] == "completed"
            and reply["id"]
            and reply["id"] not in [r["id"] for r in self.calls]
            and (reply["model"] == MODEL or reply["model"].startswith(MODEL + "-")),
            "B07 response",
        )
        usage = reply["usage"]
        inp, out, cached = (
            usage["input_tokens"],
            usage["output_tokens"],
            usage["input_tokens_details"]["cached_tokens"],
        )
        require(
            all(type(n) is int and n >= 0 for n in (inp, out, cached))
            and cached <= inp
            and usage["total_tokens"] == inp + out,
            "B07 usage",
        )
        price = usage_cost_usd(
            model_id=MODEL, input_tokens=inp, output_tokens=out, cached_tokens=cached
        )
        self.calls.append(
            dict(
                request=sha256(request.content).hexdigest(),
                id=reply["id"],
                start=row["start"],
                end=row["end"],
                stat=stat,
                model=reply["model"],
                input=inp,
                output=out,
                cached=cached,
                usd=price["total_usd"],
            )
        )
        if not stat:
            self.previous = reply["id"]
        return httpx.Response(
            200, content=data, headers={"content-type": "application/json"}
        )

    def close(self):
        if self.live is not None:
            self.live.close()
