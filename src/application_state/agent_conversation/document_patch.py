"""Apply one exact edit to the body of an already identified Page."""
from hashlib import sha256
from typing import Literal

from pydantic import BaseModel, ConfigDict

from application_state.content import page_presentation as presentation
from application_state.content.document_outline import DocumentOutline
from .document_move import InsertedBlocks
from application_state.content.markdown_source_blocks import placement_spans


class PatchFields(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    target: Literal["named", "previous", "unresolved"]
    title: str
    operation: Literal["replace", "before", "after", "append", "rewrite", "clarify", "unsupported"]
    replacement: str


class Patch(PatchFields):
    original: str

    def _position(self, markdown, envelope):
        body = markdown[len(envelope):]
        left = body.find(self.original)
        if left < 0 or left != body.rfind(self.original):
            raise ValueError("Expected one unambiguous original span")
        return left

    def apply(self, markdown, layout):
        envelope = presentation.leading_yaml(markdown)
        body = markdown[len(envelope):]
        quote, text = self.original, self.replacement
        if (self.target == "unresolved" or self.operation in ("clarify", "unsupported")
                or "\x00" in text or "\r" in text):
            raise ValueError("No usable document edit")
        if self.operation in ("append", "rewrite"):
            if quote or not text.strip() or layout is not None:
                raise ValueError("Whole-body operation requires plain Markdown")
            if self.operation == "append" and body:
                trailing = len(body) - len(body.rstrip("\n"))
                leading = len(text) - len(text.lstrip("\n"))
                # Both sides describe the same paragraph boundary.
                gap = max(2, trailing, leading)
                text = body + "\n" * (gap - trailing) + text[leading:]
            updated = envelope + text
            start, end = 0, 0
        else:
            if not quote.strip():
                raise ValueError("Empty original span")
            left = self._position(markdown, envelope)
            if self.operation == "before":
                text += quote
            elif self.operation == "after":
                text = quote + text
            start = len((envelope + body[:left]).encode())
            end = start + len(quote.encode())
            updated = envelope + body[:left] + text + body[left + len(quote):]
        if (not updated[len(envelope):].strip() or updated == markdown
                or presentation.leading_yaml(updated) != envelope):
            raise ValueError("Empty, unchanged or altered document envelope")
        return updated, presentation.rebind_paragraph(
            layout, updated, start, end, len(updated.encode()) - len(markdown.encode()))


class SelectedPatch(Patch):
    """Local selection on the exact saved source. Never part of the writer schema."""

    source_sha256: str
    start_char: int

    def _position(self, markdown, envelope):
        if (sha256(markdown.encode()).hexdigest() != self.source_sha256
                or self.start_char < len(envelope)
                or not markdown.startswith(self.original, self.start_char)):
            raise ValueError("Document selection changed")
        return self.start_char - len(envelope)


class SectionInsert(Patch):
    """A host-resolved boundary on the exact plain saved body."""

    operation: Literal["section_start", "section_end"]
    outline: DocumentOutline
    section_id: str

    def apply(self, markdown, layout):
        before = self.outline
        edge = "start" if self.operation == "section_start" else "end"
        at_byte = before.resolve(document_id=before.document_id, revision=before.revision,
                                 markdown=markdown, selected=(self.section_id,), edge=edge)
        parent = next(s for s in before.sections if s.key == self.section_id)
        raw = markdown.encode()
        if (layout is not None or self.target == "unresolved" or self.original
                or not self.replacement.strip() or "\x00" in self.replacement or "\r" in self.replacement):
            raise ValueError("Invalid section insertion")
        left, right = raw[:at_byte], raw[at_byte:]
        payload = self.replacement.strip("\n").encode()
        gap = b"\n" * max(0, 2 - (len(left) - len(left.rstrip(b"\n"))))
        following = right.replace(b"\r\n", b"\n")
        separator = b"\n" * max(0, 2 - (len(following) - len(following.lstrip(b"\n")))) if right else b""
        inserted = gap + payload + separator
        updated = (left + inserted + right).decode()
        # A fence or callout may consume existing prose even without changing
        # any headings. The first following block must retain its boundary.
        prefix = presentation.leading_yaml(updated)
        base = len(prefix.encode())
        roots = {base + start for start, _ in placement_spans(updated[len(prefix):])}
        if at_byte + len(gap) not in roots:
            raise ValueError("An existing block absorbed the insertion")
        if right.strip():
            next_block = at_byte + len(inserted) + len(right) - len(right.lstrip(b"\r\n"))
            if next_block not in roots:
                raise ValueError("Insertion absorbed an existing block")
        # Ensure new headings are children and the next sibling remains outside.
        after = DocumentOutline.capture(before.document_id, before.revision, updated)
        retained = [(s.heading + (len(inserted) if s.heading >= at_byte else 0), s.path, s.depth)
                    for s in before.sections]
        actual = []
        first_heading = True
        for s in after.sections:
            if at_byte <= s.heading < at_byte + len(inserted):
                if first_heading and s.path[:-1] != parent.path:
                    raise ValueError("Insertion would nest under another section")
                first_heading = False
                if s.depth <= parent.depth:
                    raise ValueError("Insertion escapes the section")
            else:
                actual.append((s.heading, s.path, s.depth))
        if actual != retained:
            raise ValueError("Insertion changes the surrounding outline")
        return updated, None


class ParagraphInsert(Patch):
    """Insert one or more new blocks alongside a host-resolved paragraph."""

    outline: DocumentOutline
    boundary: int

    def apply(self, markdown, layout):
        before = self.outline
        raw = markdown.encode()
        if (sha256(raw).hexdigest() != before.content_sha256 or layout is not None
                or self.operation not in ("before", "after") or self.target == "unresolved"
                or not self.original.strip() or not self.replacement.strip() or "\r" in self.replacement
                or "\x00" in self.replacement or not 0 <= self.boundary <= len(raw)):
            raise ValueError("Invalid paragraph insertion")
        left, right = raw[:self.boundary], raw[self.boundary:]
        prefix = presentation.leading_yaml(markdown)
        preceding_body = left[len(prefix.encode()):]
        gap = b"\n" * max(0, 2 - (len(left) - len(left.rstrip(b"\n")))) if preceding_body.strip() else b""
        body = self.replacement.strip("\n").encode()
        addition = gap + body + (b"\n\n" if right else b"")
        updated = (left + addition + right).decode()
        if presentation.leading_yaml(updated) != prefix:
            raise ValueError("Paragraph insertion changed front matter")
        base = len(prefix.encode())
        roots = {base + start for start, _ in placement_spans(updated[len(prefix):])}
        if len(left) + len(gap) not in roots or (right and len(left) + len(addition) not in roots):
            raise ValueError("Paragraph insertion crossed a block boundary")
        after = DocumentOutline.capture(before.document_id, before.revision, updated)
        if [(s.path, s.depth) for s in after.sections] != [(s.path, s.depth) for s in before.sections]:
            raise ValueError("Paragraph insertion changed the outline")
        return updated, None


class NewSection(Patch):
    """Append a peer of the main sections without allowing its body to escape."""

    operation: Literal["create_section"]
    outline: DocumentOutline
    name: str

    def apply(self, markdown, layout):
        outline = self.outline
        name = self.name.strip()
        if (not name or len(name.splitlines()) != 1 or "\x00" in name or self.original
                or self.target == "unresolved" or not self.replacement.strip()
                or sha256(markdown.encode()).hexdigest() != outline.content_sha256):
            raise ValueError("Invalid section creation")
        sections = outline.sections
        if outline.matching_headings(name):
            raise ValueError("Section already exists")
        parent = ()
        roots = [s for s in sections if len(s.path) == 1]
        if len(roots) == 1 and roots[0].depth == 1:
            parent = roots[0].path
            roots = [s for s in sections if len(s.path) == 2]
        depth = min((s.depth for s in roots), default=2)
        block = "#" * depth + " " + name + "\n\n" + self.replacement.strip("\n")
        updated, _ = Patch(target=self.target, title=self.title, operation="append",
                           original="", replacement=block).apply(markdown, layout)
        current = DocumentOutline.capture(outline.document_id, outline.revision, updated)
        added = current.sections[len(sections):]
        if (not added or added[0].path != (*parent, name) or added[0].depth != depth
                or added[0].heading != len(updated.encode()) - len(block.encode())
                or any(s.depth <= depth for s in added[1:])):
            raise ValueError("New section did not retain its intended hierarchy")
        return updated, None


class MovePatch(Patch):
    operation: Literal["move_previous_before"]
    insertion: InsertedBlocks
    section_id: str | None
    move_paragraph_id: str | None = None

    def apply(self, markdown, layout):
        if layout is not None or self.original or self.replacement or self.target != "previous":
            raise ValueError("Expected an exact previous insertion")
        return self.insertion.move_before(markdown, self.section_id, paragraph_id=self.move_paragraph_id), None
