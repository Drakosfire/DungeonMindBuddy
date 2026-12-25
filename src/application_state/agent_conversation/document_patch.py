"""Apply one exact edit to the body of an already identified Page."""
from hashlib import sha256
from typing import Literal

from pydantic import BaseModel, ConfigDict

from application_state.content import page_presentation as presentation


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
