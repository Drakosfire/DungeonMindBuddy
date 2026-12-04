"""Shared extraction client for the saved-packet rules graph pilot."""

import asyncio
import json
from pathlib import Path

from generationengine import GenerationClient
from generationengine.types import ProviderRoute, TextRequest

from evals.rules_pilot_provider import RulesPilotProvider
from evals.rules_pilot_spend import PILOT_ROUTES, PilotSpend, route_identity
from graph_memory.extraction.category_candidate_graph_schema import (
    category_pass_text_format,
    category_pass_text_format_for_spec,
)


class RulesPilotRunner:
    """Keep prompt construction with the caller and accounting at dispatch."""

    def __init__(
        self, *, spend: PilotSpend, arm: str, api_key: str,
        receipt: Path,
    ):
        if not isinstance(spend, PilotSpend) or not api_key.strip() or not arm:
            raise ValueError("pilot requires a funded ledger, API key and arm")
        self.spend = spend
        self.arm = arm
        self.api_key = api_key
        self.receipt = receipt

    def run_pass(self, pass_name, *, model_id, instructions, user_content, pass_spec=None):
        if model_id != self.spend.tariff.model:
            raise ValueError("pilot profile must select the model in its ledger")
        fmt = (
            category_pass_text_format_for_spec(pass_spec) if pass_spec
            else category_pass_text_format(pass_name)
        )["format"]
        kind = getattr(pass_spec, "kind", None)
        stage = "edge" if kind == "edge" or pass_name == "edge_pass" else "object"
        return self.extract(
            stage, instructions=instructions, user_content=user_content, output_format=fmt,
        )

    def extract(self, stage, *, instructions, user_content, output_format=None):
        with self.receipt.open("a", encoding="utf-8") as receipt:
            return asyncio.run(self._extract(
                stage, instructions, user_content, output_format, receipt,
            ))

    async def _extract(self, stage, instructions, user_content, fmt, receipt):
        model = self.spend.tariff.model
        route = PILOT_ROUTES[model]
        request = TextRequest(
            provider="openrouter", model=model,
            provider_route=ProviderRoute(
                order=(route.endpoint,), allow_fallbacks=False, require_parameters=True,
            ),
            system_prompt=instructions, user_prompt=user_content,
            temperature=None, reasoning_effort=route.reasoning,
            max_transport_retries=0, max_conformance_retries=0, deadline_ms=120_000,
            json_object=fmt is None, json_schema=fmt["schema"] if fmt else None,
            schema_name=fmt["name"] if fmt else None,
        )
        provider = RulesPilotProvider(
            spend=self.spend, arm=self.arm, stage=stage, api_key=self.api_key,
        )
        record = {"arm": self.arm, "pass": stage, "requested_model": model,
                  "pilot_route": route_identity(model)}
        try:
            result = await GenerationClient(
                text_providers={"openrouter": provider},
            ).generate_text(request)
            observation = result.observation
            record.update(observation.model_dump(mode="json"))
            output = result.parsed if result.parsed is not None else json.loads(result.text or "")
            if not isinstance(output, dict):
                raise ValueError("pilot extraction expected a JSON object")
            return {
                "parsed": output, "raw_text": result.text,
                "usage": {
                    "input_tokens": observation.input_tokens,
                    "cached_tokens": observation.cached_input_tokens,
                    "output_tokens": observation.output_tokens,
                },
                "cost_usd": observation.cost_usd,
                "elapsed_ms": observation.latency_ms,
                "response_id": observation.provider_response_id,
            }
        except Exception as exc:
            observation = getattr(exc, "observation", None)
            if observation is not None:
                record.update(observation.model_dump(mode="json"))
            record.update({
                key: value for key, value in provider.reported_usage.items()
                if value is not None and record.get(key) is None
            })
            record["error_type"] = type(exc).__name__
            raise
        finally:
            total = record.get("input_tokens")
            cached = record.get("cached_input_tokens")
            record["uncached_input_tokens"] = (
                total - cached if total is not None and cached is not None else None
            )
            try:
                receipt.write(json.dumps(record) + "\n")
            finally:
                await provider.aclose()
