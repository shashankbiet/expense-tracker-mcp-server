from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from app.adapters.supabase.category_repository import SupabaseCategoryRepository
from app.adapters.supabase.expense_repository import SupabaseExpenseRepository
from app.adapters.supabase.report_repository import SupabaseReportRepository
from app.config import get_settings
from app.db import create_supabase_client
from app.services.categories import CategoryService
from app.services.confirmations import ConfirmationService
from app.services.expenses import ExpenseService
from app.services.mutations import MutationService
from app.services.reports import ReportService


@dataclass(slots=True)
class AppContainer:
    category_service: CategoryService
    expense_service: ExpenseService
    report_service: ReportService
    mutation_service: MutationService


@lru_cache(maxsize=1)
def get_container() -> AppContainer:
    settings = get_settings()
    supabase_client = create_supabase_client(settings)

    category_repository = SupabaseCategoryRepository(supabase_client)
    expense_repository = SupabaseExpenseRepository(supabase_client)
    report_repository = SupabaseReportRepository(supabase_client)
    category_service = CategoryService(category_repository)
    expense_service = ExpenseService(expense_repository)
    confirmation_service = ConfirmationService(
        ttl_seconds=settings.confirmation_ttl_seconds
    )

    return AppContainer(
        category_service=category_service,
        expense_service=expense_service,
        report_service=ReportService(report_repository),
        mutation_service=MutationService(
            category_service,
            expense_service,
            confirmation_service,
        ),
    )
