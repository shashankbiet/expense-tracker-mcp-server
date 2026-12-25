from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import Any

from fastmcp import FastMCP

from app.auth import require_user_id
from app.services.reports import ReportService


def register_report_tools(
    mcp: FastMCP, service_factory: Callable[[], ReportService]
) -> None:
    @mcp.tool(
        name="summarize_expenses_by_category",
        description="Summarize expenses by category for the authenticated user.",
    )
    def summarize_expenses_by_category(
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> list[dict[str, Any]]:
        user_id = require_user_id()
        summaries = service_factory().summarize_by_category(
            user_id,
            start_date=_parse_date_or_none(start_date),
            end_date=_parse_date_or_none(end_date),
        )
        return [
            {
                "category_id": summary.category_id,
                "category_name": summary.category_name,
                "total_amount": str(summary.total_amount),
                "expense_count": summary.expense_count,
            }
            for summary in summaries
        ]

    @mcp.tool(
        name="summarize_expenses_by_day",
        description="Summarize expenses by day for the authenticated user.",
    )
    def summarize_expenses_by_day(
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> list[dict[str, Any]]:
        user_id = require_user_id()
        summaries = service_factory().summarize_by_day(
            user_id,
            start_date=_parse_date_or_none(start_date),
            end_date=_parse_date_or_none(end_date),
        )
        return [
            {
                "spent_at": summary.spent_at.isoformat(),
                "total_amount": str(summary.total_amount),
                "expense_count": summary.expense_count,
            }
            for summary in summaries
        ]

    @mcp.tool(name="expense_totals", description="Get aggregate expense totals.")
    def expense_totals(
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> dict[str, Any]:
        user_id = require_user_id()
        totals = service_factory().totals(
            user_id,
            start_date=_parse_date_or_none(start_date),
            end_date=_parse_date_or_none(end_date),
        )
        return {
            "total_amount": str(totals.total_amount),
            "expense_count": totals.expense_count,
        }


def _parse_date_or_none(value: str | None) -> date | None:
    if value is None:
        return None
    return date.fromisoformat(value)
