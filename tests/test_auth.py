from __future__ import annotations

from types import SimpleNamespace

import pytest

from app import auth
from app.config import Settings


def _settings(
    *,
    enable_auth: bool,
    local_user_id: str = "00000000-0000-0000-0000-000000000001",
) -> Settings:
    return Settings(
        enable_auth=enable_auth,
        local_user_id=local_user_id,
        supabase_url="https://example.supabase.co",
        supabase_service_role_key="sb_secret_x",
        fastmcp_server_base_url="https://example.com",
    )


def test_remote_server_defaults() -> None:
    settings = Settings(_env_file=None)

    assert settings.mcp_transport == "http"
    assert settings.mcp_host == "0.0.0.0"
    assert settings.mcp_port == 8000
    assert settings.mcp_path == "/mcp"


def test_server_port_prefers_platform_port(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PORT", "9000")

    assert Settings(_env_file=None).mcp_port == 9000


def test_server_port_prefers_mcp_port(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PORT", "9000")
    monkeypatch.setenv("MCP_PORT", "9001")

    assert Settings(_env_file=None).mcp_port == 9001


def test_require_user_id_returns_local_user_when_auth_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        auth,
        "get_settings",
        lambda: _settings(
            enable_auth=False, local_user_id=" 11111111-1111-1111-1111-111111111111 "
        ),
    )
    monkeypatch.setattr(auth, "get_access_token", lambda: None)

    assert auth.require_user_id() == "11111111-1111-1111-1111-111111111111"


def test_require_user_id_rejects_empty_local_user_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        auth, "get_settings", lambda: _settings(enable_auth=False, local_user_id="   ")
    )
    monkeypatch.setattr(auth, "get_access_token", lambda: None)

    with pytest.raises(ValueError, match="LOCAL_USER_ID cannot be empty"):
        auth.require_user_id()


def test_require_user_id_requires_uuid_when_auth_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        auth,
        "get_settings",
        lambda: _settings(enable_auth=False, local_user_id="local-user"),
    )
    monkeypatch.setattr(auth, "get_access_token", lambda: None)

    with pytest.raises(ValueError, match="LOCAL_USER_ID must be a valid UUID"):
        auth.require_user_id()


def test_require_user_id_requires_token_when_auth_enabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(auth, "get_settings", lambda: _settings(enable_auth=True))
    monkeypatch.setattr(auth, "get_access_token", lambda: None)

    with pytest.raises(PermissionError, match="Missing authenticated access token"):
        auth.require_user_id()


def test_require_user_id_returns_subject_when_auth_enabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(auth, "get_settings", lambda: _settings(enable_auth=True))
    monkeypatch.setattr(
        auth,
        "get_access_token",
        lambda: SimpleNamespace(claims={"sub": " user-1 "}),
    )

    assert auth.require_user_id() == "user-1"
