"""Reads the Granola desktop app's auth token from its local state files.

Granola has changed where it stores credentials over time:

- Older builds:  ``supabase.json`` with a ``workos_tokens`` JSON-string field.
- Current builds: ``stored-accounts.json``, either a top-level token bundle or a
  multi-account ``{"accounts": [{"tokens": {...}}]}`` structure.
- Granola v6+ additionally encrypts some state files (``*.json.enc`` +
  ``storage.dek`` via Electron safeStorage). Encrypted-only installs cannot be
  read by this server; the official Granola MCP (https://mcp.granola.ai/mcp)
  is the fallback in that case.
"""

from __future__ import annotations

import base64
import json
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator, Optional

TOKEN_ENV_VAR = "GRANOLA_TOKEN"
AUTH_PATH_ENV_VAR = "GRANOLA_AUTH_PATH"

# Keys under which Granola nests a token bundle, in preference order.
_BUNDLE_KEYS = ("workos_tokens", "tokens", "cognito_tokens")


class AuthError(Exception):
    """Raised when no usable Granola access token can be found."""


@dataclass
class TokenInfo:
    access_token: str
    source: str  # file path or "environment"
    expires_at: Optional[float] = None  # unix epoch seconds, if known

    @property
    def is_expired(self) -> bool:
        return self.expires_at is not None and self.expires_at <= time.time()

    @property
    def expires_in_seconds(self) -> Optional[int]:
        if self.expires_at is None:
            return None
        return int(self.expires_at - time.time())


def granola_data_dir() -> Path:
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Granola"
    if os.name == "nt":
        appdata = os.environ.get("APPDATA")
        base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
        return base / "Granola"
    return Path.home() / ".config" / "Granola"


def candidate_auth_files() -> Iterator[Path]:
    override = os.environ.get(AUTH_PATH_ENV_VAR)
    if override:
        yield Path(override).expanduser()
        return
    base = granola_data_dir()
    yield base / "stored-accounts.json"
    yield base / "supabase.json"


def _as_dict(value: Any) -> Optional[dict]:
    """Granola stores token bundles both as objects and as JSON strings."""
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (ValueError, TypeError):
            return None
    return value if isinstance(value, dict) else None


def _token_from_bundle(bundle: Any) -> Optional[str]:
    bundle = _as_dict(bundle)
    if bundle:
        token = bundle.get("access_token")
        if isinstance(token, str) and token:
            return token
    return None


def _extract_token(data: dict) -> Optional[str]:
    accounts = data.get("accounts")
    if isinstance(accounts, list):
        for account in accounts:
            account = _as_dict(account)
            if not account:
                continue
            for key in _BUNDLE_KEYS:
                token = _token_from_bundle(account.get(key))
                if token:
                    return token
    for key in _BUNDLE_KEYS:
        token = _token_from_bundle(data.get(key))
        if token:
            return token
    return None


def _jwt_expiry(token: str) -> Optional[float]:
    """Best-effort read of the ``exp`` claim; returns None for opaque tokens."""
    try:
        payload_b64 = token.split(".")[1]
        payload_b64 += "=" * (-len(payload_b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(payload_b64))
        exp = payload.get("exp")
        return float(exp) if exp is not None else None
    except Exception:
        return None


class TokenManager:
    """Finds a Granola access token. Never raises at construction time so the
    MCP server can start (and report a useful error) even when Granola isn't
    installed or logged in."""

    def get_token_info(self) -> TokenInfo:
        env_token = os.environ.get(TOKEN_ENV_VAR)
        if env_token:
            return TokenInfo(env_token, "environment", _jwt_expiry(env_token))

        errors: list[str] = []
        found_any_file = False
        for path in candidate_auth_files():
            if not path.exists():
                continue
            found_any_file = True
            try:
                data = json.loads(path.read_text())
            except (ValueError, OSError) as exc:
                errors.append(f"{path}: unreadable ({exc})")
                continue
            token = _extract_token(data)
            if token:
                return TokenInfo(token, str(path), _jwt_expiry(token))
            errors.append(f"{path}: no access token found in file")

        base = granola_data_dir()
        if not found_any_file:
            hint = (
                f"No Granola auth file found (looked for stored-accounts.json and "
                f"supabase.json under {base}). "
            )
            if (base / "supabase.json.enc").exists() or (base / "storage.dek").exists():
                hint += (
                    "This Granola install uses encrypted state (v6+), which this "
                    "server cannot read. Use Granola's official MCP server "
                    "(https://mcp.granola.ai/mcp) instead."
                )
            elif not base.exists():
                hint += "Is the Granola desktop app installed on this machine?"
            else:
                hint += "Open the Granola app and make sure you are logged in."
            raise AuthError(hint)
        raise AuthError(
            "Granola auth file(s) found but no access token could be extracted: "
            + "; ".join(errors)
            + ". Open the Granola app to refresh your login."
        )

    def get_access_token(self) -> str:
        return self.get_token_info().access_token

    def describe(self) -> dict:
        """Diagnostic snapshot used by the auth_status tool."""
        base = granola_data_dir()
        status: dict[str, Any] = {
            "granola_data_dir": str(base),
            "data_dir_exists": base.exists(),
            "candidate_files": {
                str(p): p.exists() for p in candidate_auth_files()
            },
            "encrypted_state_detected": (base / "supabase.json.enc").exists()
            or (base / "storage.dek").exists(),
            "env_token_set": bool(os.environ.get(TOKEN_ENV_VAR)),
        }
        try:
            info = self.get_token_info()
            status["token_found"] = True
            status["token_source"] = info.source
            status["token_expired"] = info.is_expired
            if info.expires_in_seconds is not None:
                status["token_expires_in_seconds"] = info.expires_in_seconds
        except AuthError as exc:
            status["token_found"] = False
            status["error"] = str(exc)
        return status
