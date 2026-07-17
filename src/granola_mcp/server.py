"""MCP server exposing Granola meetings, notes, and transcripts."""

from __future__ import annotations

from typing import Optional

from mcp.server.fastmcp import FastMCP

from .api import GranolaAPIError, GranolaClient
from .markdown import prosemirror_to_markdown

mcp = FastMCP("Granola Notes")
client = GranolaClient()

# Transcript "source" values map to who was speaking.
_SPEAKER_LABELS = {"microphone": "Me", "system": "Them"}


def _meeting_summary(doc: dict) -> dict:
    return {
        "id": doc.get("id"),
        "title": doc.get("title") or "Untitled",
        "created_at": doc.get("created_at"),
        "updated_at": doc.get("updated_at"),
        "workspace_id": doc.get("workspace_id"),
    }


@mcp.tool()
def auth_status() -> dict:
    """Check whether this server can authenticate with Granola.

    Run this first when other tools fail: it reports which local Granola
    auth files exist, whether a token was found, and whether it is expired.
    """
    return client.tm.describe()


@mcp.tool()
def list_workspaces() -> list | str:
    """List all Granola workspaces the logged-in user belongs to."""
    try:
        return client.list_workspaces()
    except GranolaAPIError as e:
        return f"Error: {e}"


@mcp.tool()
def list_folders() -> list | str:
    """List Granola folders (document lists) with their names and sizes."""
    try:
        folders = client.list_folders()
    except GranolaAPIError as e:
        return f"Error: {e}"
    return [
        {
            "id": f.get("id"),
            "name": f.get("title") or f.get("name") or "Untitled",
            "description": f.get("description"),
            "document_count": len(f.get("document_ids") or []),
        }
        for f in folders
    ]


@mcp.tool()
def list_meetings(limit: int = 10, search: Optional[str] = None) -> list | str:
    """List recent Granola meetings (newest first), returning id, title and dates.

    Args:
        limit: Maximum number of meetings to return.
        search: Optional case-insensitive text to match against meeting titles.
    """
    try:
        # Over-fetch when searching so title matches beyond `limit` are found.
        fetch = max(limit, 100) if search else limit
        docs = client.get_documents(limit=fetch)
    except GranolaAPIError as e:
        return f"Error: {e}"
    if search:
        needle = search.lower()
        docs = [d for d in docs if needle in (d.get("title") or "").lower()]
    docs = sorted(docs, key=lambda d: d.get("created_at") or "", reverse=True)
    results = [_meeting_summary(d) for d in docs[:limit]]
    return results or "No meetings found."


@mcp.tool()
def list_folder_meetings(folder: str, limit: int = 25) -> list | str:
    """List meetings inside a specific Granola folder.

    Args:
        folder: Folder id or (case-insensitive) folder name.
        limit: Maximum number of meetings to return.
    """
    try:
        folders = client.list_folders()
        match = next(
            (
                f
                for f in folders
                if f.get("id") == folder
                or (f.get("title") or f.get("name") or "").lower() == folder.lower()
            ),
            None,
        )
        if not match:
            names = [f.get("title") or f.get("name") or "?" for f in folders]
            return f"Folder '{folder}' not found. Available folders: {', '.join(names)}"
        doc_ids = (match.get("document_ids") or [])[:limit]
        docs = client.get_documents_batch(doc_ids)
    except GranolaAPIError as e:
        return f"Error: {e}"
    docs = sorted(docs, key=lambda d: d.get("created_at") or "", reverse=True)
    return [_meeting_summary(d) for d in docs] or "Folder is empty."


@mcp.tool()
def get_meeting_notes(document_id: str) -> str:
    """Read a meeting's notes (the AI-enhanced summary panel) as Markdown.

    Use list_meetings first to find the document_id.
    """
    try:
        docs = client.get_documents_batch([document_id])
    except GranolaAPIError as e:
        return f"Error: {e}"
    if not docs:
        return f"Document '{document_id}' not found."
    doc = docs[0]
    title = doc.get("title") or "Untitled"
    panel = doc.get("last_viewed_panel") or {}
    content = panel.get("content")
    if not content:
        # Fall back to the user's raw notes if no AI panel exists.
        content = doc.get("notes")
    if not content:
        return f"# {title}\n\n(No notes content available for this meeting.)"
    body = prosemirror_to_markdown(content)
    created = doc.get("created_at") or "unknown date"
    return f"# {title}\n\n*Created: {created}*\n\n{body}"


@mcp.tool()
def get_meeting_transcript(document_id: str, include_timestamps: bool = True) -> str:
    """Get the raw meeting transcript with speaker labels (Me/Them).

    Args:
        document_id: The meeting id from list_meetings.
        include_timestamps: Prefix each line with its start timestamp.
    """
    try:
        segments = client.get_transcript(document_id)
    except GranolaAPIError as e:
        return f"Error: {e}"
    if not segments:
        return "No transcript available for this meeting."
    lines = []
    for seg in segments:
        speaker = _SPEAKER_LABELS.get(seg.get("source"), seg.get("source") or "?")
        text = (seg.get("text") or "").strip()
        if not text:
            continue
        if include_timestamps:
            ts = (seg.get("start_timestamp") or "")[11:19]  # HH:MM:SS from ISO8601
            lines.append(f"[{ts}] {speaker}: {text}")
        else:
            lines.append(f"{speaker}: {text}")
    return "\n".join(lines) or "Transcript is empty."


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
