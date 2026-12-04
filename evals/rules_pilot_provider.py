"""Guard each OpenRouter attempt made by a rules ingestion evaluation."""

from decimal import Decimal, ROUND_CEILING

from generationengine.providers.openrouter_text import OpenRouterTextProvider, ProviderError

from evals.rules_pilot_spend import PILOT_ROUTES, PilotSpend

PILOT_STAGES = frozenset(("object", "edge", "mechanics", "continuation"))


class RulesPilotProvider(OpenRouterTextProvider):
    """Scope accounting to one arm and pass, including engine-level retries."""

    def __init__(self, *, spend: PilotSpend, arm: str, stage: str, api_key: str):
        if not isinstance(spend, PilotSpend) or not arm or stage not in PILOT_STAGES:
            raise ValueError("rules pilot requires a ledger, an arm, and a known pass")
        super().__init__(api_key=api_key)
        self.spend = spend
        self.arm = arm
        self.stage = stage
        self.reported_usage = {}

    async def generate(self, call):
        route = call.provider_route
        model = self.spend.tariff.model
        selected = PILOT_ROUTES[model]
        if (
            call.model != model
            or route is None
            or tuple(route.order) != (selected.endpoint,)
            or route.allow_fallbacks
            or not route.require_parameters
            or call.reasoning_effort != selected.reasoning
        ):
            raise ValueError("rules pilot requires the selected pinned route")
        reservation = self.spend.reserve(
            arm=self.arm, stage=self.stage,
        )
        try:
            result = await super().generate(call)
        except ProviderError as exc:
            self._settle_reported_charge(reservation, exc)
            raise
        self._settle_reported_charge(reservation, result)
        if result.response_model != model:
            raise ValueError("provider response did not identify the selected pinned model")
        return result

    def _settle_reported_charge(self, reservation, response):
        self.reported_usage = {
            field: getattr(response, field, None)
            for field in (
                "response_model", "provider_response_id", "input_tokens",
                "cached_input_tokens", "output_tokens", "cost_usd", "pricing_source",
            )
        }
        if response.cost_usd is not None and (
            response.pricing_source == "provider_reported:openrouter.usage.cost"
        ):
            bill = Decimal(str(response.cost_usd)) * 1_000_000_000
            self.spend.settle(
                reservation, actual_bill=int(bill.to_integral_value(rounding=ROUND_CEILING)),
            )

    async def stream(self, call):
        raise RuntimeError("rules pilot provider supports guarded non-streaming calls only")

    def _request_kwargs(self, call, *, streaming=False):
        kwargs = super()._request_kwargs(call, streaming=streaming)
        # OpenRouter's routing price filter is USD per million tokens.
        kwargs["extra_body"]["provider"]["max_price"] = {
            "prompt": self.spend.tariff.input_rate / 1_000,
            "completion": self.spend.tariff.output_rate / 1_000,
        }
        return kwargs
