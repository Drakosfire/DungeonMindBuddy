"""Unit tests for ``scripts/review_external_pr.py`` parsing helpers."""

from __future__ import annotations

import pytest

from scripts.review_external_pr import build_parser, parse_passed_count_from_tail


def test_parse_passed_count_from_tail_pytest_summary() -> None:
    tail = (
        "....                                                                     [100%]\n"
        "============================= 17 passed, 2 warnings in 0.42s =============================\n"
    )
    assert parse_passed_count_from_tail(tail) == 17


def test_parse_passed_count_from_tail_failed_and_passed() -> None:
    tail = "=========================== short test summary info ============================\nFAILED tests/x.py::t - assert 0\n======================== 2 failed, 15 passed in 1.0s =========================\n"
    assert parse_passed_count_from_tail(tail) == 15


def test_parse_passed_count_from_tail_none_when_missing() -> None:
    assert parse_passed_count_from_tail("no pytest summary here\n") is None


def test_parse_passed_count_from_tail_last_match_wins() -> None:
    tail = "3 passed\nlater: 9 passed\n"
    assert parse_passed_count_from_tail(tail) == 9


def test_verify_requires_explicit_commands() -> None:
    parser = build_parser()
    with pytest.raises(SystemExit) as error:
        parser.parse_args(["verify", "12"])
    assert error.value.code == 2

    args = parser.parse_args(["verify", "12", "--command", "pytest -q", "--command", "git status"])
    assert args.command == ["pytest -q", "git status"]


if __name__ == "__main__":
    pytest.main([__file__, "-q"])
