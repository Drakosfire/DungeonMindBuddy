"""Compare Buddy registration metadata with local immutable OverMind snapshots."""

import argparse
from hashlib import sha256
import json
import subprocess

from .inventory import ROOT, families, require

REFS = "821266b10a879fb9058b14947c7ced95234a7764 683929e3b2b860108190ca8637f513d3f2ad1267 e8dfb8c4061d5b418d6b10b1de0b800a9bfbd5da ce6586c884a621a513db73044bf19595fc1fc03c abb9a9ff606f81d42111eb7b6ebd40b6243dc4bd".split()
INDEX = ROOT / "registrations.psv"


def collect(read):
    records = {}
    for ref in REFS:
        for key, entry in read(ref).items():
            if key.startswith("buddy-"):
                digest = sha256(
                    json.dumps(
                        entry, sort_keys=True, ensure_ascii=False, separators=(",", ":")
                    ).encode()
                ).hexdigest()
                records.setdefault((key, digest), []).append(ref)
    return records


def verify(checkout):
    def read(ref):
        return json.loads(
            subprocess.check_output(
                [
                    "git",
                    "--no-replace-objects",
                    "-C",
                    str(checkout),
                    "show",
                    ref + ":Research/preflight/catalog.json",
                ]
            )
        )

    require(
        collect(read) == {(r["name"], r["digest"]): r["refs"] for r in registrations()},
        "Registration snapshots changed",
    )


def registrations():
    data = INDEX.read_bytes()
    require(
        sha256(data).hexdigest()
        == "931ef9659ab3cbb57ca5e4a2047d5d32a68c8f90949092d1bacee73262388e79",
        "Registration index changed",
    )
    owners = families()
    rows = []
    for line in data.decode().splitlines():
        family, name, digest, refs = line.split("|")
        require(family in owners, "Unknown registration owner")
        rows.append(
            dict(
                family=family,
                name=name,
                digest=digest,
                refs=[REFS[int(i)] for i in refs.split()],
            )
        )
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout")
    verify(parser.parse_args().checkout)
    print(
        "Verified",
        len(registrations()),
        "registration versions across",
        len(REFS),
        "snapshots",
    )
