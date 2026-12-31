"""Verify the original Build editor before a scoped Build edit."""
from dataclasses import dataclass
from itertools import permutations
from typing import Literal
import json

from application_state.build_proposal.prose_catalog import freeze_build_prose_catalog, resolve_draft_caret
from application_state.build_proposal.types import BuildWriteCapability
from application_state.content.page_presentation import leading_yaml
from application_state.content.types import sha256_utf8
from application_state.errors import ApplicationStateConflictError as Conflict
from .plan_authoring import strict_json
from .plan_slot_layout import prose_editor_node_size
from .types import WorldQuestionIntentV1, submitted_turn_intent_fingerprint_v2


@dataclass(frozen=True)
class SavedBuildTarget:
    intent: WorldQuestionIntentV1
    editor: BuildWriteCapability

    def verify(self, turn, page, pointer_revision, markdown):
        intent = self.intent
        capture = self.editor
        basis = capture.basis
        if (not isinstance(intent, WorldQuestionIntentV1) or intent.surface_id != "build"
                or intent.world_id != turn.world_id or not intent.origin_work or intent.origin_work.text_selection
                or intent.working_text or intent.client_work_state != "none"
                or submitted_turn_intent_fingerprint_v2(intent) != turn.submitted_intent_fingerprint_v2
                or capture.conversation_id != turn.conversation_id or capture.idempotency_key != turn.idempotency_key
                or capture.expected_pointer_revision != pointer_revision):
            raise Conflict("Build capture belongs to another Send")
        # tiptapJsonToSemanticMarkdown emits a final LF even when the saved
        # Page ends at its last character. Only that suffix leaves all inline
        # positions identical. Never normalize the bytes sent to the journal.
        pin = intent.origin_work.work
        draft = capture.draft_markdown
        same_body = draft == markdown or (not markdown.endswith(("\n", "\r")) and draft == markdown + "\n")
        if (turn.world_id != page.world_id or page.presentation_sha256 is not None
                or (pin.object_id, pin.expected_revision, pin.expected_content_sha256)
                != (str(page.document_id), page.object_revision, page.content_sha256)
                or (basis.world_id, basis.document_id, basis.registry_revision, basis.content_sha256)
                != (page.world_id, pin.object_id, pin.expected_revision, pin.expected_content_sha256)
                or (basis.selection is not None and not isinstance(self, OpenPageInsertion))
                or not same_body
                or page.content_sha256 != sha256_utf8(markdown) or leading_yaml(markdown)):
            raise Conflict("Build edit requires the exact saved Build draft")


@dataclass(frozen=True)
class OpenPageReplacement(SavedBuildTarget):
    reference: str
    original: str
    replacement: str
    selector = "open_page"

    def apply(self, turn, page, pointer_revision, markdown):
        from .document_patch import Patch

        self.verify(turn, page, pointer_revision, markdown)
        # Each literal needs its own occurrence. A destination inside the
        # replacement cannot grant permission to edit the open page.
        parts = (self.reference, self.original, self.replacement)
        if not all(part.strip() for part in parts):
            raise Conflict("Expected an explicit open page and literal replacement")
        for order in permutations(parts):
            start = 0
            for part in order:
                index = turn.user_text.find(part, start)
                if index < 0:
                    break
                start = index + len(part)
            else:
                break
        else:
            raise Conflict("Expected separate destination and patch literals")
        patch = Patch(target="named", title=page.title, operation="replace",
                      original=self.original, replacement=self.replacement)
        try:
            return patch.apply(markdown, None)[0]
        except ValueError as exc:
            raise Conflict("Expected one exact passage on the open page") from exc


@dataclass(frozen=True)
class InlineInsert(SavedBuildTarget):
    text: str
    selector = "caret"

    def apply(self, turn, page, pointer_revision, markdown):
        self.verify(turn, page, pointer_revision, markdown)
        if not self.editor.boundary_editor_json:
            raise Conflict("Missing caret editor")
        if not self.text.strip() or any(c in self.text for c in "\0\r\n"):
            raise Conflict("Expected a single inline insertion")
        try:
            return self._splice(markdown)
        except ValueError as exc:
            raise Conflict("Insertion would change the Markdown structure") from exc

    def _splice(self, markdown):
        basis = self.editor.basis
        editor = self.editor.boundary_editor_json
        at = resolve_draft_caret(basis, editor, self.editor.draft_markdown).byte_offset
        raw = markdown.encode()
        updated = (raw[:at] + self.text.encode() + raw[at:]).decode()
        # Match the entire new Markdown against the expected editor tree.
        # A heading, link or delimiter can otherwise reinterpret adjacent text.
        doc = strict_json(editor)
        position = 0
        for block in doc["content"]:
            end = position + prose_editor_node_size(block)
            if position < basis.caret < end:
                text = "".join(node["text"] for node in block["content"]).encode("utf-16-le")
                split = 2 * (basis.caret - position - 1)
                literal = text[:split].decode("utf-16-le") + self.text + text[split:].decode("utf-16-le")
                block["content"] = [{"type": "text", "text": literal}]
                break
            position = end
        expected = json.dumps(doc, ensure_ascii=False)
        freeze_build_prose_catalog(basis.model_copy(update={
            "editor_sha256": sha256_utf8(expected), "draft_sha256": sha256_utf8(updated),
        }), expected, updated)
        return updated


@dataclass(frozen=True)
class OpenPageInsertion(SavedBuildTarget):
    """Re-resolve the offered boundary on the same revision at commit."""
    operation: Literal["section_start", "section_end", "append"]
    section_id: str | None
    replacement: str
    selector = "open_page"

    def apply(self, turn, page, pointer_revision, markdown):
        from application_state.content.document_outline import DocumentOutline
        from .document_patch import Patch, SectionInsert

        self.verify(turn, page, pointer_revision, markdown)
        fields = dict(target="named", title=page.title, original="", replacement=self.replacement)
        if self.operation == "append" and self.section_id is None:
            return Patch(**fields, operation="append").apply(markdown, None)[0]
        if self.operation not in ("section_start", "section_end") or not self.section_id:
            raise Conflict("Expected an offered section boundary")
        outline = DocumentOutline.capture(page.document_id, page.object_revision, markdown)
        return SectionInsert(**fields, operation=self.operation, outline=outline,
                             section_id=self.section_id).apply(markdown, None)[0]
