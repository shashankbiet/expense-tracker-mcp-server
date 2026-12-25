from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "expense-tracker-mcp-server"
    enable_auth: bool = True
    local_user_id: str = "00000000-0000-0000-0000-000000000001"
    max_list_limit: int = 200
    confirmation_ttl_seconds: int = Field(default=300, gt=0)
    mcp_transport: Literal["stdio", "http", "sse", "streamable-http"] = "http"
    mcp_host: str = "0.0.0.0"
    mcp_port: int = Field(
        default=8000,
        ge=1,
        le=65535,
        validation_alias=AliasChoices("MCP_PORT", "PORT"),
    )
    mcp_path: str = "/mcp"

    supabase_url: str | None = None
    supabase_service_role_key: str | None = None
    fastmcp_server_base_url: str | None = Field(default=None)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
