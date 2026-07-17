"""Convert Granola's ProseMirror note JSON into readable Markdown."""

from __future__ import annotations

from typing import Any


def _text_with_marks(node: dict) -> str:
    text = node.get("text", "")
    for mark in node.get("marks", []) or []:
        mark_type = mark.get("type")
        if mark_type in ("bold", "strong"):
            text = f"**{text}**"
        elif mark_type in ("italic", "em"):
            text = f"*{text}*"
        elif mark_type == "code":
            text = f"`{text}`"
        elif mark_type == "link":
            href = (mark.get("attrs") or {}).get("href", "")
            text = f"[{text}]({href})" if href else text
    return text


def _children(node: dict, depth: int, ordered: bool = False) -> str:
    parts = []
    for i, child in enumerate(node.get("content", []) or []):
        parts.append(_render(child, depth, list_index=i + 1 if ordered else None))
    return "".join(parts)


def _render(node: Any, depth: int = 0, list_index: int | None = None) -> str:
    if not isinstance(node, dict):
        return ""
    node_type = node.get("type")

    if node_type == "text":
        return _text_with_marks(node)
    if node_type == "hardBreak":
        return "\n"
    if node_type == "horizontalRule":
        return "\n---\n\n"
    if node_type == "heading":
        level = (node.get("attrs") or {}).get("level", 1)
        return f"\n{'#' * max(1, min(6, level))} {_children(node, depth).strip()}\n\n"
    if node_type == "paragraph":
        return _children(node, depth) + "\n\n"
    if node_type == "codeBlock":
        lang = (node.get("attrs") or {}).get("language", "") or ""
        return f"```{lang}\n{_children(node, depth)}\n```\n\n"
    if node_type == "blockquote":
        inner = _children(node, depth).strip()
        quoted = "\n".join(f"> {line}" for line in inner.splitlines())
        return quoted + "\n\n"
    if node_type == "bulletList":
        return _children(node, depth) + ("\n" if depth == 0 else "")
    if node_type == "orderedList":
        return _children(node, depth, ordered=True) + ("\n" if depth == 0 else "")
    if node_type == "listItem":
        indent = "  " * depth
        marker = f"{list_index}." if list_index is not None else "-"
        inner = ""
        for child in node.get("content", []) or []:
            if isinstance(child, dict) and child.get("type") in (
                "bulletList",
                "orderedList",
            ):
                inner += "\n" + _render(child, depth + 1).rstrip("\n")
            else:
                inner += _render(child, depth).strip()
        return f"{indent}{marker} {inner.strip()}\n" if inner.strip() else ""

    # Unknown container (doc, etc.) — render children.
    return _children(node, depth)


def prosemirror_to_markdown(root: Any) -> str:
    """Render a ProseMirror document node to Markdown text."""
    rendered = _render(root)
    # Collapse runs of 3+ newlines left behind by nested blocks.
    while "\n\n\n" in rendered:
        rendered = rendered.replace("\n\n\n", "\n\n")
    return rendered.strip()
