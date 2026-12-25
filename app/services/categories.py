from __future__ import annotations

from collections.abc import Sequence

from app.interfaces.category_repository import CategoryRepository
from app.models.category import Category


class CategoryService:
    def __init__(self, repository: CategoryRepository) -> None:
        self._repository = repository

    def list_categories(self) -> Sequence[Category]:
        return self._repository.list()

    def get_category(self, category_id: int) -> Category | None:
        return self._repository.get_by_id(category_id)

    def get_category_by_name(self, name: str) -> Category | None:
        normalized_name = name.strip().lower()
        if not normalized_name:
            raise ValueError("Category name cannot be empty")
        return self._repository.get_by_name(normalized_name)

    def create_category(self, name: str) -> Category:
        normalized_name = name.strip()
        if not normalized_name:
            raise ValueError("Category name cannot be empty")

        existing = self._repository.get_by_name(normalized_name)
        if existing is not None:
            return existing
        return self._repository.create(normalized_name)
