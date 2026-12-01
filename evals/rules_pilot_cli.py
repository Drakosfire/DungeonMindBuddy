"""Host-side configuration shared by both paid pilot entry points."""

import os
from pathlib import Path

from evals.rules_pilot_runner import RulesPilotRunner
from evals.rules_pilot_provider import PILOT_CONTEXT_TOKENS
from evals.rules_pilot_spend import DEEPSEEK_FLASH, PilotSpend, PilotTariff


def add_paid_arguments(parser):
    parser.add_argument("--packets", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--arm", choices=("control", "candidate"), required=True)
    parser.add_argument("--ledger", type=Path, required=True)
    budget = parser.add_mutually_exclusive_group(required=True)
    budget.add_argument("--cap", type=int)
    budget.add_argument("--no-cap", action="store_true", help="Record usage without a cumulative dollar limit")
    for name in ("input-tokens-ceiling", "input-rate", "output-rate", "max-output-tokens"):
        parser.add_argument(f"--{name}", type=int, required=True)


def pilot_runner(args, receipt):
    if args.input_tokens_ceiling < PILOT_CONTEXT_TOKENS:
        raise ValueError("input reservation must cover the pinned route's full context")
    spend = PilotSpend(
        args.ledger, cap=args.cap,
        tariff=PilotTariff(
            DEEPSEEK_FLASH, args.input_tokens_ceiling, args.input_rate, args.output_rate,
        ),
    )
    return RulesPilotRunner(
        spend=spend, arm=args.arm, api_key=os.environ.get("OPENROUTER_API_KEY", ""),
        max_output_tokens=args.max_output_tokens, receipt=receipt,
    )
