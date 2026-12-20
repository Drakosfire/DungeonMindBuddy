"""Read authorized edition metadata and passages from DungeonMindServer."""
from hashlib import sha256
import json
from typing import Annotated

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from ..integrations.dungeonmind_statblocks.config import load_statblock_integration_config


class Unavailable(Exception):
    pass


class EditionChanged(Unavailable):
    pass


class Closed(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)


Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class Selection(Closed):
    book: str = Field(pattern=r"^[A-Za-z0-9_-]{1,96}$")
    edition: Digest


class Book(Selection):
    title: str = Field(min_length=1, max_length=256)


class Catalog(Closed):
    books: list[Book] = Field(max_length=256)

    @model_validator(mode="after")
    def unique(self):
        for field in ("book", "edition"):
            if len({getattr(b, field) for b in self.books}) != len(self.books):
                raise ValueError("Duplicate rulebook identity")
        return self


class Passage(Closed):
    id: Digest
    page: str | None = Field(max_length=32)
    section: str = Field(max_length=500)
    text: str = Field(min_length=1, max_length=8192)


class Packet(Closed):
    edition: Digest
    passages: list[Passage] = Field(max_length=12)

    @model_validator(mode="after")
    def verify(self):
        seen = set()
        for p in self.passages:
            payload = json.dumps([self.edition, p.model_dump(exclude={"id"})],
                                 sort_keys=True, separators=(",", ":"))
            if p.id in seen or not p.text.strip() or sha256(payload.encode()).hexdigest() != p.id:
                raise ValueError("Unbound passage")
            seen.add(p.id)
        return self


def _read(path, body=None):
    # The private API origin and service credential already used for exact statblocks.
    try:
        connection = load_statblock_integration_config()
        if not connection.is_configured:
            raise Unavailable()
        with httpx.Client(trust_env=False, follow_redirects=False, timeout=httpx.Timeout(35, connect=3)) as client:
            with client.stream("GET" if body is None else "POST",
                               connection.base_url + "/api/ruleslawyer/internal/" + path,
                               headers={"X-DungeonBuddy-Internal-Key": connection.internal_api_key},
                               json=body) as response:
                if response.status_code == 409:
                    raise EditionChanged()
                if response.status_code != 200:
                    raise Unavailable()
                raw = bytearray()
                for block in response.iter_bytes():
                    raw.extend(block)
                    if len(raw) > 2_000_000:
                        raise Unavailable()
                return (Catalog if body is None else Packet).model_validate_json(raw)
    except (httpx.HTTPError, ValueError, ValidationError):
        raise Unavailable() from None


_PROMPTS = {
    "DnD_PHB_55": ["What triggers an opportunity attack?", "How does concentration end?"],
    "PathGM": ["How do I set a DC?", "How do I build a hazard?"],
    "swcr": ["How does multiclass experience work?", "How is surprise determined?"],
    "swon": ["How do skill checks work?", "How does ship combat start?"],
    "WWN_Free_Edition": ["How does Shock work?", "How are skill checks resolved?"],
}


def catalog():
    from . import precision_local
    local = precision_local.book_entry()
    if local is not None and not precision_local.hosted():
        # An isolated local review session is never routed to a hosted book.
        return {"books": [local]}
    try:
        published = _read("books").books
    except Unavailable:
        if local is None:
            raise
        published = []
    entries = [local] if local else []
    return {"books": entries + [{**book.model_dump(), "examples": _PROMPTS.get(book.book,
                       ["How does initiative work?", "How are actions resolved?"])}
                      for book in published if book.book != precision_local.BOOK and book.edition != precision_local.EDITION]}


def retrieve(selection: Selection, question: str) -> Packet:
    if not question.strip() or len(question) > 800:
        raise ValueError("Enter a question up to 800 characters.")
    packet = _read("passages", {"book": selection.book, "edition": selection.edition, "question": question})
    if packet.edition != selection.edition:
        raise EditionChanged()
    return packet
