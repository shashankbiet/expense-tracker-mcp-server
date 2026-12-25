from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Protocol

from app.models.report import (
    CategorySummaryReport,
    DaySummaryReport,
    ExpenseTotalsReport,
)


class ReportRepository(Protocol):
    def summarize_by_category(
        self,
        user_id: str,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> Sequence[CategorySummaryReport]:
        """Return expense totals grouped by category."""

    def summarize_by_day(
        self,
        user_id: str,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> Sequence[DaySummaryReport]:
        """Return expense totals grouped by day."""

    def totals(
        self,
        user_id: str,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> ExpenseTotalsReport:
        """Return total amount and count for expenses in range."""
