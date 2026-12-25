from __future__ import annotations

from datetime import date
from typing import Any

from app.adapters.supabase.protocols import SupabaseClient
from app.interfaces.expense_repository import ExpenseRepository
from app.models.expense import Expense, ExpenseCreate, ExpenseUpdate

EXPENSE_TABLE = "expenses"
EXPENSE_SELECT_COLUMNS = "*"
EXPENSE_ID_COLUMN = "id"
EXPENSE_USER_ID_COLUMN = "user_id"
EXPENSE_CATEGORY_ID_COLUMN = "category_id"
EXPENSE_SPENT_AT_COLUMN = "spent_at"
EXPENSE_CONFIRMATION_ID_COLUMN = "confirmation_id"
ExpenseRows = list[dict[str, Any]]


class SupabaseExpenseRepository(ExpenseRepository):
    def __init__(self, client: SupabaseClient) -> None:
        self._client = client

    def create(
        self,
        user_id: str,
        data: ExpenseCreate,
        confirmation_id: str,
    ) -> Expense:
        record = data.to_insert_record(user_id)
        query = self._client.table(EXPENSE_TABLE)
        normalized_confirmation_id = confirmation_id.strip()
        if not normalized_confirmation_id:
            raise ValueError("confirmation_id cannot be empty")
        record[EXPENSE_CONFIRMATION_ID_COLUMN] = normalized_confirmation_id
        query = query.upsert(
            record,
            on_conflict=f"{EXPENSE_USER_ID_COLUMN},{EXPENSE_CONFIRMATION_ID_COLUMN}",
        )

        response = query.select(EXPENSE_SELECT_COLUMNS).limit(1).execute()
        expense = self._first_row_as_expense(response.data)
        if expense is None:
            raise RuntimeError("Supabase did not return created expense row")
        return expense

    def get_by_id(self, expense_id: int, user_id: str) -> Expense | None:
        response = (
            self._client.table(EXPENSE_TABLE)
            .select(EXPENSE_SELECT_COLUMNS)
            .eq(EXPENSE_ID_COLUMN, expense_id)
            .eq(EXPENSE_USER_ID_COLUMN, user_id)
            .limit(1)
            .execute()
        )
        return self._first_row_as_expense(response.data)

    def list(
        self,
        user_id: str,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        category_id: int | None = None,
        limit: int = 100,
    ) -> list[Expense]:
        if limit <= 0:
            raise ValueError("limit must be greater than zero")

        query = self._client.table(EXPENSE_TABLE).select(EXPENSE_SELECT_COLUMNS)
        query = query.eq(EXPENSE_USER_ID_COLUMN, user_id)

        if start_date is not None:
            query = query.gte(EXPENSE_SPENT_AT_COLUMN, start_date.isoformat())
        if end_date is not None:
            query = query.lte(EXPENSE_SPENT_AT_COLUMN, end_date.isoformat())
        if category_id is not None:
            query = query.eq(EXPENSE_CATEGORY_ID_COLUMN, category_id)

        response = (
            query.order(EXPENSE_SPENT_AT_COLUMN, desc=True)
            .order(EXPENSE_ID_COLUMN, desc=True)
            .limit(limit)
            .execute()
        )
        rows = self._rows(response.data)
        return [Expense.from_record(row) for row in rows]

    def update(
        self, expense_id: int, user_id: str, data: ExpenseUpdate
    ) -> Expense | None:
        response = (
            self._client.table(EXPENSE_TABLE)
            .update(data.to_update_record())
            .eq(EXPENSE_ID_COLUMN, expense_id)
            .eq(EXPENSE_USER_ID_COLUMN, user_id)
            .select(EXPENSE_SELECT_COLUMNS)
            .limit(1)
            .execute()
        )
        return self._first_row_as_expense(response.data)

    def delete(self, expense_id: int, user_id: str) -> bool:
        expense = self.get_by_id(expense_id, user_id)
        if expense is None:
            return False

        self._client.table(EXPENSE_TABLE).delete().eq(EXPENSE_ID_COLUMN, expense_id).eq(
            EXPENSE_USER_ID_COLUMN, user_id
        ).execute()
        return True

    @staticmethod
    def _rows(data: Any) -> ExpenseRows:
        if data is None:
            return []
        if not isinstance(data, list):
            raise RuntimeError("Unexpected Supabase response type for expenses")

        rows: ExpenseRows = []
        for item in data:
            if not isinstance(item, dict):
                raise RuntimeError("Unexpected expense row shape from Supabase")
            rows.append(item)
        return rows

    @classmethod
    def _first_row_as_expense(cls, data: Any) -> Expense | None:
        rows = cls._rows(data)
        if not rows:
            return None
        return Expense.from_record(rows[0])
