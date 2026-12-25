from __future__ import annotations

from datetime import UTC, datetime

import pytest

from app.adapters.supabase.category_repository import SupabaseCategoryRepository
from app.models.category import Category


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

    def order(self, column, desc=False):
        self.operations.append(("order", column, desc))
        return self

    def limit(self, size):
        self.operations.append(("limit", size))
        return self

    def insert(self, values):
        self.operations.append(("insert", values))
        return self

    def execute(self):
        return _FakeResponse(self._responses.pop(0))


class _FakeClient:
    def __init__(self, responses):
        self._responses = responses
        self.queries: list[_FakeQueryBuilder] = []

    def table(self, name):
        assert name == "categories"
        query = _FakeQueryBuilder(self._responses)
        self.queries.append(query)
        return query


def test_category_from_record_parses_iso_datetime() -> None:
    category = Category.from_record(
        {"id": 1, "name": "Food", "created_at": "2026-12-20T20:20:00Z"}
    )
    assert category.id == 1
    assert category.name == "Food"
    assert category.created_at == datetime(2026, 12, 20, 20, 20, tzinfo=UTC)


def test_category_from_record_raises_for_missing_id() -> None:
    with pytest.raises(ValueError):
        Category.from_record({"name": "Food"})


def test_supabase_repository_list_returns_categories() -> None:
    client = _FakeClient(
        [
            [
                {"id": 1, "name": "Food", "created_at": "2026-12-20T08:00:00Z"},
                {"id": 2, "name": "Travel", "created_at": "2026-12-20T08:01:00Z"},
            ]
        ]
    )
    repo = SupabaseCategoryRepository(client)

    categories = repo.list()

    assert [category.name for category in categories] == ["Food", "Travel"]
    assert ("order", "name", False) in client.queries[0].operations


def test_supabase_repository_create_normalizes_name() -> None:
    client = _FakeClient(
        [[{"id": 3, "name": "Bills", "created_at": "2026-12-20T08:00:00Z"}]]
    )
    repo = SupabaseCategoryRepository(client)

    category = repo.create("  Bills  ")

    assert category.id == 3
    assert ("insert", {"name": "bills"}) in client.queries[0].operations


def test_supabase_repository_create_raises_for_empty_name() -> None:
    client = _FakeClient([])
    repo = SupabaseCategoryRepository(client)

    with pytest.raises(ValueError):
        repo.create("   ")
