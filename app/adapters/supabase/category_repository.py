from __future__ import annotations

from typing import Any

from app.adapters.supabase.protocols import SupabaseClient
from app.interfaces.category_repository import CategoryRepository
from app.models.category import Category

CATEGORY_TABLE = "categories"
CATEGORY_ID_COLUMN = "id"
CATEGORY_NAME_COLUMN = "name"
CATEGORY_SELECT_COLUMNS = "*"
CategoryRows = list[dict[str, Any]]


class SupabaseCategoryRepository(CategoryRepository):
    def __init__(self, client: SupabaseClient) -> None:
        self._client = client

    def list(self) -> list[Category]:
        response = (
            self._client.table(CATEGORY_TABLE)
            .select(CATEGORY_SELECT_COLUMNS)
            .order(CATEGORY_NAME_COLUMN)
            .execute()
        )
        rows = self._rows(response.data)
        return [Category.from_record(row) for row in rows]

    def get_by_id(self, category_id: int) -> Category | None:
        response = (
            self._client.table(CATEGORY_TABLE)
            .select(CATEGORY_SELECT_COLUMNS)
            .eq(CATEGORY_ID_COLUMN, category_id)
            .limit(1)
            .execute()
        )
        return self._first_row_as_category(response.data)

    def get_by_name(self, name: str) -> Category | None:
        normalized_name = self._normalized_name(name)
        response = (
            self._client.table(CATEGORY_TABLE)
            .select(CATEGORY_SELECT_COLUMNS)
            .eq(CATEGORY_NAME_COLUMN, normalized_name)
            .limit(1)
            .execute()
        )
        return self._first_row_as_category(response.data)

    def create(self, name: str) -> Category:
        normalized_name = self._normalized_name(name)
        response = (
            self._client.table(CATEGORY_TABLE)
            .insert({CATEGORY_NAME_COLUMN: normalized_name})
            .select(CATEGORY_SELECT_COLUMNS)
            .limit(1)
            .execute()
        )
        category = self._first_row_as_category(response.data)
        if category is None:
            raise RuntimeError("Supabase did not return created category row")
        return category

    @staticmethod
    def _normalized_name(name: str) -> str:
        normalized_name = name.strip().lower()
        if not normalized_name:
            raise ValueError("Category name cannot be empty")
        return normalized_name

    @staticmethod
    def _rows(data: Any) -> CategoryRows:
        if data is None:
            return []
        if not isinstance(data, list):
            raise RuntimeError("Unexpected Supabase response type for categories")

        rows: CategoryRows = []
        for item in data:
            if not isinstance(item, dict):
                raise RuntimeError("Unexpected category row shape from Supabase")
            rows.append(item)
        return rows

    @classmethod
    def _first_row_as_category(cls, data: Any) -> Category | None:
        rows = cls._rows(data)
        if not rows:
            return None
        return Category.from_record(rows[0])
