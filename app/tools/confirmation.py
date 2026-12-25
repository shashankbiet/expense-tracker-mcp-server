from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastmcp import FastMCP

from app.auth import require_user_id
from app.services.mutations import MutationService


def register_confirmation_tools(
    mcp: FastMCP,
    mutation_factory: Callable[[], MutationService],
) -> None:
    @mcp.tool(
        name="reject_mutation",
        description=(
            "Reject a pending mutation preview by its exact confirmation ID. "
            "This invalidates the preview and does not modify category or expense data."
        ),
    )
    def reject_mutation(confirmation_id: str) -> dict[str, Any]:
        return mutation_factory().reject(require_user_id(), confirmation_id)
