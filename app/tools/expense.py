from __future__ import annotations

from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import Any

from fastmcp import FastMCP

from app.auth import require_user_id
from app.models.expense import Expense
from app.services.expenses import ExpenseService
from app.services.mutations import MutationService


def register_expense_tools(
    mcp: FastMCP,
    service_factory: Callable[[], ExpenseService],
    mutation_factory: Callable[[], MutationService],
) -> None:
    @mcp.tool(
        name="preview_add_expense",
        description=(
            "Preview adding an expense. This does not modify the database. "
            "Show every detail and obtain explicit user approval before confirmation."
        ),
    )
    def preview_add_expense(
        amount: str,
        category_id: int,
        description: str | None = None,
        spent_at: str | None = None,
    ) -> dict[str, Any]:
        preview = mutation_factory().preview_add_expense(
            require_user_id(),
            amount=Decimal(amount),
            category_id=category_id,
            description=description,
            spent_at=_parse_date_or_none(spent_at),
        )
        return preview.to_dict()

    @mcp.tool(
        name="confirm_add_expense",
        description=(
            "Add the exact expense stored in an approved preview. "
            "Use only after the user approves the displayed confirmation ID."
        ),
    )
    def confirm_add_expense(confirmation_id: str) -> dict[str, Any]:
        expense = mutation_factory().confirm_add_expense(
            require_user_id(), confirmation_id
        )
        return _success_result(
            "expense_created",
            "Expense was added successfully.",
            expense,
        )

    @mcp.tool(
        name="list_expenses",
        description="List expenses for the authenticated user.",
    )
    def list_expenses(
        start_date: str | None = None,
        end_date: str | None = None,
        category_id: int | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        user_id = require_user_id()
        expenses = service_factory().list_expenses(
            user_id,
            start_date=_parse_date_or_none(start_date),
            end_date=_parse_date_or_none(end_date),
            category_id=category_id,
            limit=limit,
        )
        return [_serialize_expense(expense) for expense in expenses]

    @mcp.tool(
        name="preview_update_expense",
        description=(
            "Preview updating an expense, including its current and proposed values. "
            "This does not modify the database."
        ),
    )
    def preview_update_expense(
        expense_id: int,
        amount: str | None = None,
        category_id: int | None = None,
        description: str | None = None,
        spent_at: str | None = None,
    ) -> dict[str, Any]:
        preview = mutation_factory().preview_update_expense(
            require_user_id(),
            expense_id,
            amount=Decimal(amount) if amount is not None else None,
            category_id=category_id,
            description=description,
            spent_at=_parse_date_or_none(spent_at),
        )
        return preview.to_dict()

    @mcp.tool(
        name="confirm_update_expense",
        description=(
            "Update the exact expense stored in an approved preview. "
            "Use only after the user approves the displayed confirmation ID."
        ),
    )
    def confirm_update_expense(confirmation_id: str) -> dict[str, Any]:
        expense = mutation_factory().confirm_update_expense(
            require_user_id(), confirmation_id
        )
        return _success_result(
            "expense_updated",
            "Expense was updated successfully.",
            expense,
        )

    @mcp.tool(
        name="preview_delete_expense",
        description=(
            "Preview deleting an expense and return all its details. "
            "This does not modify the database."
        ),
    )
    def preview_delete_expense(expense_id: int) -> dict[str, Any]:
        preview = mutation_factory().preview_delete_expense(
            require_user_id(), expense_id
        )
        return preview.to_dict()

    @mcp.tool(
        name="confirm_delete_expense",
        description=(
            "Delete the exact expense stored in an approved preview. "
            "Use only after the user approves the displayed confirmation ID."
        ),
    )
    def confirm_delete_expense(confirmation_id: str) -> dict[str, Any]:
        expense = mutation_factory().confirm_delete_expense(
            require_user_id(), confirmation_id
        )
        return _success_result(
            "expense_deleted",
            "Expense was deleted successfully.",
            expense,
        )


def _success_result(action: str, message: str, expense: Expense) -> dict[str, Any]:
    return {
        "success": True,
        "action": action,
        "message": message,
        "data": _serialize_expense(expense),
    }


def _parse_date_or_none(value: str | None) -> date | None:
    if value is None:
        return None
    return date.fromisoformat(value)


def _serialize_expense(expense: Expense) -> dict[str, Any]:
    return {
        "id": expense.id,
        "user_id": expense.user_id,
        "category_id": expense.category_id,
        "amount": str(expense.amount),
        "description": expense.description,
        "spent_at": expense.spent_at.isoformat(),
        "created_at": expense.created_at.isoformat(),
        "updated_at": expense.updated_at.isoformat(),
    }
