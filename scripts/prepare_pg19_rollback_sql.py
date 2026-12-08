#!/usr/bin/env python3
"""Prepare a checked PG19 archive for a separately controlled PG16 restore.

This does not restore a database or prove that PG19 data is PG16-compatible.
"""

from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile


TIMEOUT_LINE = b"SET transaction_timeout = 0;\n"
PREAMBLE_LIMIT = 4096


class Refusal(Exception):
    """The archive or proposed output failed a safety check."""


def digest(file) -> str:
    file.seek(0)
    result = hashlib.sha256()
    for block in iter(lambda: file.read(1024 * 1024), b""):
        result.update(block)
    file.seek(0)
    return result.hexdigest()


def adapt(source, target) -> None:
    """Remove only the expected, unique early setting, preserving other bytes."""
    count = 0
    offset = 0
    for line in source:
        if line == TIMEOUT_LINE:
            count += 1
            if count != 1 or offset >= PREAMBLE_LIMIT:
                raise Refusal("unexpected transaction_timeout setting")
        else:
            target.write(line)
        offset += len(line)
    if count != 1:
        raise Refusal("missing transaction_timeout setting")


def prepare(archive: Path, expected: str, output: Path, *, timeout: int) -> str:
    if not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise Refusal("expected SHA-256 must be 64 lowercase hexadecimal characters")
    if timeout <= 0:
        raise Refusal("timeout must be positive")
    directory = output.parent.resolve(strict=True)
    info = directory.stat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
        raise Refusal("output directory must be owned by this user and private (0700)")
    output = directory / output.name
    if output.name in {"", ".", ".."} or os.path.lexists(output):
        raise Refusal("output already exists or has an invalid name")

    version = subprocess.run(["pg_restore", "--version"], capture_output=True, check=True, timeout=timeout)
    if not re.fullmatch(rb"pg_restore \(PostgreSQL\) 19(?:\.\d+)*(?:[ \t][^\r\n]*)?\r?\n?", version.stdout):
        raise Refusal("pg_restore must be PostgreSQL major version 19")

    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(archive, flags)
    with os.fdopen(fd, "rb") as source:
        if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
            raise Refusal("archive must be a regular file")
        if digest(source) != expected:
            raise Refusal("archive SHA-256 mismatch")
        raw_name = adapted_name = None
        try:
            with tempfile.NamedTemporaryFile(mode="w+b", prefix=".pg19-raw-", dir=directory, delete=False) as raw:
                raw_name = raw.name
                with tempfile.TemporaryFile(mode="w+b", dir=directory) as errors:
                    result = subprocess.run(["pg_restore", "--file=-"], stdin=source, stdout=raw, stderr=errors, timeout=timeout)
                    if result.returncode:
                        errors.seek(0)
                        detail = errors.read(8192).decode("utf-8", errors="replace").strip()
                        raise Refusal(f"pg_restore failed with exit status {result.returncode}: {detail}")
                if digest(source) != expected:
                    raise Refusal("archive changed during conversion")
                raw.flush()
                raw.seek(0)
                with tempfile.NamedTemporaryFile(mode="w+b", prefix=".pg16-sql-", dir=directory, delete=False) as adapted:
                    adapted_name = adapted.name
                    adapt(raw, adapted)
                    adapted.flush()
                    os.fsync(adapted.fileno())
                    result_sha = digest(adapted)
            # link is an atomic no-replace publication on the same filesystem.
            os.link(adapted_name, output, follow_symlinks=False)
            return result_sha
        finally:
            for name in (raw_name, adapted_name):
                if name is not None:
                    try:
                        os.unlink(name)
                    except FileNotFoundError:
                        pass


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--expect-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--timeout-seconds", type=int, default=600)
    args = parser.parse_args()
    try:
        sha = prepare(args.archive, args.expect_sha256, args.output, timeout=args.timeout_seconds)
    except (Refusal, OSError, subprocess.SubprocessError) as error:
        parser.exit(2, f"Refused: {error}\n")
    print(f"prepared_sha256={sha}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
