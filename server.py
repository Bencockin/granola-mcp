from mcp.server.fastmcp import FastMCP
from client import GranolaClient
import json

# Initialize Server
mcp = FastMCP("Granola Notes")
client = GranolaClient()

def parse_prosemirror(content_node):
    """Recursively parses ProseMirror JSON to string"""
    text = ""
    if not content_node: return ""
    
    node_type = content_node.get("type")
    
    if node_type == "text":
        return content_node.get("text", "")
    
    # Handle children
    if "content" in content_node:
        for child in content_node["content"]:
            text += parse_prosemirror(child)
            
    # Basic formatting
    if node_type == "paragraph":
        text += "\n\n"
    elif node_type == "bulletList":
        text += "\n"
    elif node_type == "listItem":
        text = "- " + text + "\n"
        
    return text

@mcp.tool()
def list_workspaces():
    """List all Granola workspaces (organizations)"""
    return client.list_workspaces()

@mcp.tool()
def list_folders():
    """List all folders/document lists"""
    raw_folders = client.list_folders()
    # Simplify output for LLM
    return [{"id": f["id"], "name": f.get("title", f.get("name")), "doc_count": len(f.get("document_ids", []))} for f in raw_folders]

@mcp.tool()
def get_recent_notes(limit: int = 5):
    """Get most recent notes/documents metadata"""
    # Granola doesn't have a simple "recent" endpoint, 
    # so we grab folders and look at the first few docs of the first folder
    # This is a basic implementation
    folders = client.list_folders()
    if not folders: return "No folders found."
    
    # Grab IDs from first folder as proxy for 'recent' or 'active'
    all_ids = []
    for f in folders:
        ids = f.get("document_ids", []) or [d["id"] for d in f.get("documents", [])]
        all_ids.extend(ids)
        
    # Fetch details for first 'limit' IDs
    target_ids = all_ids[:limit]
    if not target_ids: return "No documents found."
    
    docs = client.get_documents_batch(target_ids)
    return [{"id": d["id"], "title": d["title"], "created": d["created_at"]} for d in docs]

@mcp.tool()
def read_document(document_id: str):
    """Read the full content (notes) of a document"""
    docs = client.get_documents_batch([document_id])
    if not docs:
        return "Document not found."
    
    doc = docs[0]
    # Extract ProseMirror content
    try:
        content_root = doc["last_viewed_panel"]["content"]
        markdown_text = parse_prosemirror(content_root)
        return f"# {doc['title']}\n\n{markdown_text}"
    except Exception as e:
        return f"Error parsing document content: {str(e)}"

@mcp.tool()
def get_transcript(document_id: str):
    """Get the raw transcript of the meeting"""
    transcripts = client.get_transcript(document_id)
    output = ""
    for t in transcripts:
        output += f"[{t.get('start_timestamp')}] {t.get('source')}: {t.get('text')}\n"
    return output

if __name__ == "__main__":
    mcp.run()