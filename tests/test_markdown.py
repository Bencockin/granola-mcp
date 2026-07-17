from granola_mcp.markdown import prosemirror_to_markdown


def text(t, marks=None):
    node = {"type": "text", "text": t}
    if marks:
        node["marks"] = marks
    return node


def test_paragraph_and_heading():
    doc = {
        "type": "doc",
        "content": [
            {"type": "heading", "attrs": {"level": 2}, "content": [text("Agenda")]},
            {"type": "paragraph", "content": [text("Hello world")]},
        ],
    }
    assert prosemirror_to_markdown(doc) == "## Agenda\n\nHello world"


def test_bullet_list():
    doc = {
        "type": "doc",
        "content": [
            {
                "type": "bulletList",
                "content": [
                    {
                        "type": "listItem",
                        "content": [{"type": "paragraph", "content": [text("one")]}],
                    },
                    {
                        "type": "listItem",
                        "content": [{"type": "paragraph", "content": [text("two")]}],
                    },
                ],
            }
        ],
    }
    assert prosemirror_to_markdown(doc) == "- one\n- two"


def test_nested_bullet_list_indents():
    doc = {
        "type": "bulletList",
        "content": [
            {
                "type": "listItem",
                "content": [
                    {"type": "paragraph", "content": [text("parent")]},
                    {
                        "type": "bulletList",
                        "content": [
                            {
                                "type": "listItem",
                                "content": [
                                    {
                                        "type": "paragraph",
                                        "content": [text("child")],
                                    }
                                ],
                            }
                        ],
                    },
                ],
            }
        ],
    }
    assert prosemirror_to_markdown(doc) == "- parent\n  - child"


def test_ordered_list_numbers():
    doc = {
        "type": "orderedList",
        "content": [
            {
                "type": "listItem",
                "content": [{"type": "paragraph", "content": [text("first")]}],
            },
            {
                "type": "listItem",
                "content": [{"type": "paragraph", "content": [text("second")]}],
            },
        ],
    }
    assert prosemirror_to_markdown(doc) == "1. first\n2. second"


def test_marks_and_links():
    doc = {
        "type": "paragraph",
        "content": [
            text("bold", [{"type": "bold"}]),
            text(" and "),
            text("a link", [{"type": "link", "attrs": {"href": "https://x.io"}}]),
        ],
    }
    assert prosemirror_to_markdown(doc) == "**bold** and [a link](https://x.io)"


def test_code_block_and_blockquote():
    doc = {
        "type": "doc",
        "content": [
            {
                "type": "codeBlock",
                "attrs": {"language": "python"},
                "content": [text("print('hi')")],
            },
            {"type": "blockquote", "content": [
                {"type": "paragraph", "content": [text("quoted")]}
            ]},
        ],
    }
    out = prosemirror_to_markdown(doc)
    assert "```python\nprint('hi')\n```" in out
    assert "> quoted" in out


def test_empty_and_malformed_input():
    assert prosemirror_to_markdown(None) == ""
    assert prosemirror_to_markdown({}) == ""
    assert prosemirror_to_markdown({"type": "unknown", "content": [text("x")]}) == "x"
