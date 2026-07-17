import base64
import json
import time

import pytest

from granola_mcp import auth
from granola_mcp.auth import AuthError, TokenManager


def _jwt(exp: float) -> str:
    payload = base64.urlsafe_b64encode(json.dumps({"exp": exp}).encode()).decode()
    return f"header.{payload.rstrip('=')}.sig"


@pytest.fixture
def granola_dir(tmp_path, monkeypatch):
    monkeypatch.delenv(auth.TOKEN_ENV_VAR, raising=False)
    monkeypatch.delenv(auth.AUTH_PATH_ENV_VAR, raising=False)
    monkeypatch.setattr(auth, "granola_data_dir", lambda: tmp_path)
    return tmp_path


def test_legacy_supabase_json(granola_dir):
    bundle = json.dumps({"access_token": "legacy-token"})
    (granola_dir / "supabase.json").write_text(json.dumps({"workos_tokens": bundle}))
    info = TokenManager().get_token_info()
    assert info.access_token == "legacy-token"
    assert info.source.endswith("supabase.json")


def test_stored_accounts_multi_account(granola_dir):
    data = {"accounts": [{"tokens": {"access_token": "new-token"}}]}
    (granola_dir / "stored-accounts.json").write_text(json.dumps(data))
    assert TokenManager().get_access_token() == "new-token"


def test_stored_accounts_workos_string_bundle(granola_dir):
    data = {"workos_tokens": json.dumps({"access_token": "wos-token"})}
    (granola_dir / "stored-accounts.json").write_text(json.dumps(data))
    assert TokenManager().get_access_token() == "wos-token"


def test_stored_accounts_preferred_over_legacy(granola_dir):
    (granola_dir / "stored-accounts.json").write_text(
        json.dumps({"accounts": [{"tokens": {"access_token": "new"}}]})
    )
    (granola_dir / "supabase.json").write_text(
        json.dumps({"workos_tokens": json.dumps({"access_token": "old"})})
    )
    assert TokenManager().get_access_token() == "new"


def test_env_token_override(granola_dir, monkeypatch):
    monkeypatch.setenv(auth.TOKEN_ENV_VAR, "env-token")
    info = TokenManager().get_token_info()
    assert info.access_token == "env-token"
    assert info.source == "environment"


def test_missing_files_raises_with_hint(granola_dir):
    with pytest.raises(AuthError, match="No Granola auth file found"):
        TokenManager().get_access_token()


def test_encrypted_install_detected(granola_dir):
    (granola_dir / "supabase.json.enc").write_text("garbage")
    with pytest.raises(AuthError, match="official MCP server"):
        TokenManager().get_access_token()


def test_jwt_expiry_parsed(granola_dir):
    exp = time.time() + 3600
    data = {"accounts": [{"tokens": {"access_token": _jwt(exp)}}]}
    (granola_dir / "stored-accounts.json").write_text(json.dumps(data))
    info = TokenManager().get_token_info()
    assert info.expires_at == pytest.approx(exp)
    assert not info.is_expired


def test_expired_jwt_flagged(granola_dir):
    data = {"accounts": [{"tokens": {"access_token": _jwt(time.time() - 10)}}]}
    (granola_dir / "stored-accounts.json").write_text(json.dumps(data))
    assert TokenManager().get_token_info().is_expired


def test_describe_reports_status(granola_dir):
    status = TokenManager().describe()
    assert status["token_found"] is False
    assert "error" in status
