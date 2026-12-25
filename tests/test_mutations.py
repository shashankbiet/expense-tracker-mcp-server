from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest

from app.models.category import Category
from app.models.expense import Expense, ExpenseCreate, ExpenseUpdate
from app.services.categories import CategoryService
from app.services.confirmations import ConfirmationService
from app.services.expenses import ExpenseService
from app.services.mutations import MutationService

NOW = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)


class _CategoryRepository:
    def __init__(self) -> None:
        self.categories = {
            1: Category(id=1, name="groceries", created_at=NOW),
        }
        self.create_count = 0

    def list(self):
        return list(self.categories.values())

    def get_by_id(self, category_id: int):
        return self.categories.get(category_id)

    def get_by_name(self, name: str):
        return next(
            (
                category
                for category in self.categories.values()
                if category.name == name
            ),
            None,
        )

    def create(self, name: str):
        self.create_count += 1
        category = Category(
            id=max(self.categories, default=0) + 1,
            name=name.strip().lower(),
            created_at=NOW,
        )
        self.categories[category.id] = category
        return category


class _ExpenseRepository:
    def __init__(self) -> None:
        self.expenses = {
            10: Expense(
                id=10,
                user_id="user-1",
                amount=Decimal("1000.00"),
                description="Weekly shopping",
                spent_at=date(2026, 12, 25),
                created_at=NOW,
                updated_at=NOW,
                category_id=1,
            )
        }
        self.create_count = 0
        self.update_count = 0
        self.delete_count = 0
        self.created_by_confirmation: dict[str, Expense] = {}

    def create(
        self,
        user_id: str,
        data: ExpenseCreate,
        confirmation_id: str,
    ):
        existing = self.created_by_confirmation.get(confirmation_id)
        if existing is not None:
            return existing
        self.create_count += 1
        expense_id = max(self.expenses, default=0) + 1
        expense = Expense(
            id=expense_id,
            user_id=user_id,
            amount=data.amount,
            description=data.description,
            spent_at=data.spent_at or date.today(),
            created_at=NOW,
            updated_at=NOW,
            category_id=data.category_id,
        )
        self.expenses[expense_id] = expense
        self.created_by_confirmation[confirmation_id] = expense
        return expense

    def get_by_id(self, expense_id: int, user_id: str):
        expense = self.expenses.get(expense_id)
        return expense if expense is not None and expense.user_id == user_id else None

    def list(self, user_id: str, **kwargs):
        return [
            expense for expense in self.expenses.values() if expense.user_id == user_id
        ]

    def update(self, expense_id: int, user_id: str, data: ExpenseUpdate):
        current = self.get_by_id(expense_id, user_id)
        if current is None:
            return None
        self.update_count += 1
        record = data.to_update_record()
        updated = replace(
            current,
            amount=Decimal(record["amount"]) if "amount" in record else current.amount,
            category_id=record.get("category_id", current.category_id),
            description=record.get("description", current.description),
            spent_at=(
                date.fromisoformat(record["spent_at"])
                if "spent_at" in record
                else current.spent_at
            ),
            updated_at=NOW + timedelta(seconds=1),
        )
        self.expenses[expense_id] = updated
        return updated

    def delete(self, expense_id: int, user_id: str):
        if self.get_by_id(expense_id, user_id) is None:
            return False
        self.delete_count += 1
        del self.expenses[expense_id]
        return True


class _Clock:
    def __init__(self) -> None:
        self.value = NOW

    def __call__(self) -> datetime:
        return self.value


class _FakeMcp:
    def __init__(self) -> None:
        self.names: list[str] = []

    def tool(self, *, name: str, description: str):
        del description
        self.names.append(name)

        def decorator(function):
            return function

        return decorator


@pytest.fixture
def workflow() -> tuple[
    MutationService, _CategoryRepository, _ExpenseRepository, _Clock
]:
    category_repository = _CategoryRepository()
    expense_repository = _ExpenseRepository()
    clock = _Clock()
    confirmations = ConfirmationService(ttl_seconds=300, clock=clock)
    service = MutationService(
        CategoryService(category_repository),
        ExpenseService(expense_repository),
        confirmations,
    )
    return service, category_repository, expense_repository, clock


def test_preview_and_reject_do_not_write_business_data(workflow) -> None:
    service, category_repository, expense_repository, _ = workflow
    expenses_before = dict(expense_repository.expenses)

    preview = service.preview_add_expense(
        "user-1",
        amount=Decimal("250.00"),
        category_id=1,
        description="Vegetables",
        spent_at=date(2026, 12, 25),
    )

    assert category_repository.create_count == 0
    assert expense_repository.create_count == 0
    assert preview.details["category_name"] == "groceries"

    result = service.reject("user-1", preview.confirmation_id)

    assert result["status"] == "rejected"
    assert expense_repository.expenses == expenses_before
    with pytest.raises(ValueError, match="not found|expired|replaced"):
        service.confirm_add_expense("user-1", preview.confirmation_id)


def test_confirmed_expense_is_persisted_once(workflow) -> None:
    service, _, expense_repository, _ = workflow
    preview = service.preview_add_expense(
        "user-1",
        amount=Decimal("250.00"),
        category_id=1,
    )

    expense = service.confirm_add_expense("user-1", preview.confirmation_id)

    assert expense_repository.create_count == 1
    assert expense.amount == Decimal("250.00")
    repeated = service.confirm_add_expense("user-1", preview.confirmation_id)
    assert repeated.id == expense.id
    assert expense_repository.create_count == 1


