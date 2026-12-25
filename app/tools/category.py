from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastmcp import FastMCP

from app.auth import require_user_id
from app.services.categories import CategoryService
from app.services.mutations import MutationService


def register_category_tools(
    mcp: FastMCP,
    service_factory: Callable[[], CategoryService],
    mutation_factory: Callable[[], MutationService],
) -> None:
    @mcp.tool(name="list_categories", description="List available expense categories.")
    def list_categories() -> list[dict[str, Any]]:
        categories = service_factory().list_categories()
        return [{"id": category.id, "name": category.name} for category in categories]

    @mcp.tool(
        name="preview_create_category",
        description=(
            "Preview creating a category. This does not modify the database. "
            "Show the complete preview and obtain explicit user approval "
            "before confirmation."
        ),
    )
    def preview_create_category(name: str) -> dict[str, Any]:
        preview = mutation_factory().preview_create_category(require_user_id(), name)
        return preview.to_dict()

    @mcp.tool(
        name="confirm_create_category",
        description=(
            "Create the exact category stored in an approved preview. "
            "Use only after the user explicitly approves the displayed confirmation ID."
        ),
    )
    def confirm_create_category(confirmation_id: str) -> dict[str, Any]:
        result = mutation_factory().confirm_create_category(
            require_user_id(), confirmation_id
        )
        category = result.category
        action = "category_created" if result.created else "category_reused"
        message = (
            f"Category '{category.name}' was created successfully."
            if result.created
            else f"Existing category '{category.name}' was selected successfully."
        )
        return {
            "success": True,
            "action": action,
            "message": message,
            "data": {
                "id": category.id,
                "name": category.name,
                "created_at": category.created_at.isoformat(),
            },
        }
