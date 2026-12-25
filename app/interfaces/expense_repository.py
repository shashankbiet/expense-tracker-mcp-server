from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Protocol

from app.models.expense import Expense, ExpenseCreate, ExpenseUpdate


class ExpenseRepository(Protocol):
    def create(
        self,
        user_id: str,
        data: ExpenseCreate,
        confirmation_id: str,
    ) -> Expense:
        """Create an expense, reusing an existing result for the confirmation ID."""

    def get_by_id(self, expense_id: int, user_id: str) -> Expense | None:
        """Fetch one expense by id for a user."""

    def list(
        self,
        user_id: str,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        category_id: int | None = None,
        limit: int = 100,
    ) -> Sequence[Expense]:
        """List expenses for a user with optional filters."""

    def update(
        self, expense_id: int, user_id: str, data: ExpenseUpdate
    ) -> Expense | None:
        """Update one expense for a user and return it, or None when not found."""

    def delete(self, expense_id: int, user_id: str) -> bool:
        """Delete one expense for a user and return whether it was deleted."""