def test_refreshed_identical_preview_reuses_completed_confirmation(workflow) -> None:
    service, _, expense_repository, _ = workflow
    preview = service.preview_add_expense(
        "user-1",
        amount=Decimal("250.00"),
        category_id=1,
        description="Vegetables",
    )
    expense = service.confirm_add_expense("user-1", preview.confirmation_id)

    refreshed = service.preview_add_expense(
        "user-1",
        amount=Decimal("250.00"),
        category_id=1,
        description="Vegetables",
    )
    repeated = service.confirm_add_expense("user-1", refreshed.confirmation_id)

    assert refreshed.confirmation_id == preview.confirmation_id
    assert refreshed.status == "completed"
    assert repeated.id == expense.id
    assert expense_repository.create_count == 1


def test_confirmation_is_bound_to_user(workflow) -> None:
    service, _, expense_repository, _ = workflow
    preview = service.preview_add_expense(
        "user-1",
        amount=Decimal("250.00"),
        category_id=1,
    )

    with pytest.raises(ValueError, match="not found|expired|replaced"):
        service.confirm_add_expense("user-2", preview.confirmation_id)

    assert expense_repository.create_count == 0
    service.confirm_add_expense("user-1", preview.confirmation_id)


def test_new_preview_replaces_previous_preview(workflow) -> None:
    service, _, _, _ = workflow
    first = service.preview_create_category("user-1", "Travel")
    second = service.preview_create_category("user-1", "Bills")

    with pytest.raises(ValueError, match="not found|expired|replaced"):
        service.confirm_create_category("user-1", first.confirmation_id)
    result = service.confirm_create_category("user-1", second.confirmation_id)
    assert result.category.name == "bills"
    assert result.created is True


def test_category_preview_matches_normalized_persisted_name(workflow) -> None:
    service, _, _, _ = workflow
    preview = service.preview_create_category("user-1", "  Travel  ")

    assert preview.details["name"] == "travel"
    result = service.confirm_create_category("user-1", preview.confirmation_id)
    assert result.category.name == preview.details["name"]


def test_existing_category_confirmation_does_not_write(workflow) -> None:
    service, category_repository, _, _ = workflow
    preview = service.preview_create_category("user-1", "Groceries")

    result = service.confirm_create_category("user-1", preview.confirmation_id)

    assert result.created is False
    assert result.category.id == 1
    assert category_repository.create_count == 0


def test_expired_confirmation_cannot_mutate(workflow) -> None:
    service, category_repository, _, clock = workflow
    preview = service.preview_create_category("user-1", "Travel")
    clock.value += timedelta(seconds=301)

    with pytest.raises(ValueError, match="expired"):
        service.confirm_create_category("user-1", preview.confirmation_id)

    assert category_repository.create_count == 0


@pytest.mark.parametrize("operation", ["update", "delete"])
def test_preview_and_reject_are_read_only_for_expense_changes(
    workflow, operation: str
) -> None:
    service, _, expense_repository, _ = workflow
    if operation == "update":
        preview = service.preview_update_expense(
            "user-1",
            10,
            amount=Decimal("1100.00"),
        )
    else:
        preview = service.preview_delete_expense("user-1", 10)

    assert expense_repository.update_count == 0
    assert expense_repository.delete_count == 0
    service.reject("user-1", preview.confirmation_id)
    assert expense_repository.update_count == 0
    assert expense_repository.delete_count == 0


def test_update_rejects_stale_preview(workflow) -> None:
    service, _, expense_repository, _ = workflow
    preview = service.preview_update_expense(
        "user-1",
        10,
        amount=Decimal("1100.00"),
    )
    expense_repository.expenses[10] = replace(
        expense_repository.expenses[10],
        description="Changed after preview",
        updated_at=NOW + timedelta(seconds=5),
    )

    with pytest.raises(ValueError, match="changed after the preview"):
        service.confirm_update_expense("user-1", preview.confirmation_id)

    assert expense_repository.update_count == 0


def test_delete_confirmation_returns_deleted_snapshot(workflow) -> None:
    service, _, expense_repository, _ = workflow
    preview = service.preview_delete_expense("user-1", 10)

    deleted = service.confirm_delete_expense("user-1", preview.confirmation_id)

    assert deleted.id == 10
    assert expense_repository.delete_count == 1
    assert 10 not in expense_repository.expenses


def test_registered_mutations_use_preview_and_confirmation_names() -> None:
    from app.tools.category import register_category_tools
    from app.tools.confirmation import register_confirmation_tools
    from app.tools.expense import register_expense_tools

    mcp = _FakeMcp()
    register_category_tools(mcp, lambda: Any, lambda: Any)
    register_expense_tools(mcp, lambda: Any, lambda: Any)
    register_confirmation_tools(mcp, lambda: Any)

    assert set(mcp.names) == {
        "list_categories",
        "preview_create_category",
        "confirm_create_category",
        "list_expenses",
        "preview_add_expense",
        "confirm_add_expense",
        "preview_update_expense",
        "confirm_update_expense",
        "preview_delete_expense",
        "confirm_delete_expense",
        "reject_mutation",
    }
