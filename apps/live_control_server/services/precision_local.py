"""Local qualification adapter. No remote fallback or network credentials."""

from functools import lru_cache
import json
import os
from pathlib import Path
import socket
import stat

from rules_precision.local_worker import (
    BOOK,
    EDITION,
    RESPONSE_LIMIT,
    socket_path,
    validate,
)

from .precision_evidence import EvidenceIndex, ReaderSelection
from .published_rules import EditionChanged, Selection, Unavailable


def location():
    if os.environ.get("DMB_DEPLOYMENT_ENVIRONMENT") != "local":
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
