from __future__ import annotations

from app.config import Settings
from supabase import Client, create_client


def create_supabase_client(settings: Settings) -> Client:
    if not settings.supabase_url:
        raise ValueError("SUPABASE_URL is required")
    if not settings.supabase_service_role_key:
        raise ValueError("SUPABASE_SERVICE_ROLE_KEY is required")
    return create_client(settings.supabase_url, settings.supabase_service_role_key)
