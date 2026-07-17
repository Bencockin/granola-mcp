"""Thin client for Granola's (unofficial) desktop API at api.granola.ai."""

from __future__ import annotations

import os
import sys
from typing import Any, Optional

import httpx

from .auth import AuthError, TokenManager

BASE_URL = "https://api.granola.ai"
# The desktop app's identity headers; some endpoints reject unknown clients.
CLIENT_VERSION = os.environ.get("GRANOLA_CLIENT_VERSION", "6.4.0")


class GranolaAPIError(Exception):
    """API-level failure with a message safe to surface to the MCP client."""


def _log(msg: str) -> None:
    print(f"[granola-mcp] {msg}", file=sys.stderr)


class GranolaClient:
    def __init__(self, token_manager: Optional[TokenManager] = None):
        self.tm = token_manager or TokenManager()
        self._http = httpx.Client(
            base_url=BASE_URL,
            timeout=30.0,
            headers={
                "User-Agent": f"Granola/{CLIENT_VERSION}",
                "X-Client-Version": CLIENT_VERSION,
                "Content-Type": "application/json",
            },
        )

    def _post(self, path: str, payload: dict) -> Any:
        try:
            token = self.tm.get_access_token()
        except AuthError as exc:
            raise GranolaAPIError(f"Not authenticated: {exc}") from exc

        resp = self._http.post(
            path, json=payload, headers={"Authorization": f"Bearer {token}"}
        )
        if resp.status_code == 401:
            # The desktop app rotates tokens; re-read from disk once and retry.
            _log("401 from API; re-reading token from disk and retrying once")
            try:
                token = self.tm.get_access_token()
            except AuthError as exc:
                raise GranolaAPIError(f"Not authenticated: {exc}") from exc
            resp = self._http.post(
                path, json=payload, headers={"Authorization": f"Bearer {token}"}
            )
            if resp.status_code == 401:
                raise GranolaAPIError(
                    "Granola rejected the access token (401). The token on disk "
                    "is stale — open the Granola desktop app so it refreshes its "
                    "login, then try again."
                )
        if resp.status_code != 200:
            raise GranolaAPIError(
                f"Granola API {path} returned {resp.status_code}: {resp.text[:300]}"
            )
        try:
            return resp.json()
        except ValueError as exc:
            raise GranolaAPIError(f"Granola API {path} returned non-JSON") from exc

    @staticmethod
    def _unwrap(data: Any, *keys: str) -> list:
        """API responses are inconsistently wrapped; find the list inside."""
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            for key in keys:
                value = data.get(key)
                if isinstance(value, list):
                    return value
        return []

    def list_workspaces(self) -> list:
        data = self._post("/v1/get-workspaces", {})
        return self._unwrap(data, "workspaces", "data")

    def list_folders(self) -> list:
        data = self._post(
            "/v1/get-document-lists-metadata",
            {"include_document_ids": True, "include_only_joined_lists": False},
        )
        return self._unwrap(data, "lists", "document_lists", "data")

    def get_documents(self, limit: int = 25, offset: int = 0) -> list:
        data = self._post(
            "/v2/get-documents",
            {"limit": limit, "offset": offset, "include_last_viewed_panel": False},
        )
        return self._unwrap(data, "docs", "documents")

    def get_documents_batch(self, doc_ids: list[str]) -> list:
        if not doc_ids:
            return []
        data = self._post(
            "/v1/get-documents-batch",
            {"document_ids": doc_ids, "include_last_viewed_panel": True},
        )
        return self._unwrap(data, "documents", "docs")

    def get_transcript(self, doc_id: str) -> list:
        data = self._post("/v1/get-document-transcript", {"document_id": doc_id})
        return self._unwrap(data, "transcript", "segments")
