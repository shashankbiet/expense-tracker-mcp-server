from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from app.models.category import Category


class CategoryRepository(Protocol):
    def list(self) -> Sequence[Category]:
        """Return all categories."""

    def get_by_id(self, category_id: int) -> Category | None:
        """Return one category by id, or None when not found."""

    def get_by_name(self, name: str) -> Category | None:
        """Return one category by name, or None when not found."""

    def create(self, name: str) -> Category:
        """Create a category."""
