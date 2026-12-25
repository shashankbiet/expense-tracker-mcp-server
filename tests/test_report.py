from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.adapters.supabase.report_repository import SupabaseReportRepository


class _FakeResponse:
    def __init__(self, data):
        self.data = data


class _FakeQueryBuilder:
    def __init__(self, responses):
        self._responses = responses
        self.operations = []

    def select(self, columns="*"):
        self.operations.append(("select", columns))
        return self

    def eq(self, column, value):
        self.operations.append(("eq", column, value))
        return self

    def gte(self, column, value):
        self.operations.append(("gte", column, value))
        return self

    def lte(self, column, value):
        self.operations.append(("lte", column, value))
        return self

    def execute(self):
        return _FakeResponse(self._responses.pop(0))


class _FakeClient:
    def __init__(self, responses):
        self._responses = responses
        self.queries: list[_FakeQueryBuilder] = []

    def table(self, name):
        assert name == "expenses"
        query = _FakeQueryBuilder(self._responses)
        self.queries.append(query)
        return query


def _rows() -> list[dict]:
    return [
        {
            "amount": "100.00",
            "spent_at": "2026-12-20",
            "category_id": 1,
            "categories": {"name": "Food"},
        },
        {
            "amount": "25.50",
            "spent_at": "2026-12-20",
            "category_id": 1,
            "categories": {"name": "Food"},
        },
        {
            "amount": "10.00",
            "spent_at": "2026-12-21",
            "category_id": None,
            "categories": None,
        },
    ]


def test_summarize_by_category_groups_and_sorts() -> None:
    client = _FakeClient([_rows()])
    repo = SupabaseReportRepository(client)
    summary = repo.summarize_by_category("user-1")

    assert len(summary) == 2
    assert summary[0].category_name == "Food"
    assert summary[0].total_amount == Decimal("125.50")
    assert summary[0].expense_count == 2
    assert summary[1].category_name == "Uncategorized"


def test_summarize_by_day_groups_by_date() -> None:
    client = _FakeClient([_rows()])
    repo = SupabaseReportRepository(client)
    summary = repo.summarize_by_day("user-1")

    assert [item.spent_at for item in summary] == [
        date(2026, 12, 20),
        date(2026, 12, 21),
    ]
    assert summary[0].total_amount == Decimal("125.50")
    assert summary[0].expense_count == 2


def test_totals_returns_total_and_count_with_filters() -> None:
    client = _FakeClient([_rows()])
    repo = SupabaseReportRepository(client)
    totals = repo.totals(
        "user-1",
        start_date=date(2026, 12, 1),
        end_date=date(2026, 12, 31),
    )
    assert totals.total_amount == Decimal("135.50")
    assert totals.expense_count == 3

    operations = client.queries[0].operations
    assert ("eq", "user_id", "user-1") in operations
    assert ("gte", "spent_at", "2026-12-01") in operations
    assert ("lte", "spent_at", "2026-12-31") in operations
