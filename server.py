from mcp.server.fastmcp import FastMCP
from client import GranolaClient

mcp = FastMCP("Granola Notes")
client = GranolaClient()

def parse_prosemirror(content_node):
    """Recursively parses ProseMirror JSON to string"""
    text = ""
    if not content_node: return ""
    
    node_type = content_node.get("type")
    
    if node_type == "text":
        return content_node.get("text", "")
    
    if "content" in content_node:
        for child in content_node["content"]:
            text += parse_prosemirror(child)
            
    if node_type == "paragraph":
        text += "\n\n"
    elif node_type == "bulletList":
        text += "\n"
    elif node_type == "listItem":
        text = "- " + text + "\n"
    elif node_type == "heading":
        level = content_node.get("attrs", {}).get("level", 1)
        text = "\n" + ("#" * level) + " " + text + "\n"
        
    return text

@mcp.tool()
def list_workspaces():
    """List all Granola workspaces"""
    return client.list_workspaces()

@mcp.tool()
def list_folders():
    """List all folders/document lists"""
    raw_folders = client.list_folders()
    return [{"id": f["id"], "name": f.get("title", f.get("name")), "doc_count": len(f.get("document_ids", []))} for f in raw_folders]

@mcp.tool()
def get_recent_notes(limit: int = 5):
    """Get metadata for the most recent notes from the Inbox/All Notes"""
    # 1. Fetch from the main 'Inbox' stream
    docs = client.get_all_documents(limit=limit + 10) # Fetch a few extra to be safe
    
    if not docs:
        return "No documents found."
        
    # 2. Sort by creation date (newest first)
    # Granola dates are ISO8601 strings, so they sort alphabetically correctly
    sorted_docs = sorted(docs, key=lambda x: x.get('created_at', ''), reverse=True)
    
    # 3. Return the requested amount
    recent_docs = sorted_docs[:limit]
    
    return [
        {
            "id": d["id"],
            "title": d.get("title", "Untitled"),
            "created": d.get("created_at"),
            "workspace_id": d.get("workspace_id")
        }
        for d in recent_docs
    ]

@mcp.tool()
def read_document(document_id: str):
    """Read the full content (notes) of a document"""
    docs = client.get_documents_batch([document_id])
    if not docs: return "Document not found."
    
    doc = docs[0]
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