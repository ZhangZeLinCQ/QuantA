"""Trading calendar utilities for A-share market."""

from __future__ import annotations

from datetime import date, timedelta


_WEEKDAY = 0  # Monday
_WEEKEND = {5, 6}  # Saturday, Sunday


def is_trading_day(d: date) -> bool:
    """Check if a date is a trading day (weekday, no holiday check)."""
    return d.weekday() not in _WEEKEND


def next_trading_day(d: date) -> date:
    """Return the next trading day after the given date."""
    d = d + timedelta(days=1)
    while d.weekday() in _WEEKEND:
        d += timedelta(days=1)
    return d


def prev_trading_day(d: date) -> date:
    """Return the previous trading day before the given date."""
    d = d - timedelta(days=1)
    while d.weekday() in _WEEKEND:
        d -= timedelta(days=1)
    return d


def trading_days_between(start: date, end: date) -> int:
    """Count trading days between start and end (inclusive of both)."""
    count = 0
    d = start
    while d <= end:
        if is_trading_day(d):
            count += 1
        d += timedelta(days=1)
    return count


def iter_trading_days(start: date, end: date):
    """Yield trading days between start and end (inclusive)."""
    d = start
    while d <= end:
        if is_trading_day(d):
            yield d
        d += timedelta(days=1)
