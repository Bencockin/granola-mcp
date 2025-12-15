import json
import os
import time
import requests
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

TOKEN_FILE = Path("granola_tokens.json")
WORKOS_AUTH_URL = "https://api.workos.com/user_management/authenticate"

class TokenManager:
    def __init__(self):
        self.client_id = os.getenv("GRANOLA_CLIENT_ID")
        self.initial_refresh_token = os.getenv("GRANOLA_INITIAL_REFRESH_TOKEN")
        
        if not self.client_id or not self.initial_refresh_token:
            raise ValueError("Missing GRANOLA_CLIENT_ID or GRANOLA_INITIAL_REFRESH_TOKEN in .env")

    def _load_tokens(self):
        if not TOKEN_FILE.exists():
            return None
        try:
            with open(TOKEN_FILE, "r") as f:
                return json.load(f)
        except json.JSONDecodeError:
            return None

    def _save_tokens(self, access_token, refresh_token, expires_in):
        data = {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "expires_at": time.time() + expires_in
        }
        with open(TOKEN_FILE, "w") as f:
            json.dump(data, f, indent=2)
        return data

    def get_access_token(self):
        tokens = self._load_tokens()
        
        # Scenario 1: First run (no file), use env var
        if not tokens:
            return self._refresh_token(self.initial_refresh_token)

        # Scenario 2: Token valid (with 5 min buffer)
        if tokens["expires_at"] > time.time() + 300:
            return tokens["access_token"]

        # Scenario 3: Token expired, rotate it
        return self._refresh_token(tokens["refresh_token"])

    def _refresh_token(self, refresh_token_to_use):
        payload = {
            "client_id": self.client_id,
            "grant_type": "refresh_token",
            "refresh_token": refresh_token_to_use
        }
        
        response = requests.post(WORKOS_AUTH_URL, json=payload)
        
        if response.status_code != 200:
            raise Exception(f"Failed to refresh token: {response.text}")
            
        data = response.json()
        
        # CRITICAL: Save immediately
        new_tokens = self._save_tokens(
            data["access_token"], 
            data["refresh_token"], 
            data["expires_in"]
        )
        return new_tokens["access_token"]