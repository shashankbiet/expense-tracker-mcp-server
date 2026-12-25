from __future__ import annotations

from uuid import UUID

from fastmcp.server.auth import AuthProvider
from fastmcp.server.auth.providers.supabase import SupabaseProvider
from fastmcp.server.dependencies import get_access_token

from app.config import Settings, get_settings


def build_auth_provider(settings: Settings) -> AuthProvider | None:
    if not settings.enable_auth:
        return None
    if not settings.supabase_url:
        raise ValueError("SUPABASE_URL is required when auth is enabled")
    if not settings.fastmcp_server_base_url:
        raise ValueError("FASTMCP_SERVER_BASE_URL is required when auth is enabled")

    return SupabaseProvider(
        project_url=settings.supabase_url,
        base_url=settings.fastmcp_server_base_url,
    )


def require_user_id() -> str:
    settings = get_settings()
    if not settings.enable_auth:
        local_user_id = settings.local_user_id.strip()
        if not local_user_id:
            raise ValueError("LOCAL_USER_ID cannot be empty when auth is disabled")
        try:
            return str(UUID(local_user_id))
        except ValueError as exc:
            raise ValueError(
                "LOCAL_USER_ID must be a valid UUID when auth is disabled"
            ) from exc

    access_token = get_access_token()
    if access_token is None:
        raise PermissionError("Missing authenticated access token")

    subject = access_token.claims.get("sub")
    if not isinstance(subject, str) or not subject.strip():
        raise PermissionError("Access token missing subject claim")
    return subject.strip()
