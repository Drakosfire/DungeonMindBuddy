"""Research-only semantic comparison. No provider construction until admission."""

from hashlib import sha256
import json
import os
from pathlib import Path
import time
from uuid import uuid4

import openai

from .proposals import INSTRUCTIONS, Proposal, bind, fields

MODELS = ("gpt-6-luna", "gpt-6.1-terra", "gpt-6.2-sol")
URL = "https://api.openai.com/v1"
TIMEOUT = 180
SETTINGS = dict(
    store=False,
    instructions=INSTRUCTIONS,
    max_output_tokens=12000,
    text=dict(
        format=dict(
            type="json_schema",
            name="character",
            strict=True,
            schema=Proposal.model_json_schema(),
        )
    ),
)
CONFIG = dict(
    body=SETTINGS, url=URL, timeout=TIMEOUT, retries=0, sdk=openai.__version__
)


def fingerprint():
    return sha256(json.dumps(CONFIG, sort_keys=True).encode()).hexdigest()


class Model:
    def __init__(self, name, folder: Path):
        if name not in MODELS:
            raise ValueError("Unknown interpreter")
        self.name = name
        self.folder = folder
        self.client = None
        self.probe_path = None

    def probe(self, record):
        self.client = openai.OpenAI(
            api_key=os.environ["OPENAI_API_KEY"],
            base_url=CONFIG["url"],
            timeout=CONFIG["timeout"],
            max_retries=CONFIG["retries"],
        )
        path = self.folder / "probes"
        path.mkdir(mode=0o700, exist_ok=True)
        self.probe_path = path / (uuid4().hex + ".json")
        result = self(record)
        self.probe_path.write_text(json.dumps(result))
        if result["status"] != "ok":
            return dict(route=0, grounded=0)
        reading = result["proposal"]["interpretation"]
        return dict(
            route=int(result["returned"] == self.name),
            grounded=int(
                any(
                    e["label"] == "Beacon"
                    and any(
                        f["value"] in (7, "7") and "7" in f["printed"]
                        for f in e["facts"]
                    )
                    for e in reading["entries"]
                )
            ),
        )

    def __call__(self, record):
        if self.client is None:
            raise ValueError("Missing construction")
        request = dict(
            **CONFIG["body"],
            model=self.name,
            input=json.dumps(fields(record), ensure_ascii=False),
        )
        start = time.monotonic()
        result = dict(
            requested=self.name, settings=fingerprint(), cost=None, usage=None
        )
        try:
            response = self.client.responses.create(**request)
        except openai.APIError as error:
            status = (
                "timeout" if isinstance(error, openai.APITimeoutError) else "failed"
            )
            result.update(
                status=status,
                reason=type(error).__name__,
                http=getattr(error, "status_code", None),
            )
            return result
        finally:
            result["seconds"] = time.monotonic() - start
        result.update(
            returned=response.model,
            provider_status=response.status,
            raw=response.output_text,
        )
        usage = response.usage
        if usage is not None:
            cached = getattr(
                getattr(usage, "input_tokens_details", None), "cached_tokens", None
            )
            total = getattr(usage, "input_tokens", None)
            result["usage"] = dict(
                uncached=total - cached
                if total is not None and cached is not None
                else None,
                cached=cached,
                output=getattr(usage, "output_tokens", None),
            )
            if cached is None:
                result["usage"]["input"] = total
        if response.model != self.name:
            result.update(status="route-mismatch")
        elif response.status != "completed":
            result.update(status="failed")
        elif not result["raw"]:
            result.update(status="refused")
        else:
            try:
                proposal = Proposal.model_validate_json(result["raw"])
                reading = bind(record, proposal, self.name, result["settings"])
                result.update(
                    status="ok", proposal=reading.model_dump(mode="json", by_alias=True)
                )
            except ValueError as error:
                result.update(status="invalid", reason=type(error).__name__)
        return result
