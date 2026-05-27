"""Tests for trading calendar."""

from __future__ import annotations

from datetime import date

from quanta.data.calendar import is_trading_day, next_trading_day, prev_trading_day, trading_days_between


def test_is_trading_day() -> None:
    # Monday
    assert is_trading_day(date(2024, 6, 3))
    # Saturday
    assert not is_trading_day(date(2024, 6, 1))
    # Sunday
    assert not is_trading_day(date(2024, 6, 2))


def test_next_trading_day() -> None:
    # Friday -> Monday
    assert next_trading_day(date(2024, 6, 7)) == date(2024, 6, 10)
    # Thursday -> Friday
    assert next_trading_day(date(2024, 6, 6)) == date(2024, 6, 7)


def test_prev_trading_day() -> None:
    # Monday -> Friday
    assert prev_trading_day(date(2024, 6, 3)) == date(2024, 5, 31)
    # Tuesday -> Monday
    assert prev_trading_day(date(2024, 6, 4)) == date(2024, 6, 3)


def test_trading_days_between() -> None:
    # Mon-Fri = 5 trading days
    count = trading_days_between(date(2024, 6, 3), date(2024, 6, 7))
    assert count == 5
    # Mon-Mon = 1 trading day
    count = trading_days_between(date(2024, 6, 3), date(2024, 6, 3))
    assert count == 1
