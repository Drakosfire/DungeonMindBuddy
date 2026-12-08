#!/usr/bin/env python3
"""Adapt a synthetic PG19 restore script for the isolated PG16 probe only."""

from pathlib import Path
import sys

TIMEOUT_SETTING = b"SET transaction_timeout = 0;\n"


def adapt_synthetic_restore(source: bytes) -> bytes:
    if source.count(TIMEOUT_SETTING) != 1 or source.index(TIMEOUT_SETTING) >= 4096:
        raise ValueError("unexpected restore preamble; refusing PG16 adaptation")
    return source.replace(TIMEOUT_SETTING, b"", 1)


def main() -> int:
    if len(sys.argv) != 3:
        raise SystemExit("usage: postgres_major_restore_sql.py INPUT OUTPUT")
    source = Path(sys.argv[1]).read_bytes()
    Path(sys.argv[2]).write_bytes(adapt_synthetic_restore(source))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
