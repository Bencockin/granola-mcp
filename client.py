import requests
import sys
import json
from token_manager import TokenManager

class GranolaClient:
    def __init__(self):
        self.tm = TokenManager()
        self.base_headers = {
            "User-Agent": "Granola/5.354.0",
            "X-Client-Version": "5.354.0",
            "Content-Type": "application/json"
        }

    def _get_headers(self):
        token = self.tm.get_access_token()
        return {**self.base_headers, "Authorization": f"Bearer {token}"}

    def _log(self, msg):
        """Helper to print logs to stderr so they show up in MCP console"""
        print(f"[Granola Client] {msg}", file=sys.stderr)

    def list_workspaces(self):
        url = "https://api.granola.ai/v1/get-workspaces"
        try:
            resp = requests.post(url, headers=self._get_headers(), json={})
            self._log(f"Workspaces Status: {resp.status_code}")
            
            if resp.status_code != 200:
                self._log(f"Error response: {resp.text}")
                return []

            data = resp.json()
            # Handle if API returns a dict wrapper instead of a list
            if isinstance(data, dict):
                self._log(f"Received dict instead of list for workspaces: {data.keys()}")
                return data.get('workspaces', data.get('data', []))
            return data
            
        except Exception as e:
            self._log(f"Failed to list workspaces: {e}")
            return []

    def list_folders(self):
        # Using v2 endpoint
        url = "https://api.granola.ai/v2/get-document-lists"
        try:
            resp = requests.post(url, headers=self._get_headers(), json={})
            self._log(f"Folders Status: {resp.status_code}")

            if resp.status_code != 200:
                self._log(f"Error listing folders: {resp.text}")
                return []
            
            data = resp.json()
            
            # CRITICAL FIX: The error happened here. 
            # If data is a dict (e.g. {"error": "..."} or {"lists": [...]}), we must handle it.
            if isinstance(data, dict):
                self._log(f"Debug: API returned a dict: {json.dumps(data)[:200]}...")
                # Try to find the list inside common keys
                if "document_lists" in data: return data["document_lists"]
                if "lists" in data: return data["lists"]
                if "data" in data: return data["data"]
                
                # If it looks like an error, return empty
                return []
                
            return data

        except Exception as e:
            self._log(f"Exception in list_folders: {e}")
            return []

    def get_documents_batch(self, doc_ids):
        if not doc_ids: return []
        url = "https://api.granola.ai/v1/get-documents-batch"
        try:
            payload = {
                "document_ids": doc_ids,
                "include_last_viewed_panel": True
            }
            resp = requests.post(url, headers=self._get_headers(), json=payload)
            
            if resp.status_code != 200:
                self._log(f"Error fetching batch: {resp.status_code}")
                return []
                
            data = resp.json()
            # Handle { "documents": [...] } vs { "docs": [...] }
            return data.get("documents", data.get("docs", []))
            
        except Exception as e:
            self._log(f"Exception in batch fetch: {e}")
            return []

    def get_transcript(self, doc_id):
        url = "https://api.granola.ai/v1/get-document-transcript"
        try:
            resp = requests.post(url, headers=self._get_headers(), json={"document_id": doc_id})
            if resp.status_code == 200:
                return resp.json()
            return []
        except Exception as e:
            self._log(f"Error fetching transcript: {e}")
            return []

    def get_all_documents(self, limit=50):
        """Fetches the user's main document stream (Inbox/All Notes)"""
        url = "https://api.granola.ai/v2/get-documents"
        try:
            payload = {
                "limit": limit,
                "offset": 0,
                "include_last_viewed_panel": False  # Set False for speed when listing
            }
            resp = requests.post(url, headers=self._get_headers(), json=payload)
            
            if resp.status_code != 200:
                self._log(f"Error fetching main feed: {resp.status_code}")
                return []
            
            data = resp.json()
            # The v2 endpoint typically returns { "docs": [...] }
            return data.get("docs", [])
            
        except Exception as e:
            self._log(f"Exception in get_all_documents: {e}")
            return []