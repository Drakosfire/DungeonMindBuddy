"""Move a proved insertion, never a model-generated reproduction of it."""
from dataclasses import dataclass
from hashlib import sha256

from application_state.content.document_outline import DocumentOutline
from application_state.content.markdown_source_blocks import source_block_spans
from application_state.content.page_presentation import leading_yaml


def _roots(markdown):
    prefix = leading_yaml(markdown)
    base = len(prefix.encode())
    return {base + start for start, _ in source_block_spans(markdown[len(prefix):])}


@dataclass(frozen=True)
class InsertedBlocks:
    outline: DocumentOutline
    start: int
    end: int

    @classmethod
    def identify(cls, outline, prior, current):
        """Both versions come from one actor's unreversed saved receipt."""
        if leading_yaml(prior) != leading_yaml(current):
            return None
        old, new = prior.encode(), current.encode()
        count = len(new) - len(old)
        if count <= 0 or sha256(new).hexdigest() != outline.content_sha256:
            return None
        roots = _roots(current) | {len(new)}
        # A single insertion must preserve both sides byte for byte. Reject
        # indistinguishable copies and edits inside existing blocks.
        possible = []
        for start in sorted(roots & (_roots(prior) | {len(old)})):
            end = start + count
            if end not in roots or new[:start] != old[:start]:
                continue
            if new[end:] == old[start:]:
                possible.append((start, end))
                if len(possible) > 1:
                    return None
        if len(possible) != 1:
            return None
        start, end = possible[0]
        return cls(outline, start, end) if new[start:end].strip() else None

    def move_before(self, markdown, key):
        target = self.outline.resolve(document_id=self.outline.document_id, revision=self.outline.revision,
                                      markdown=markdown, selected=(key,), edge="before")
        raw = markdown.encode()
        if self.start <= target <= self.end or target not in _roots(markdown):
            raise ValueError("Expected a distinct section outside the inserted blocks")
        added = raw[self.start:self.end]
        rest = raw[:self.start] + raw[self.end:]
        offset = target if target < self.start else target - len(added)
        updated = (rest[:offset] + added + rest[offset:]).decode()
        def blocks(text):
            body = text[len(leading_yaml(text)):]
            encoded = body.encode()
            return [encoded[a:b] for a, b in source_block_spans(body)]

        ends = sorted(_roots(markdown) | {len(raw)})
        ordered = [(a, raw[a:b]) for a, b in zip(ends, ends[1:])]
        payload = [block for pos, block in ordered if self.start <= pos < self.end]
        expected = []
        for pos, block in ordered:
            if pos == target:
                expected.extend(payload)
            if not self.start <= pos < self.end:
                expected.append(block)
        if updated == markdown or blocks(updated) != expected:
            raise ValueError("Move changed a block boundary")
        after = DocumentOutline.capture(self.outline.document_id, self.outline.revision, updated)
        # Bind every existing heading to its relocated byte position. Neither
        # the moved encounter nor its neighbors can acquire a new parent.
        def relocated(pos):
            if self.start <= pos < self.end:
                return offset + pos - self.start
            pos = pos if pos < self.start else pos - len(added)
            return pos if pos < offset else pos + len(added)
        if ({relocated(s.heading): s.path for s in self.outline.sections}
                != {s.heading: s.path for s in after.sections}):
            raise ValueError("Move changed the section hierarchy")
        return updated
