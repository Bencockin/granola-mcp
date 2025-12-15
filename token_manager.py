import json
import os
import time
from pathlib import Path

# Path to the file you found
GRANOLA_STATE_FILE = Path.home() / "Library/Application Support/Granola/supabase.json"

class TokenManager:
    def __init__(self):
        if not GRANOLA_STATE_FILE.exists():
            raise FileNotFoundError(f"Could not find Granola state file at: {GRANOLA_STATE_FILE}")

    def get_access_token(self):
        """Reads the latest access token directly from Granola's local state."""
        try:
            with open(GRANOLA_STATE_FILE, "r") as f:
                data = json.load(f)
            
            # The 'workos_tokens' field is a JSON string *inside* the JSON object
            if "workos_tokens" not in data:
                raise ValueError("No 'workos_tokens' found in supabase.json")
                
            tokens = json.loads(data["workos_tokens"])
            access_token = tokens.get("access_token")
            
            # Optional: Check if expired, though the app usually keeps this fresh
            # expires_in = tokens.get("expires_in", 0) 
            # obtained_at = tokens.get("obtained_at", 0)
            
            if not access_token:
                raise ValueError("No access token found in token data")
                
            return access_token

        except Exception as e:
            raise Exception(f"Error reading Granola token: {e}. Try opening the Granola app to refresh it.")