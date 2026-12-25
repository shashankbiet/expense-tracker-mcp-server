from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from app.interfaces.report_repository import ReportRepository
from app.models.report import (
    CategorySummaryReport,
    DaySummaryReport,
    ExpenseTotalsReport,
)


class ReportService:
    def __init__(self, repository: ReportRepository) -> None:
        self._repository = repository

    def summarize_by_category(
        self,
        user_id: str,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> Sequence[CategorySummaryReport]:
        normalized_user_id = self._normalized_user_id(user_id)
        self._validate_date_range(start_date, end_date)
        return self._repository.summarize_by_category(
            normalized_user_id,
            start_date=start_date,
            end_date=end_date,
        )

    def summarize_by_day(
        self,
        user_id: str,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> Sequence[DaySummaryReport]:
        normalized_user_id = self._normalized_user_id(user_id)
        self._validate_date_range(start_date, end_date)
        return self._repository.summarize_by_day(
            normalized_user_id,
            start_date=start_date,
            end_date=end_date,
        )

    def totals(
        self,
        user_id: str,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> ExpenseTotalsReport:
        normalized_user_id = self._normalized_user_id(user_id)
        self._validate_date_range(start_date, end_date)
        return self._repository.totals(
            normalized_user_id,
            start_date=start_date,
            end_date=end_date,
        )

    @staticmethod
    def _normalized_user_id(user_id: str) -> str:
        normalized_user_id = user_id.strip()
        if not normalized_user_id:
            raise ValueError("user_id cannot be empty")
        return normalized_user_id

    @staticmethod
    def _validate_date_range(start_date: date | None, end_date: date | None) -> None:
        if start_date is not None and end_date is not None and start_date > end_date:
            raise ValueError("start_date cannot be after end_date")
