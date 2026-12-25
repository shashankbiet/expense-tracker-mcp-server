from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from app.models.category import Category
from app.models.expense import Expense, ExpenseCreate
from app.models.report import ExpenseTotalsReport
from app.services.categories import CategoryService
from app.services.expenses import ExpenseService
from app.services.reports import ReportService


class _FakeCategoryRepository:
    def __init__(self) -> None:
        self.created_name: str | None = None
        self.existing: Category | None = None

    def list(self):
        return [Category(id=1, name="Food", created_at=datetime.now(UTC))]

    def get_by_id(self, category_id: int):
        return Category(id=category_id, name="Food", created_at=datetime.now(UTC))

    def get_by_name(self, name: str):
        if self.existing and self.existing.name == name:
            return self.existing
        return None

    def create(self, name: str):
        self.created_name = name
        return Category(id=2, name=name, created_at=datetime.now(UTC))


class _FakeExpenseRepository:
    def __init__(self) -> None:
        self.received_user_id: str | None = None
        self.last_list_args: dict | None = None

    def create(
        self,
        user_id: str,
        data: ExpenseCreate,
        confirmation_id: str,
    ):
        assert confirmation_id
        self.received_user_id = user_id
        return Expense(
            id=1,
            user_id=user_id,
            amount=data.amount,
            description=data.description,
            spent_at=data.spent_at or date.today(),
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
            category_id=data.category_id,
        )

    def get_by_id(self, expense_id: int, user_id: str):
        return None

    def list(
        self,
        user_id: str,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        category_id: int | None = None,
        limit: int = 100,
    ):
        self.last_list_args = {
            "user_id": user_id,
            "start_date": start_date,
            "end_date": end_date,
            "category_id": category_id,
            "limit": limit,
        }
        return []

    def update(self, expense_id: int, user_id: str, data):
        return None

    def delete(self, expense_id: int, user_id: str):
        return False


class _FakeReportRepository:
    def __init__(self) -> None:
        self.received_user_id: str | None = None

    def summarize_by_category(self, user_id: str, *, start_date=None, end_date=None):
        self.received_user_id = user_id
        return []

    def summarize_by_day(self, user_id: str, *, start_date=None, end_date=None):
        self.received_user_id = user_id
        return []

    def totals(self, user_id: str, *, start_date=None, end_date=None):
        self.received_user_id = user_id
        return ExpenseTotalsReport(total_amount=Decimal("0"), expense_count=0)


def test_category_service_returns_existing_category_when_name_exists() -> None:
    repository = _FakeCategoryRepository()
    existing = Category(id=10, name="Food", created_at=datetime.now(UTC))
    repository.existing = existing
    service = CategoryService(repository)

    created = service.create_category("  Food ")

    assert created is existing
    assert repository.created_name is None


def test_category_service_creates_when_category_missing() -> None:
    repository = _FakeCategoryRepository()
    service = CategoryService(repository)

    created = service.create_category("  Travel ")

    assert created.name == "Travel"
    assert repository.created_name == "Travel"


def test_expense_service_validates_date_range() -> None:
    repository = _FakeExpenseRepository()
    service = ExpenseService(repository)

    with pytest.raises(ValueError):
        service.list_expenses(
            "user-1",
            start_date=date(2026, 12, 31),
            end_date=date(2026, 12, 1),
        )


def test_expense_service_normalizes_user_before_create() -> None:
    repository = _FakeExpenseRepository()
    service = ExpenseService(repository)

    service.create_expense(
        " user-1 ",
        ExpenseCreate(amount=Decimal("10.00"), category_id=10),
        "confirmation-1",
    )

    assert repository.received_user_id == "user-1"


def test_report_service_normalizes_user_and_delegates_totals() -> None:
    repository = _FakeReportRepository()
    service = ReportService(repository)

    totals = service.totals(" user-1 ")

    assert totals.expense_count == 0
    assert repository.received_user_id == "user-1"
