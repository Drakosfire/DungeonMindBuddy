"""Project authored Graph references from current saved Buddy pages."""

from collections.abc import Iterator
import re

from psycopg import Connection
from markdown_it import MarkdownIt

from application_state.unit_of_work import unit_of_work
from apps.live_control_server.services.plan_playable_body_target import _strip_frontmatter


_MARKDOWN = MarkdownIt("commonmark", {"html": True, "store_labels": True}).enable("table")


def graph_references(markdown: str):
    """Yield typed Graph links and their visible labels, including legacy links."""
    for block in _MARKDOWN.parse(_strip_frontmatter(markdown)):
        tokens = block.children or ()
        for opening, label, closing in zip(tokens, tokens[1:], tokens[2:]):
            href = opening.attrGet("href") if opening.type == "link_open" else None
            if (
                href
                and href.startswith(("#dmb-ref:graph-node:", "dmb-node:"))
                and opening.attrGet("title") is None
                and opening.markup != "autolink"
                and "label" not in opening.meta
                and label.type == "text"
                and label.content.strip()
                and closing.type == "link_close"
            ):
                yield href, label.content


def graph_reference_hrefs(markdown: str):
    """Yield just the destinations of the saved page's typed Graph links."""
    return (href for href, _ in graph_references(markdown))


def has_authored_prose(markdown: str) -> bool:
    """Recognize body prose while leaving typed references to their deterministic path."""
    cues = {"related", "context", "tag", "tags", "reference", "references", "see", "also", "links", "link", "source", "sources"}
    blocks = _MARKDOWN.parse(_strip_frontmatter(markdown))
    for before, inline in zip(blocks, blocks[1:]):
        if before.type != "paragraph_open" or inline.type != "inline":
            continue
        text = []
        graph_link = False
        linked_subject = False
        for token in inline.children or ():
            if token.type == "link_open":
                graph_link = (token.attrGet("href") or "").startswith(("#dmb-ref:graph-node:", "dmb-node:"))
                linked_subject |= graph_link
            elif token.type == "link_close":
                graph_link = False
            elif token.type == "text" and not graph_link:
                text.append(token.content)
        words = re.findall(r"[^\W_]+", " ".join(text).casefold())
        if len([word for word in words if word not in cues]) >= (1 if linked_subject else 2):
            return True
    return False


def has_graph_reference(markdown: str, hrefs: tuple[str, str]) -> bool:
    return any(href in hrefs for href in graph_reference_hrefs(markdown))


def read_tagged_document_context(world_id: str, entity_id: str) -> list[dict[str, str]]:
    with unit_of_work() as conn:
        candidates = tagged_document_candidates(conn, world_id, entity_id)
    return list(candidates)


def tagged_document_candidates(conn: Connection, world_id: str, entity_id: str) -> Iterator[dict[str, str]]:
    """Fetch rows now, then validate Markdown links after releasing the connection."""
    hrefs = (f"#dmb-ref:graph-node:{entity_id}", f"dmb-node:{entity_id}")
    rows = conn.execute(
        """
        SELECT page.work_object_id, page.title, revision.markdown
        FROM content.work_object AS page
        JOIN content.page_metadata AS metadata USING (work_object_id)
        JOIN content.work_revision AS revision
          ON revision.work_revision_id = page.current_revision_id
         AND revision.work_object_id = page.work_object_id
         AND revision.world_id = page.world_id
        WHERE page.world_id = %s
          AND page.kind = 'worldbuilding_source' AND page.status = 'active'
          AND metadata.visibility_state IN ('internal', 'player_safe')
          AND (strpos(revision.markdown, %s) > 0 OR strpos(revision.markdown, %s) > 0)
        ORDER BY page.updated_at DESC, page.work_object_id
        """,
        (world_id, *hrefs),
    ).fetchall()
    return (
        {"document_id": str(document_id), "title": title}
        for document_id, title, markdown in rows
        if has_graph_reference(markdown, hrefs)
    )
