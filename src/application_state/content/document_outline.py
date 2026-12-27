"""Revision-local section offers. Only the host sees UTF-8 coordinates."""
from dataclasses import dataclass
from hashlib import sha256
from typing import Literal
from uuid import UUID

from .markdown_source_blocks import _partition
from .page_presentation import leading_yaml


def _mentioned(instruction, label):
    start = instruction.find(label)
    while start >= 0:
        end = start + len(label)
        if ((not start or not instruction[start - 1].isalnum())
                and (end == len(instruction) or not instruction[end].isalnum())):
            return True
        start = instruction.find(label, start + 1)
    return False


@dataclass(frozen=True)
class Section:
    key: str
    path: tuple[str, ...]
    depth: int
    heading: int
    body: int
    end: int


@dataclass(frozen=True)
class DocumentOutline:
    document_id: UUID
    revision: int
    content_sha256: str
    sections: tuple[Section, ...]

    @classmethod
    def capture(cls, document_id: UUID, revision: int, markdown: str):
        if not isinstance(document_id, UUID) or type(revision) is not int or revision < 1:
            raise ValueError("Expected a saved document identity")
        prefix = leading_yaml(markdown)
        base = len(prefix.encode())
        raw = markdown.encode()
        protected = set()
        blocks, offsets, tokens = _partition(markdown[len(prefix):], protected_lines=protected)
        # The partition keeps leading whitespace with the first block. Use
        # the actual heading line, but exclude headings inside protected blocks.
        roots = {start for start, _ in blocks}
        headings = []
        for i, token in enumerate(tokens):
            if token.type != "heading_open" or token.level:
                continue
            start, stop = token.map
            if not protected.isdisjoint(range(start, stop)):
                continue
            left = offsets[start]
            if left not in roots and raw[base:base + left].strip():
                continue
            headings.append((int(token.tag[1:]), tokens[i+1].content,
                             base + left, base + offsets[stop]))

        stack = []
        sections = []
        ends = [len(raw)] * len(headings)
        for index, (depth, title, left, body) in enumerate(headings):
            while stack and headings[stack[-1]][0] >= depth:
                ends[stack.pop()] = left
            stack.append(index)
            path = tuple(headings[n][1] for n in stack)
            sections.append((f"section{index+1}", path, depth, left, body))
        return cls(document_id, revision, sha256(raw).hexdigest(),
                   tuple(Section(*row, end) for row, end in zip(sections, ends)))

    def matching_headings(self, name):
        def normalized(text):
            return " ".join(text.casefold().split())
        return [s for s in self.sections if normalized(s.path[-1]) == normalized(name)]

    def paragraph_offers(self, markdown, instruction: str | None):
        """Bind quoted paragraphs, or all top-level paragraphs for ordinal moves."""
        raw = markdown.encode()
        if sha256(raw).hexdigest() != self.content_sha256:
            raise ValueError("Paragraph offers need the original page")
        prefix = leading_yaml(markdown)
        base = len(prefix.encode())
        protected = set()
        blocks, offsets, tokens = _partition(
            markdown[len(prefix):], protected_lines=protected, keep_leading_gap=True)
        ends = dict(blocks)
        result = {}
        sections = iter(self.sections)
        upcoming = next(sections, None)
        parent = None
        for token in tokens:
            if token.type != "paragraph_open" or token.level or not token.map:
                continue
            first, last = token.map
            left = offsets[first]
            if left not in ends or not protected.isdisjoint(range(first, last)):
                continue
            text = raw[base + left:base + offsets[last]].decode().strip()
            if not text or (instruction is not None and not _mentioned(instruction, text)):
                continue
            while upcoming and upcoming.heading <= base + left:
                parent, upcoming = upcoming, next(sections, None)
            result[f"paragraph{len(result)+1}"] = Paragraph(
                text, parent.path if parent else (), base + left, base + ends[left])
        return result

    def repeated_locations(self, markdown, instruction):
        """Offer alternatives for display only. No inference of a write target."""
        raw = markdown.encode()
        if sha256(raw).hexdigest() != self.content_sha256:
            raise ValueError("Placement suggestions need the original page")
        prefix = leading_yaml(markdown)
        start = len(prefix.encode())
        blocks = _partition(markdown[len(prefix):])[0]
        groups = {}
        sections = iter(self.sections)
        upcoming = next(sections, None)
        current = None
        for left, right in blocks:
            while upcoming and upcoming.heading <= start + left:
                current, upcoming = upcoming, next(sections, None)
            text = raw[start + left:start + right].decode().strip()
            if text and _mentioned(instruction, text):
                groups.setdefault(text, []).append(current.path if current else ())
        repeated = [paths for paths in groups.values() if len(paths) > 1]
        if repeated:
            return (None, repeated[0]) if len(repeated) == 1 and all(repeated[0]) else (None, [])
        labels = {s.path[-1] for s in self.sections if s.path[-1] and _mentioned(instruction, s.path[-1])}
        options = [(name, [s.path for s in self.matching_headings(name)]) for name in labels]
        duplicates = [option for option in options if len(option[1]) > 1]
        return duplicates[0] if len(duplicates) == 1 else (None, [])

    def offers(self):
        return {s.key: list(s.path) for s in self.sections}

    def resolve(self, *, document_id: UUID, revision: int, markdown: str,
                selected: tuple[str, ...], edge: Literal["before", "start", "end"]) -> int:
        """Resolve a unique vote from this offer against the locked saved page."""
        if (document_id != self.document_id or type(revision) is not int or revision != self.revision
                or sha256(markdown.encode()).hexdigest() != self.content_sha256):
            raise ValueError("Section target changed")
        if len(selected) != 1 or edge not in ("before", "start", "end"):
            raise ValueError("Expected one section and an offered edge")
        section = next((s for s in self.sections if s.key == selected[0]), None)
        if section is None:
            raise ValueError("Section was not offered")
        def normalized(path):
            return tuple(" ".join(part.casefold().split()) for part in path)

        if sum(normalized(s.path) == normalized(section.path) for s in self.sections) != 1:
            raise ValueError("Ambiguous section path")
        return {"before": section.heading, "start": section.body, "end": section.end}[edge]


@dataclass(frozen=True)
class Paragraph:
    text: str
    path: tuple[str, ...]
    start: int
    end: int

    @property
    def identity(self):
        return self.text, tuple(" ".join(part.casefold().split()) for part in self.path)
