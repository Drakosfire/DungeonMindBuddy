from concurrent.futures import ThreadPoolExecutor

import pytest

from evals.rules_pilot_spend import (
    DEEPSEEK_FLASH,
    PilotSpend,
    PilotTariff,
    SpendLimitExceeded,
)


def test_reservations_cover_both_arms_and_retries(tmp_path):
    ledger = tmp_path / "spend.sqlite"
    tariff = PilotTariff(DEEPSEEK_FLASH, 10, 1, 2)

    def attempt(index):
        worker = PilotSpend(ledger, cap=44, tariff=tariff)
        try:
            return worker.reserve(arm=str(index % 2), stage="mechanics", max_output_tokens=6)
        except SpendLimitExceeded:
            return None

    with ThreadPoolExecutor(max_workers=8) as workers:
        reservations = [item for item in workers.map(attempt, range(16)) if item is not None]
    assert len(reservations) == 2
    guard = PilotSpend(ledger, cap=44, tariff=tariff)
    assert attempt(17) is None
    guard.settle(reservations[0], actual_bill=0)
    assert attempt(18) is not None
    assert attempt(19) is None
    with pytest.raises(ValueError):
        guard.settle(reservations[0], actual_bill=0)


def test_overrun_is_persisted_and_blocks_other_workers(tmp_path):
    ledger = tmp_path / "spend.sqlite"
    tariff = PilotTariff(DEEPSEEK_FLASH, 10, 1, 2)
    guard = PilotSpend(ledger, cap=100, tariff=tariff)
    worker = PilotSpend(ledger, cap=100, tariff=tariff)
    reservation = guard.reserve(arm="candidate", stage="mechanics", max_output_tokens=6)
    with pytest.raises(SpendLimitExceeded, match="exceeded its reservation"):
        guard.settle(reservation, actual_bill=45)
    with pytest.raises(ValueError, match="settled"):
        worker.settle(reservation, actual_bill=0)
    for instance in (worker, PilotSpend(ledger, cap=100, tariff=tariff)):
        with pytest.raises(SpendLimitExceeded, match="exceeded its reservation"):
            instance.reserve(arm="control", stage="edge", max_output_tokens=6)


def test_invalid_route_cap_tariff_and_output_limit_refuse_reservation(tmp_path):
    ledger = tmp_path / "spend.sqlite"
    with pytest.raises(ValueError):
        PilotTariff("", 10, 1, 2)
    with pytest.raises(ValueError):
        PilotTariff(DEEPSEEK_FLASH, 10, 0, 2)
    tariff = PilotTariff(DEEPSEEK_FLASH, 10, 1, 2)
    with pytest.raises(ValueError):
        PilotSpend(ledger, cap=0, tariff=tariff)
    guard = PilotSpend(ledger, cap=44, tariff=tariff)
    with pytest.raises(ValueError):
        PilotSpend(ledger, cap=45, tariff=tariff)
    with pytest.raises(ValueError):
        guard.reserve(arm="control", stage="edge", max_output_tokens=0)


def test_uncapped_development_keeps_shared_accounting(tmp_path):
    ledger = tmp_path / "uncapped.sqlite"
    tariff = PilotTariff(DEEPSEEK_FLASH, 10, 1, 2)
    control = PilotSpend(ledger, cap=None, tariff=tariff)
    candidate = PilotSpend(ledger, cap=None, tariff=tariff)
    first = control.reserve(arm="control", stage="edge", max_output_tokens=5)
    second = candidate.reserve(arm="candidate", stage="edge", max_output_tokens=5)
    assert first != second
    candidate.settle(second, actual_bill=18)
    with pytest.raises(ValueError, match="same cap"):
        PilotSpend(ledger, cap=20, tariff=tariff)
    with pytest.raises(SpendLimitExceeded, match="exceeded its reservation"):
        control.settle(first, actual_bill=21)
    with pytest.raises(SpendLimitExceeded, match="exceeded its reservation"):
        candidate.reserve(arm="candidate", stage="edge", max_output_tokens=5)
