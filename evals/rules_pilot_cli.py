"""Host-side configuration shared by both paid pilot entry points."""

import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from evals.rules_pilot_runner import RulesPilotRunner
from evals.rules_pilot_spend import DEEPSEEK_FLASH, PILOT_ROUTES, PilotSpend, PilotTariff, route_identity


def add_paid_arguments(parser):
    parser.add_argument("--packets", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--arm", choices=("control", "candidate"), required=True)
    parser.add_argument("--ledger", type=Path, required=True)
    budget = parser.add_mutually_exclusive_group(required=True)
    budget.add_argument("--cap", type=int)
    budget.add_argument("--no-cap", action="store_true", help="Record usage without a cumulative dollar limit")
    parser.add_argument("--model", choices=tuple(PILOT_ROUTES), default=DEEPSEEK_FLASH)
    for name in ("input-tokens-ceiling", "input-rate", "output-rate"):
        parser.add_argument(f"--{name}", type=int, required=True)


def pilot_runner(args, receipt):
    if args.input_tokens_ceiling < PILOT_ROUTES[args.model].context_tokens:
        raise ValueError("input reservation must cover the pinned route's full context")
    spend = PilotSpend(
        args.ledger, cap=args.cap,
        tariff=PilotTariff(
            args.model, args.input_tokens_ceiling, args.input_rate, args.output_rate,
        ),
    )
    return RulesPilotRunner(
        spend=spend, arm=args.arm, api_key=os.environ.get("OPENROUTER_API_KEY", ""),
        receipt=receipt,
    )



def claim_output_route(directory: Path, model: str) -> None:
    """Bind first dispatch and later retries to the same route."""
    directory.mkdir(parents=True, exist_ok=True)
    marker = directory / ".rules-pilot-route.json"
    identity = route_identity(model)
    if not marker.exists():
        if any(directory.glob("*.provider.jsonl")) or any(directory.glob("*/*.provider.jsonl")):
            if not marker.exists():
                raise ValueError("Provider receipts have no route marker. Use a fresh output directory.")
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=directory) as pending:
            json.dump(identity, pending)
            pending.flush()
            try:
                os.link(pending.name, marker)
            except FileExistsError:
                pass
    if json.loads(marker.read_text()) != identity:
        raise ValueError("Output directory uses another extraction route. Use a fresh output directory.")
