"""Host-owned promotion of a complete trailing Plan paragraph into one Scene."""

import json
import re


def can_promote(capture):
    if (capture is None or capture.target_kind != "replace_selection"
            or capture.saved_reply is not None
            or "dmb-playable-element:" in capture.draft_markdown.casefold()):
        return False
    content = json.loads(capture.editor_json).get("content", [])
    if not content or not all(isinstance(node, dict) and node.get("type") in {"paragraph", "heading"}
                              for node in content):
        return False
    # ProseMirror offsets count UTF-16 units and both block boundaries.
    position = 1
    for index, node in enumerate(content):
        if not isinstance(node.get("content"), list):
            return False
        text = ""
        for child in node["content"]:
            if (not isinstance(child, dict) or child.get("type") != "text" or child.get("marks")
                    or not isinstance(child.get("text"), str)):
                return False
            text += child["text"]
        end = position + len(text.encode("utf-16-le")) // 2
        if index == len(content) - 1:
            return (node["type"] == "paragraph" and text == capture.selected_text
                    and (position, end) == (capture.from_, capture.to)
                    and capture.draft_markdown.rstrip().split("\n")[-1] == text)
        position = end + 2
    return False


def scene_marker(selection_id):
    return f"<!-- dmb-playable-element:v1 kind=scene id=scene:{selection_id} -->"


def project_fragment(markdown, selection):
    if "dmb-playable-element:" in markdown.casefold():
        raise ValueError("Only the Plan owner may assign playable identities")
    if getattr(selection, "selection_format", None) != "scene":
        return markdown
    from markdown_it import MarkdownIt

    title, _, body = markdown.strip().partition("\n")
    match = re.fullmatch(r"#{1,6} +(.+)", title)
    if not match or not match[1].strip() or not body.strip():
        raise ValueError("A Scene requires a title and body")
    fragment = "## " + match[1].strip() + "\n\n" + body.strip()
    tokens = MarkdownIt().parse(fragment)
    if (sum(t.type == "heading_open" for t in tokens) != 1
            or any(t.type == "html_block" for t in tokens)
            or any(c.type == "html_inline" for t in tokens for c in t.children or [])):
        raise ValueError("A Scene must be a single editable section")
    return scene_marker(selection.event_id) + "\n" + fragment
