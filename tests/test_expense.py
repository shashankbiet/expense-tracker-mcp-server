from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from app.adapters.supabase.expense_repository import SupabaseExpenseRepository
from app.models.expense import Expense, ExpenseCreate, ExpenseUpdate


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

    def order(self, column, desc=False):
        self.operations.append(("order", column, desc))
        return self

    def limit(self, size):
        self.operations.append(("limit", size))
        return self

    def insert(self, values):
        self.operations.append(("insert", values))
        return self

    def upsert(self, values, *, on_conflict, ignore_duplicates=False):
        self.operations.append(("upsert", values, on_conflict, ignore_duplicates))
        return self

    def update(self, values):
        self.operations.append(("update", values))
        return self

    def delete(self):
        self.operations.append(("delete",))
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


def _expense_row(expense_id: int = 1) -> dict:
    return {
        "id": expense_id,
        "user_id": "user-1",
        "category_id": 10,
        "amount": "12.50",
        "description": "Lunch",
        "spent_at": "2026-12-20",
        "created_at": "2026-12-20T09:00:00Z",
        "updated_at": "2026-12-20T10:00:00Z",
    }


def test_expense_from_record_parses_values() -> None:
    expense = Expense.from_record(_expense_row())
    assert expense.id == 1
    assert expense.amount == Decimal("12.50")
    assert expense.spent_at == date(2026, 12, 20)


def test_expense_create_to_insert_record_normalizes() -> None:
    payload = ExpenseCreate(amount=Decimal("100"), category_id=10)
    record = payload.to_insert_record(" user-1 ")
    assert record["user_id"] == "user-1"
    assert record["amount"] == "100"
    assert "currency" not in record


def test_expense_update_to_update_record_requires_fields() -> None:
    with pytest.raises(ValueError):
        ExpenseUpdate().to_update_record()


def test_expense_to_insert_record_rejects_more_than_two_decimals() -> None:
    with pytest.raises(ValueError):
        ExpenseCreate(amount=Decimal("10.123"), category_id=10).to_insert_record(
            "user-1"
        )


def test_supabase_expense_repository_list_applies_filters() -> None:
    client = _FakeClient([[_expense_row(1)]])
    repo = SupabaseExpenseRepository(client)
    result = repo.list(
        "user-1",
        start_date=date(2026, 12, 1),
        end_date=date(2026, 12, 31),
        category_id=10,
        limit=50,
    )
    assert len(result) == 1
    operations = client.queries[0].operations
    assert ("eq", "user_id", "user-1") in operations
    assert ("gte", "spent_at", "2026-12-01") in operations
    assert ("lte", "spent_at", "2026-12-31") in operations
    assert ("eq", "category_id", 10) in operations
    assert ("limit", 50) in operations


def test_supabase_expense_repository_create_returns_model() -> None:
    client = _FakeClient([[_expense_row(7)]])
    repo = SupabaseExpenseRepository(client)
    expense = repo.create(
        "user-1",
        ExpenseCreate(amount=Decimal("5.00"), category_id=10),
        "confirmation-1",
    )
    assert expense.id == 7


def test_supabase_expense_repository_upserts_by_confirmation_id() -> None:
    client = _FakeClient([[_expense_row(7)]])
    repo = SupabaseExpenseRepository(client)

    expense = repo.create(
        "user-1",
        ExpenseCreate(amount=Decimal("5.00"), category_id=10),
        confirmation_id="confirmation-1",
    )

    assert expense.id == 7
    operation = client.queries[0].operations[0]
    assert operation[0] == "upsert"
    assert operation[1]["confirmation_id"] == "confirmation-1"
    assert operation[2] == "user_id,confirmation_id"


def test_supabase_expense_repository_delete_returns_false_if_missing() -> None:
    client = _FakeClient([[]])
    repo = SupabaseExpenseRepository(client)
    assert repo.delete(11, "user-1") is False
