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
        if (not isinstance(node.get("content"), list)
                or not isinstance(node.get("attrs", {}), dict)
                or node.get("attrs", {}).get("playableElementId")):
            return False
        text = ""
        for child in node["content"]:
            if (not isinstance(child, dict) or child.get("type") != "text" or child.get("marks")
                    or not isinstance(child.get("text"), str)):
                return False
            text += child["text"]
        end = position + len(text.encode("utf-16-le")) // 2
        if index == len(content) - 1:
            # A browser range may include the separator from the previous
            # block's closing position. No character of that block is selected.
            exact = capture.from_ == position and capture.selected_text == text
            boundary = (index > 0 and capture.from_ == position - 2
                        and capture.selected_text == "\n" + text)
            return (node["type"] == "paragraph" and (exact or boundary)
                    and capture.to == end and bool(text.strip())
                    and capture.draft_markdown.rstrip().split("\n")[-1] == text)
        position = end + 2
    return False


def beat_marker(selection_id):
    return f"<!-- dmb-playable-element:v2 kind=beat id=beat:{selection_id} beat_kind=spine -->"


def scene_marker(selection_id):
    return f"<!-- dmb-playable-element:v2 kind=scene id=scene:{selection_id} -->"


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
    fragment = "### " + match[1].strip() + "\n\n" + body.strip()
    tokens = MarkdownIt().parse(fragment)
    if (sum(t.type == "heading_open" for t in tokens) != 1
            or any(t.type == "html_block" for t in tokens)
            or any(c.type == "html_inline" for t in tokens for c in t.children or [])):
        raise ValueError("A Scene must be a single editable section")
    return (beat_marker(selection.event_id) + "\n## Opening Beat\n\n"
            + scene_marker(selection.event_id) + "\n" + fragment)


def is_scene(proposal):
    return proposal.replacement_markdown.startswith(beat_marker(proposal.origin.selection_event_id) + "\n")


def require_scene_review(proposal, capture, markdown, *, application=None):
    """Keep the host identity and exact target through editable review."""
    from application_state.errors import ApplicationStateValidationError

    identity = proposal.origin.selection_event_id
    beat, scene = beat_marker(identity), scene_marker(identity)
    if not is_scene(proposal):
        return
    if (not can_promote(capture) or capture.editor_sha256 != proposal.capture.editor_sha256
            or capture.draft_sha256 != proposal.capture.draft_sha256):
        raise ApplicationStateValidationError("The original Scene paragraph changed. Request a new suggestion.")

    from markdown_it import MarkdownIt

    tokens = MarkdownIt().parse(markdown)
    if (len(tokens) < 9 or not markdown.startswith(beat + "\n## ")
            or markdown.casefold().count("dmb-playable-element:") != 2
            or any(token.type == "heading_open" for token in tokens[8:])
            or any(tokens[i].type != "html_block" or tokens[i].content.strip() != marker
                   or tokens[i+1].type != "heading_open" or tokens[i+1].tag != tag
                   or not tokens[i+2].content.strip()
                   for i, marker, tag in [(0, beat, "h2"), (4, scene, "h3")])):
        raise ApplicationStateValidationError("Keep the original Beat and Scene headings, identities and body.")
    if application is None:
        return
    before = json.loads(capture.editor_json)["content"][:-1]
    from .plan_authoring import strict_json

    editor = strict_json(application.after_editor_json)
    after = editor.get("content") if isinstance(editor, dict) else None
    if not isinstance(after, list):
        raise ApplicationStateValidationError("Missing Scene editor content")

    def matches(index, kind, level):
        if len(after) <= index or not isinstance(after[index], dict):
            return False
        node = after[index]
        attrs = node.get("attrs") or {}
        return (node.get("type") == "heading" and isinstance(attrs, dict)
                and attrs.get("level") == level and attrs.get("playableElementKind") == kind
                and attrs.get("playableElementId") == f"{kind}:{identity}"
                and attrs.get("playableElementVersion") == "v2")

    prefix = capture.draft_markdown.rstrip().rpartition("\n")[0]
    expected = (prefix + "\n" if prefix else "") + markdown.rstrip("\n")
    if (after[:len(before)] != before or not matches(len(before), "beat", 2)
            or not matches(len(before) + 1, "scene", 3)
            or len(after) <= len(before) + 2
            or any(node.get("attrs", {}).get("playableElementId")
                   for node in after[len(before)+2:] if isinstance(node, dict) and isinstance(node.get("attrs"), dict))
            or application.after_markdown.rstrip("\n") != expected):
        raise ApplicationStateValidationError("Scene placement changed. The Plan was left unchanged.")
