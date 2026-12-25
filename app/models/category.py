from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass(frozen=True, slots=True)
class Category:
    id: int
    name: str
    created_at: datetime

    @classmethod
    def from_record(cls, record: dict[str, Any]) -> Category:
        category_id = record.get("id")
        if not isinstance(category_id, int):
            raise ValueError("Category record has an invalid or missing 'id'")

        name = record.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Category record has an invalid or missing 'name'")

        created_at = record.get("created_at")
        if isinstance(created_at, str):
            created_at = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
        elif not isinstance(created_at, datetime):
            raise ValueError("Category record has an invalid or missing 'created_at'")

        return cls(id=category_id, name=name.strip(), created_at=created_at)
