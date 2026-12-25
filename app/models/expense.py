from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

_MAX_ABS_AMOUNT = Decimal("9999999999.99")


@dataclass(frozen=True, slots=True)
class Expense:
    id: int
    user_id: str
    amount: Decimal
    spent_at: date
    created_at: datetime
    updated_at: datetime
    category_id: int
    description: str | None = None

    @classmethod
    def from_record(cls, record: dict[str, Any]) -> Expense:
        expense_id = record.get("id")
        if not isinstance(expense_id, int):
            raise ValueError("Expense record has an invalid or missing 'id'")

        user_id = record.get("user_id")
        if not isinstance(user_id, str) or not user_id.strip():
            raise ValueError("Expense record has an invalid or missing 'user_id'")

        category_id = record.get("category_id")
        if not isinstance(category_id, int):
            raise ValueError("Expense record has an invalid or missing 'category_id'")

        amount_value = record.get("amount")
        amount = _parse_amount(
            amount_value, "Expense record has an invalid or missing 'amount'"
        )

        spent_at = _parse_date(record.get("spent_at"), "spent_at")

        created_at = _parse_required_datetime(record.get("created_at"), "created_at")
        updated_at = _parse_required_datetime(record.get("updated_at"), "updated_at")

        description = record.get("description")
        if description is not None and not isinstance(description, str):
            raise ValueError("Expense record has an invalid 'description'")

        return cls(
            id=expense_id,
            user_id=user_id.strip(),
            amount=amount,
            spent_at=spent_at,
            created_at=created_at,
            updated_at=updated_at,
            category_id=category_id,
            description=description,
        )


@dataclass(frozen=True, slots=True)
class ExpenseCreate:
    amount: Decimal
    category_id: int
    description: str | None = None
    spent_at: date | None = None

    def to_insert_record(self, user_id: str) -> dict[str, Any]:
        if not user_id.strip():
            raise ValueError("user_id cannot be empty")
        if not isinstance(self.category_id, int):
            raise ValueError("category_id is required")
        amount = _parse_amount(
            self.amount, "amount must be greater than zero and match numeric(12,2)"
        )

        record: dict[str, Any] = {
            "user_id": user_id.strip(),
            "category_id": self.category_id,
            "amount": str(amount),
        }
        if self.description is not None:
            record["description"] = self.description
        if self.spent_at is not None:
            record["spent_at"] = self.spent_at.isoformat()
        return record


@dataclass(frozen=True, slots=True)
class ExpenseUpdate:
    amount: Decimal | None = None
    category_id: int | None = None
    description: str | None = None
    spent_at: date | None = None

    def to_update_record(self) -> dict[str, Any]:
        record: dict[str, Any] = {}
        if self.amount is not None:
            amount = _parse_amount(
                self.amount, "amount must be greater than zero and match numeric(12,2)"
            )
            record["amount"] = str(amount)
        if self.category_id is not None:
            record["category_id"] = self.category_id
        if self.description is not None:
            record["description"] = self.description
        if self.spent_at is not None:
            record["spent_at"] = self.spent_at.isoformat()
        if not record:
            raise ValueError("At least one field must be provided for update")
        return record


def _parse_datetime(value: Any, field_name: str) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    raise ValueError(f"Expense record has an invalid '{field_name}'")


def _parse_required_datetime(value: Any, field_name: str) -> datetime:
    parsed = _parse_datetime(value, field_name)
    if parsed is None:
        raise ValueError(f"Expense record has an invalid or missing '{field_name}'")
    return parsed


def _parse_date(value: Any, field_name: str) -> date:
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, str):
        return date.fromisoformat(value)
    raise ValueError(f"Expense record has an invalid or missing '{field_name}'")


def _parse_amount(value: Any, error_message: str) -> Decimal:
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError(error_message) from exc

    if not amount.is_finite():
        raise ValueError(error_message)
    if amount <= 0:
        raise ValueError(error_message)
    if amount > _MAX_ABS_AMOUNT:
        raise ValueError(error_message)
    exponent = amount.as_tuple().exponent
    if not isinstance(exponent, int) or exponent < -2:
        raise ValueError(error_message)
    return amount
