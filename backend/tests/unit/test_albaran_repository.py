"""Unit tests for albarán repository helpers (no DB required)."""

from datetime import date

from app.repositories.albaran_repository import month_bounds


def test_month_bounds_mid_year():
    assert month_bounds(3, 2026) == (date(2026, 3, 1), date(2026, 4, 1))


def test_month_bounds_december_rolls_over_year():
    assert month_bounds(12, 2026) == (date(2026, 12, 1), date(2027, 1, 1))


def test_month_bounds_january():
    assert month_bounds(1, 2026) == (date(2026, 1, 1), date(2026, 2, 1))
