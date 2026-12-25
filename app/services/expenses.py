from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from app.interfaces.expense_repository import ExpenseRepository
from app.models.expense import Expense, ExpenseCreate, ExpenseUpdate


class ExpenseService:
    def __init__(self, repository: ExpenseRepository) -> None:
        self._repository = repository

    def create_expense(
        self,
        user_id: str,
        data: ExpenseCreate,
        confirmation_id: str,
    ) -> Expense:
        normalized_user_id = user_id.strip()
        if not normalized_user_id:
            raise ValueError("user_id cannot be empty")
        if confirmation_id is not None:
            confirmation_id = confirmation_id.strip()
        if not confirmation_id:
            raise ValueError("confirmation_id cannot be empty")
        return self._repository.create(
            normalized_user_id,
            data,
            confirmation_id,
        )

    def get_expense(self, expense_id: int, user_id: str) -> Expense | None:
        return self._repository.get_by_id(expense_id, self._normalized_user_id(user_id))

    def list_expenses(
        self,
        user_id: str,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        category_id: int | None = None,
        limit: int = 100,
    ) -> Sequence[Expense]:
        self._validate_date_range(start_date, end_date)
        return self._repository.list(
            self._normalized_user_id(user_id),
            start_date=start_date,
            end_date=end_date,
            category_id=category_id,
            limit=limit,
        )

    def update_expense(
        self, expense_id: int, user_id: str, data: ExpenseUpdate
    ) -> Expense | None:
        return self._repository.update(
            expense_id, self._normalized_user_id(user_id), data
        )

    def delete_expense(self, expense_id: int, user_id: str) -> bool:
        return self._repository.delete(expense_id, self._normalized_user_id(user_id))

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
