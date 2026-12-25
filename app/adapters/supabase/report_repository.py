from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from app.adapters.supabase.protocols import SupabaseClient
from app.interfaces.report_repository import ReportRepository
from app.models.report import (
    CategorySummaryReport,
    DaySummaryReport,
    ExpenseTotalsReport,
)

EXPENSE_TABLE = "expenses"
EXPENSE_SELECT_COLUMNS = "amount, spent_at, category_id, categories(name)"
EXPENSE_USER_ID_COLUMN = "user_id"
EXPENSE_SPENT_AT_COLUMN = "spent_at"


class SupabaseReportRepository(ReportRepository):
    def __init__(self, client: SupabaseClient) -> None:
        self._client = client

    def summarize_by_category(
        self,
        user_id: str,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> list[CategorySummaryReport]:
        rows = self._expense_rows(user_id, start_date=start_date, end_date=end_date)
        grouped: dict[tuple[int | None, str], tuple[Decimal, int]] = {}

        for row in rows:
            category_id = self._category_id(row)
            category_name = self._category_name(row)
            amount = self._amount(row)
            key = (category_id, category_name)
            running_total, running_count = grouped.get(key, (Decimal("0"), 0))
            grouped[key] = (running_total + amount, running_count + 1)

        summaries = [
            CategorySummaryReport(
                category_id=category_id,
                category_name=category_name,
                total_amount=total,
                expense_count=count,
            )
            for (category_id, category_name), (total, count) in grouped.items()
        ]
        return sorted(
            summaries, key=lambda item: (-item.total_amount, item.category_name)
        )

    def summarize_by_day(
        self,
        user_id: str,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> list[DaySummaryReport]:
        rows = self._expense_rows(user_id, start_date=start_date, end_date=end_date)
        grouped: dict[date, tuple[Decimal, int]] = {}

        for row in rows:
            spent_at = self._spent_at(row)
            amount = self._amount(row)
            running_total, running_count = grouped.get(spent_at, (Decimal("0"), 0))
            grouped[spent_at] = (running_total + amount, running_count + 1)

        return [
            DaySummaryReport(spent_at=spent_at, total_amount=total, expense_count=count)
            for spent_at, (total, count) in sorted(grouped.items())
        ]

    def totals(
        self,
        user_id: str,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> ExpenseTotalsReport:
        rows = self._expense_rows(user_id, start_date=start_date, end_date=end_date)
        total_amount = Decimal("0")
        for row in rows:
            total_amount += self._amount(row)
        return ExpenseTotalsReport(total_amount=total_amount, expense_count=len(rows))

    def _expense_rows(
        self,
        user_id: str,
        *,
        start_date: date | None,
        end_date: date | None,
    ) -> list[dict[str, Any]]:
        query = self._client.table(EXPENSE_TABLE).select(EXPENSE_SELECT_COLUMNS)
        query = query.eq(EXPENSE_USER_ID_COLUMN, user_id)
        if start_date is not None:
            query = query.gte(EXPENSE_SPENT_AT_COLUMN, start_date.isoformat())
        if end_date is not None:
            query = query.lte(EXPENSE_SPENT_AT_COLUMN, end_date.isoformat())
        response = query.execute()
        return self._rows(response.data)

    @staticmethod
    def _rows(data: Any) -> list[dict[str, Any]]:
        if data is None:
            return []
        if not isinstance(data, list):
            raise RuntimeError("Unexpected Supabase response type for report rows")

        rows: list[dict[str, Any]] = []
        for item in data:
            if not isinstance(item, dict):
                raise RuntimeError("Unexpected report row shape from Supabase")
            rows.append(item)
        return rows

    @staticmethod
    def _amount(row: dict[str, Any]) -> Decimal:
        amount_value = row.get("amount")
        try:
            return Decimal(str(amount_value))
        except (InvalidOperation, TypeError, ValueError) as exc:
            raise ValueError("Report row has invalid amount") from exc

    @staticmethod
    def _spent_at(row: dict[str, Any]) -> date:
        value = row.get("spent_at")
        if isinstance(value, date):
            return value
        if isinstance(value, str):
            return date.fromisoformat(value)
        raise ValueError("Report row has invalid spent_at")

    @staticmethod
    def _category_id(row: dict[str, Any]) -> int | None:
        value = row.get("category_id")
        if value is None:
            return None
        if isinstance(value, int):
            return value
        raise ValueError("Report row has invalid category_id")

    @staticmethod
    def _category_name(row: dict[str, Any]) -> str:
        categories = row.get("categories")
        if categories is None:
            return "Uncategorized"
        if isinstance(categories, dict):
            name = categories.get("name")
            if isinstance(name, str) and name.strip():
                return name.strip()
            return "Uncategorized"
        raise ValueError("Report row has invalid categories relation")
