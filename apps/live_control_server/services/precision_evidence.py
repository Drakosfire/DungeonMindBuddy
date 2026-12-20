"""Resolve private Precision selections against an independently pinned edition.

The worker sends ordered IDs. Only the local edition can supply words or pages.
Loading this module needs neither the retrieval models nor evaluator inputs.
"""

from hashlib import sha256
import json
from pathlib import Path
from types import MappingProxyType
from typing import Annotated

from pydantic import Field
from application_state.agent_conversation.source_writer_output import strict_json

from .published_rules import (
    Closed,
    EditionChanged,
    Passage,
    Selection,
    Unavailable,
)


MAX_SELECTION_IDS = 768


class ReaderSelection(Selection):
    # A follow-up can combine two complete results. Never quietly cut a packet.
    ids: list[Annotated[str, Field(min_length=1, max_length=256)]] = Field(
        max_length=MAX_SELECTION_IDS
    )


class SourceUnit(Closed):
    id: str = Field(min_length=1, max_length=256)
    content: str = Field(min_length=1, max_length=8192)
    section: str = Field(max_length=400)
    pages: list[Annotated[int, Field(ge=1, le=999999)]] = Field(
        min_length=1, max_length=8
    )
    unit_type: str


class EvidenceIndex:
    def __init__(self, edition: Selection, path: Path):
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != edition.edition:
            raise EditionChanged()
        self._edition = Selection(book=edition.book, edition=edition.edition)
        chunks = strict_json(raw.decode("utf-8"))["chunks"]
        if not isinstance(chunks, dict) or not chunks:
            raise Unavailable()
        passages = {}
        for key, data in chunks.items():
            unit = SourceUnit.model_validate(data)
            if unit.id != key or not unit.content.strip():
                raise Unavailable()
            pages = ", ".join(map(str, unit.pages))
            label = f"PDF p. {pages}" if len(unit.pages) == 1 else f"PDF pp. {pages}"
            if unit.section:
                label += " · " + unit.section
            # The edition digest commits to the complete indexed artifact.
            # Equal quotations on separate source units keep distinct identities.
            identity = json.dumps(
                [edition.book, edition.edition, key], separators=(",", ":")
            )
            passages[key] = Passage(
                id=sha256(identity.encode()).hexdigest(),
                section=label,
                page=None,
                text=unit.content,
            )
        self._passages = MappingProxyType(passages)

    def resolve(self, result: ReaderSelection) -> dict[str, Passage]:
        if (result.book, result.edition) != (self._edition.book, self._edition.edition):
            raise EditionChanged()
        if len(set(result.ids)) != len(result.ids):
            raise Unavailable()
        try:
            return {f"R{i}": self._passages[key] for i, key in enumerate(result.ids, 1)}
        except KeyError:
            raise Unavailable() from None
