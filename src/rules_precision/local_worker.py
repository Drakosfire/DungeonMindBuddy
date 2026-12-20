"""Local-only, single-edition worker. No network listener or World inputs."""

import argparse
from contextlib import contextmanager
import json
import logging
import os
from pathlib import Path
from socketserver import StreamRequestHandler, UnixStreamServer
import stat

from .reader import open_reviewed

BOOK = "precision_srd_521"
INPUTS = {
    "inputs.json": "fa4a8eca6836ff5522c659141be3fc81b7ba65049cf803cd262da8439c74f02c",
    "claim-vectors-de2ab44.npy": "43ab917fe49514c38582a3ed0652678a379dcbfd68d04ea9ed73f71394171a56",
    "passage-vectors.npy": "c0d5074cd32d9a143e3dd6cf1ac14855d59dad71736f12fb289f49fe2818d925",
}
EDITION = INPUTS["inputs.json"]
MODELS = "4b0a326903de2d8ed8574fc4a71997fdfec6a95d2e064fbca8fc5679913b29e6"
MAX_QUESTION = 1600
LIMIT = 24000
RESPONSE_LIMIT = 256000
log = logging.getLogger("rules_precision")


def socket_path(directory):
    attrs = directory.lstat()
    if (
        not directory.is_absolute()
        or not stat.S_ISDIR(attrs.st_mode)
        or attrs.st_uid != os.getuid()
        or attrs.st_mode & 0o077
    ):
        raise ValueError("Require an owner-only absolute socket directory")
    return directory / "precision.sock"


def unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Duplicate field")
    return fields


def validate(data):
    if not isinstance(data, dict) or set(data) != {"book", "edition", "question"}:
        raise ValueError("Invalid request")
    if data["book"] != BOOK or data["edition"] != EDITION:
        raise ValueError("Wrong edition")
    question = data["question"]
    if (
        not isinstance(question, str)
        or not question.strip()
        or len(question) > MAX_QUESTION
    ):
        raise ValueError("Invalid question")
    return question


def respond(data, search):
    result = search(validate(data))
    ids = result["ids"]
    # Count only directed paths that delivered new evidence to this selection.
    paths = sum(
        bool(set(r.get("added_ids", ())) & set(ids))
        for r in result["routes"]
        if r.get("target") and r.get("source") and r.get("depth")
    )
    log.info(
        "Precision L units=%d directed_additions=%d cells=%d",
        len(ids),
        paths,
        len(result["selected_cells"]),
    )
    return dict(book=BOOK, edition=EDITION, ids=ids)


@contextmanager
def server(directory, search):
    path = socket_path(directory)

    class Request(StreamRequestHandler):
        def handle(self):
            self.connection.settimeout(2)
            try:
                line = self.rfile.readline(LIMIT + 1)
                if len(line) > LIMIT or not line.endswith(b"\n"):
                    return
                answer = respond(
                    json.loads(line, object_pairs_hook=unique_fields), search
                )
                wire = json.dumps(answer).encode() + b"\n"
                if len(wire) <= RESPONSE_LIMIT:
                    self.wfile.write(wire)
            except Exception as exc:
                log.warning("Precision request failed: %s", type(exc).__name__)

    with UnixStreamServer(str(path), Request) as worker:
        identity = path.lstat()
        try:
            yield worker
        finally:
            if path.exists() and os.path.samestat(identity, path.lstat()):
                path.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    if os.environ.get("DMB_DEPLOYMENT_ENVIRONMENT") != "local":
        parser.error("Requires explicit local mode")
    socket_path(args.directory)
    logging.basicConfig(level=logging.INFO)
    search, counts = open_reviewed(args.bundle, INPUTS, MODELS)
    with server(args.directory, search) as worker:
        log.info("Precision L ready walk_probe=%d", counts["walk_probe"])
        worker.serve_forever()


if __name__ == "__main__":
    main()
