"""Private precision socket adapter. No remote fallback or network credentials."""

from functools import lru_cache
import json
import os
from pathlib import Path
import socket
import stat

from rules_precision.local_worker import (
    BOOK,
    EDITION,
    MAX_QUESTION,
    RESPONSE_LIMIT,
    socket_path,
    validate,
)

from .precision_evidence import EvidenceIndex, MAX_SELECTION_IDS, ReaderSelection
from .published_rules import EditionChanged, Selection, Unavailable


HOSTED = Path("/var/lib/buddy/artifacts/precision-l-521")


def hosted():
    return (
        os.environ.get("DMB_DEPLOYMENT_ENVIRONMENT") == "production"
        and os.environ.get("DMB_AUTH_MODE") == "hosted_dms"
    )


def location():
    if hosted():
        return HOSTED
    if (
        os.environ.get("DMB_DEPLOYMENT_ENVIRONMENT") != "local"
        or os.environ.get("DMB_AUTH_MODE") != "local_operator"
    ):
        return None
    directory = os.environ.get("DMB_PRECISION_PRIVATE_DIR")
    if not directory:
        return None
    return Path(directory)


@lru_cache(maxsize=1)
def index(directory):
    return EvidenceIndex(
        Selection(book=BOOK, edition=EDITION), directory / "inputs.json"
    )


def retrieve(selection, question):
    directory = location()
    if directory is None:
        raise Unavailable()
    if selection.book != BOOK or selection.edition != EDITION:
        raise EditionChanged()
    data = dict(book=BOOK, edition=EDITION, question=question)
    validate(data)
    path = socket_path(directory)
    if not stat.S_ISSOCK(path.lstat().st_mode):
        raise Unavailable()
    sources = index(directory)
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
        conn.settimeout(12)
        conn.connect(str(path))
        conn.sendall(json.dumps(data).encode() + b"\n")
        with conn.makefile("rb") as stream:
            raw = stream.readline(RESPONSE_LIMIT + 1)
    if not raw.endswith(b"\n") or len(raw) > RESPONSE_LIMIT:
        raise Unavailable()
    from application_state.agent_conversation.source_writer_output import strict_json

    return sources.resolve(
        ReaderSelection.model_validate(strict_json(raw.decode("utf-8")))
    )


def book_entry():
    directory = location()
    if directory is None:
        return None
    try:
        ready = stat.S_ISSOCK(socket_path(directory).lstat().st_mode)
        if not ready:
            raise Unavailable()
        index(directory)
        if hosted():
            with socket.socket(socket.AF_UNIX) as probe:
                probe.settimeout(0.25)
                probe.connect(str(socket_path(directory)))
    except (OSError, ValueError, KeyError, TypeError, Unavailable):
        if hosted():
            return None
        raise Unavailable() from None
    return dict(
        book=BOOK,
        edition=EDITION,
        title="SRD 5.2.1 · Precision L" if hosted() else "SRD 5.2.1 · Precision (local review)",
        questionLimit=MAX_QUESTION,
        examples=[
            "What breaks concentration?",
            "When does a creature provoke an opportunity attack?",
        ],
    )


def search(ask):
    # Both lookups revalidate the same immutable edition. Never let prior
    # answers change current retrieval or stand in for an empty result.
    primary = retrieve(ask, ask.question)
    if not primary or not ask.history or ask.history[-1].question == ask.question:
        return primary
    earlier = retrieve(ask, ask.history[-1].question)
    unique = {p.id: p for p in primary.values()}
    for passage in earlier.values():
        if unique.setdefault(passage.id, passage) != passage:
            raise Unavailable()
    if len(unique) > MAX_SELECTION_IDS:
        raise Unavailable()
    return {f"R{i}": p for i, p in enumerate(unique.values(), 1)}
