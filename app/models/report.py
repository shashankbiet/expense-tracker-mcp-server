from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class CategorySummaryReport:
    total_amount: Decimal
    expense_count: int
    category_name: str
    category_id: int | None = None


@dataclass(frozen=True, slots=True)
class DaySummaryReport:
    spent_at: date
    total_amount: Decimal
    expense_count: int


@dataclass(frozen=True, slots=True)
class ExpenseTotalsReport:
    total_amount: Decimal
    expense_count: int
