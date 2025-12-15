import requests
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

    def list_workspaces(self):
        url = "https://api.granola.ai/v1/get-workspaces"
        resp = requests.post(url, headers=self._get_headers(), json={})
        return resp.json()

    def list_folders(self):
        # Try v2 first
        url = "https://api.granola.ai/v2/get-document-lists"
        resp = requests.post(url, headers=self._get_headers(), json={})
        if resp.status_code == 200:
            return resp.json()
        return []

    def get_documents_batch(self, doc_ids):
        url = "https://api.granola.ai/v1/get-documents-batch"
        payload = {
            "document_ids": doc_ids,
            "include_last_viewed_panel": True
        }
        resp = requests.post(url, headers=self._get_headers(), json=payload)
        return resp.json().get("documents", [])

    def get_transcript(self, doc_id):
        url = "https://api.granola.ai/v1/get-document-transcript"
        resp = requests.post(url, headers=self._get_headers(), json={"document_id": doc_id})
        if resp.status_code == 200:
            return resp.json()
        return []