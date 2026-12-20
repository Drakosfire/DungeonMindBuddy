"""Single reviewed edition, private Linux socket, offline models."""

import errno
import fcntl
import logging
import os
from pathlib import Path
import socket
import stat

from .local_worker import INPUTS, MODELS, log, open_reviewed, server, socket_path


def clear_stale(path):
    try:
        before = path.lstat()
    except FileNotFoundError:
        return
    if not stat.S_ISSOCK(before.st_mode) or before.st_uid != os.getuid():
        raise ValueError("Unexpected socket entry")
    with socket.socket(socket.AF_UNIX) as probe:
        probe.settimeout(1)
        if probe.connect_ex(str(path)) != errno.ECONNREFUSED:
            raise RuntimeError("Socket may be active")
    if os.path.samestat(before, path.lstat()):
        path.unlink()


def main():
    logging.basicConfig(level=logging.INFO)
    directory = Path("/run/precision")
    path = socket_path(directory)
    fd = os.open(directory, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        search, counts = open_reviewed(Path("/bundle"), INPUTS, MODELS)
        clear_stale(path)
        with server(directory, search) as worker:
            log.info("Precision L ready walk_probe=%d", counts["walk_probe"])
            worker.serve_forever()
    finally:
        os.close(fd)


if __name__ == "__main__":
    main()
