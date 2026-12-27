"""Move a proved insertion, never a model-generated reproduction of it."""
from dataclasses import dataclass
from hashlib import sha256

from application_state.content.document_outline import DocumentOutline
from application_state.content.markdown_source_blocks import placement_spans
from application_state.content.page_presentation import leading_yaml


def _roots(markdown):
    prefix = leading_yaml(markdown)
    base = len(prefix.encode())
    return {base + start for start, _ in placement_spans(markdown[len(prefix):])}


@dataclass(frozen=True)
class InsertedBlocks:
    outline: DocumentOutline
    start: int
    end: int
    remove_from: int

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
        for start in sorted(roots & _roots(prior)):
            end = start + count
            if end not in roots or new[:start] != old[:start]:
                continue
            if new[end:] == old[start:]:
                possible.append((start, end, start))
                if len(possible) > 1:
                    return None
        # At EOF the prior paragraph may have acquired its separator.
        # Remove that gap at the old location; move only the new blocks.
        if new.startswith(old):
            first = len(old) + count - len(new[len(old):].lstrip(b"\n"))
            if first in roots and first < len(new):
                possible.append((first, len(new), len(old)))
        if len(possible) != 1:
            return None
        start, end, remove_from = possible[0]
        return cls(outline, start, end, remove_from) if new[start:end].strip() else None

    def paragraph_destinations(self, markdown):
        if any(self.start <= h.heading < self.end for h in self.outline.sections):
            # An inserted heading could absorb the destination's paragraphs.
            return {}
        return {key: p for key, p in self.outline.paragraph_offers(markdown, None).items()
                if not self.start <= p.start <= self.end}

    def move_before(self, markdown, key, *, paragraph_id=None):
        if paragraph_id is not None:
            paragraph = self.paragraph_destinations(markdown).get(paragraph_id)
            if key is not None or paragraph is None:
                raise ValueError("Expected one offered paragraph destination")
            return self._relocate(markdown, paragraph.start)
        if not key:
            raise ValueError("Expected a move destination")
        target = self.outline.resolve(document_id=self.outline.document_id, revision=self.outline.revision,
                                      markdown=markdown, selected=(key,), edge="before")
        return self._relocate(markdown, target)

    def _relocate(self, markdown, target):
        raw = markdown.encode()
        if self.start <= target <= self.end or target not in _roots(markdown):
            raise ValueError("Expected a distinct section outside the inserted blocks")
        added = raw[self.start:self.end]
        rest = raw[:self.remove_from] + raw[self.end:]
        removed = self.end - self.remove_from
        if self.end == len(raw):
            added += b"\n" * max(0, 2 - (len(added) - len(added.rstrip(b"\n"))))
        offset = target if target < self.start else target - removed
        updated = (rest[:offset] + added + rest[offset:]).decode()
        def blocks(text):
            body = text[len(leading_yaml(text)):]
            encoded = body.encode()
            return [encoded[a:b] for a, b in placement_spans(body)]

        ends = sorted(_roots(markdown) | {len(raw)})
        ordered = [(a, raw[a:b]) for a, b in zip(ends, ends[1:])]
        payload = [block for pos, block in ordered if self.start <= pos < self.end]
        expected = []
        for pos, block in ordered:
            if pos == target:
                expected.extend(payload)
            if not self.start <= pos < self.end:
                expected.append(block)
        if self.end == len(raw):
            # Only the two join separators can change. All other bytes
            # come directly from their respective saved versions.
            expected = [block.rstrip(b"\n") for block in expected]
            actual = [block.rstrip(b"\n") for block in blocks(updated)]
        else:
            actual = blocks(updated)
        if updated == markdown or actual != expected:
            raise ValueError("Move changed a block boundary")
        after = DocumentOutline.capture(self.outline.document_id, self.outline.revision, updated)
        # Bind every existing heading to its relocated byte position. Neither
        # the moved encounter nor its neighbors can acquire a new parent.
        def relocated(pos):
            if self.start <= pos < self.end:
                return offset + pos - self.start
            pos = pos if pos < self.start else pos - removed
            return pos if pos < offset else pos + len(added)
        def hierarchy(outline, position):
            stack, result = [], {}
            for section in outline.sections:
                while stack and stack[-1].depth >= section.depth:
                    stack.pop()
                parent = position(stack[-1].heading) if stack else None
                result[position(section.heading)] = (section.path, parent)
                stack.append(section)
            return result

        if hierarchy(self.outline, relocated) != hierarchy(after, lambda pos: pos):
            raise ValueError("Move changed the section hierarchy")
        return updated
