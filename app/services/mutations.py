from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from app.models.category import Category
from app.models.expense import Expense, ExpenseCreate, ExpenseUpdate
from app.services.categories import CategoryService
from app.services.confirmations import ConfirmationPreview, ConfirmationService
from app.services.expenses import ExpenseService

CREATE_CATEGORY = "create_category"
ADD_EXPENSE = "add_expense"
UPDATE_EXPENSE = "update_expense"
DELETE_EXPENSE = "delete_expense"


@dataclass(frozen=True, slots=True)
class _CreateCategoryPayload:
    name: str
    existing_category_id: int | None


@dataclass(frozen=True, slots=True)
class CategoryMutationResult:
    category: Category
    created: bool


@dataclass(frozen=True, slots=True)
class _AddExpensePayload:
    data: ExpenseCreate


@dataclass(frozen=True, slots=True)
class _UpdateExpensePayload:
    expense_id: int
    data: ExpenseUpdate
    expected: Expense


@dataclass(frozen=True, slots=True)
class _DeleteExpensePayload:
    expense_id: int
    expected: Expense


class MutationService:
    def __init__(
        self,
        category_service: CategoryService,
        expense_service: ExpenseService,
        confirmation_service: ConfirmationService,
    ) -> None:
        self._categories = category_service
        self._expenses = expense_service
        self._confirmations = confirmation_service

    def preview_create_category(self, user_id: str, name: str) -> ConfirmationPreview:
        normalized_name = name.strip().lower()
        if not normalized_name:
            raise ValueError("Category name cannot be empty")

        existing = self._categories.get_category_by_name(normalized_name)
        details = {
            "name": normalized_name,
            "already_exists": existing is not None,
        }
        if existing is not None:
            details["existing_category_id"] = existing.id
            message = (
                f"Confirm using the existing category '{existing.name}' "
                f"(ID {existing.id})."
            )
        else:
            message = f"Confirm creating category '{normalized_name}'."
        return self._confirmations.issue(
            user_id=user_id,
            operation=CREATE_CATEGORY,
            message=message,
            details=details,
            payload=_CreateCategoryPayload(
                normalized_name,
                existing.id if existing is not None else None,
            ),
        )

    def confirm_create_category(
        self,
        user_id: str,
        confirmation_id: str,
    ) -> CategoryMutationResult:
        payload = self._confirmations.consume(user_id, confirmation_id, CREATE_CATEGORY)
        if not isinstance(payload, _CreateCategoryPayload):
            raise RuntimeError("Invalid category confirmation payload")
        if payload.existing_category_id is not None:
            category = self._categories.get_category(payload.existing_category_id)
            if category is None or category.name != payload.name:
                raise ValueError(
                    "Category changed after the preview; create a new preview"
                )
            return CategoryMutationResult(category, created=False)
        return CategoryMutationResult(
            self._categories.create_category(payload.name), created=True
        )

    def preview_add_expense(
        self,
        user_id: str,
        *,
        amount: Decimal,
        category_id: int,
        description: str | None = None,
        spent_at: date | None = None,
    ) -> ConfirmationPreview:
        expense_date = spent_at or date.today()
        data = ExpenseCreate(
            amount=amount,
            category_id=category_id,
            description=description,
            spent_at=expense_date,
        )
        data.to_insert_record(user_id)
        category = self._categories.get_category(category_id)
        if category is None:
            raise ValueError(f"Category {category_id} does not exist")

        details = self._new_expense_details(data, category)
        return self._confirmations.issue(
            user_id=user_id,
            operation=ADD_EXPENSE,
            message=(
                f"Confirm adding {data.amount} "
                f"for '{category.name}' on {expense_date.isoformat()}."
            ),
            details=details,
            payload=_AddExpensePayload(data),
        )

    def confirm_add_expense(self, user_id: str, confirmation_id: str) -> Expense:
        payload = self._confirmations.consume(user_id, confirmation_id, ADD_EXPENSE)
        if not isinstance(payload, _AddExpensePayload):
            raise RuntimeError("Invalid add-expense confirmation payload")
        if self._categories.get_category(payload.data.category_id) is None:
            raise ValueError(f"Category {payload.data.category_id} no longer exists")
        return self._expenses.create_expense(
            user_id,
            payload.data,
            confirmation_id,
        )

    def preview_update_expense(
        self,
        user_id: str,
        expense_id: int,
        *,
        amount: Decimal | None = None,
        category_id: int | None = None,
        description: str | None = None,
        spent_at: date | None = None,
    ) -> ConfirmationPreview:
        expected = self._required_expense(user_id, expense_id)
        data = ExpenseUpdate(
            amount=amount,
            category_id=category_id,
            description=description,
            spent_at=spent_at,
        )
        data.to_update_record()

        category_id_for_preview = (
            data.category_id if data.category_id is not None else expected.category_id
        )
        category = self._categories.get_category(category_id_for_preview)
        if category is None:
            raise ValueError(f"Category {category_id_for_preview} does not exist")

        proposed = self._updated_expense_details(expected, data, category)
        details = {
            "expense_id": expense_id,
            "current": self._expense_details(expected),
            "proposed": proposed,
        }
        return self._confirmations.issue(
            user_id=user_id,
            operation=UPDATE_EXPENSE,
            message=f"Confirm updating expense {expense_id} with the proposed values.",
            details=details,
            payload=_UpdateExpensePayload(expense_id, data, expected),
        )

    def confirm_update_expense(self, user_id: str, confirmation_id: str) -> Expense:
        payload = self._confirmations.consume(user_id, confirmation_id, UPDATE_EXPENSE)
        if not isinstance(payload, _UpdateExpensePayload):
            raise RuntimeError("Invalid update-expense confirmation payload")
        current = self._required_expense(user_id, payload.expense_id)
        if current != payload.expected:
            raise ValueError("Expense changed after the preview; create a new preview")
        updated = self._expenses.update_expense(
            payload.expense_id, user_id, payload.data
        )
        if updated is None:
            raise RuntimeError("Expense could not be updated")
        return updated

    def preview_delete_expense(
        self,
        user_id: str,
        expense_id: int,
    ) -> ConfirmationPreview:
        expected = self._required_expense(user_id, expense_id)
        category = self._categories.get_category(expected.category_id)
        category_name = category.name if category is not None else "Unknown"
        details = self._expense_details(expected)
        details["category_name"] = category_name
        return self._confirmations.issue(
            user_id=user_id,
            operation=DELETE_EXPENSE,
            message=(
                f"Confirm deleting expense {expense_id}: {expected.amount} "
                f"for '{category_name}' on {expected.spent_at.isoformat()}."
            ),
            details=details,
            payload=_DeleteExpensePayload(expense_id, expected),
        )

    def confirm_delete_expense(self, user_id: str, confirmation_id: str) -> Expense:
        payload = self._confirmations.consume(user_id, confirmation_id, DELETE_EXPENSE)
        if not isinstance(payload, _DeleteExpensePayload):
            raise RuntimeError("Invalid delete-expense confirmation payload")
        current = self._required_expense(user_id, payload.expense_id)
        if current != payload.expected:
            raise ValueError("Expense changed after the preview; create a new preview")
        if not self._expenses.delete_expense(payload.expense_id, user_id):
            raise RuntimeError("Expense could not be deleted")
        return payload.expected

    def reject(self, user_id: str, confirmation_id: str) -> dict[str, Any]:
        preview = self._confirmations.reject(user_id, confirmation_id)
        return {
            "confirmation_id": preview.confirmation_id,
            "operation": preview.operation,
            "status": "rejected",
            "message": (
                "Pending mutation rejected. No category or expense data was changed."
            ),
        }

    def _required_expense(self, user_id: str, expense_id: int) -> Expense:
        expense = self._expenses.get_expense(expense_id, user_id)
        if expense is None:
            raise ValueError(
                f"Expense {expense_id} was not found for the authenticated user"
            )
        return expense

    @staticmethod
    def _new_expense_details(data: ExpenseCreate, category: Category) -> dict[str, Any]:
        if data.spent_at is None:
            raise RuntimeError("Previewed expense must have a date")
        return {
            "amount": str(data.amount),
            "category_id": data.category_id,
            "category_name": category.name,
            "description": data.description,
            "spent_at": data.spent_at.isoformat(),
        }

    @staticmethod
    def _expense_details(expense: Expense) -> dict[str, Any]:
        return {
            "expense_id": expense.id,
            "amount": str(expense.amount),
            "category_id": expense.category_id,
            "description": expense.description,
            "spent_at": expense.spent_at.isoformat(),
        }

    @classmethod
    def _updated_expense_details(
        cls,
        expense: Expense,
        data: ExpenseUpdate,
        category: Category,
    ) -> dict[str, Any]:
        details = cls._expense_details(expense)
        if data.amount is not None:
            details["amount"] = str(data.amount)
        if data.category_id is not None:
            details["category_id"] = data.category_id
        if data.description is not None:
            details["description"] = data.description
        if data.spent_at is not None:
            details["spent_at"] = data.spent_at.isoformat()
        details["category_name"] = category.name
        return details
