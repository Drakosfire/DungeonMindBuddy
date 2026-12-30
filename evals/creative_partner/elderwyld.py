"""Private B01 Elderwyld development schedule. No provider access."""

from hashlib import sha256
import json
from pathlib import Path

from . import suite

CASES = "c57a4f1361ae3b725f3e7bb7a3ffb181a7346256018aded98c153ed4c6833463"
REVIEW = "9fd73b34b31aa5e37d33dd0ad3ca70afc75c6c335c3f1faf086b539aa85f91fd"
QUICK = (suite.ARCS[0], ("P1a",), ("P1b",), ("P5a",), ("P5b",))


def schedule(path: Path, *, quick: bool):
    """Return Home groups. Each group starts a fresh conversation."""
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != CASES:
        raise ValueError("Unexpected Elderwyld B01 case version")
    return _groups([json.loads(line) for line in raw.splitlines()], quick)


def remainder(path: Path):
    """Keep arc B together, then each independent contrast outside Quick."""
    full = schedule(path, quick=False)
    return tuple(
        sorted(
            (g for g in full if tuple(k for k, _ in g) not in QUICK),
            key=lambda g: -len(g),
        )
    )


def _groups(rows, quick):
    if [r["id"] for r in rows] != list(suite.IDS) or any(
        set(r) != {"id", "context", "message"}
        or not all(isinstance(v, str) and v.strip() for v in r.values())
        for r in rows
    ):
        raise ValueError("Invalid B01 cases")
    cases = {r["id"]: r for r in rows}
    for keys in suite.PAIRS + suite.ARCS:
        if len({cases[k]["context"] for k in keys}) != 1:
            raise ValueError("Inconsistent scenario")
    return tuple(
        tuple(
            (
                key,
                cases[key]["message"]
                if i
                else suite.dialogue([cases[key]], [])[0]["content"],
            )
            for i, key in enumerate(keys)
        )
        for keys in (QUICK if quick else suite.GROUPS)
    )
