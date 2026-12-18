"""Private semantic evaluation entry point. No production imports of this runner."""

import argparse
import json
import os
import subprocess
import sys
import time
from hashlib import sha256
from pathlib import Path

import pydantic
import pypdf

from apps.live_control_server.services.character_evidence import (
    ReviewedRegion,
    VisualReview,
    extract_evidence,
)
from evals.srd_research import policy
from src.contracts.character_interpretation import Region, Source, Widget

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FAMILY = "players-semantic-v1"
CONTROL = "players-reader-v1"
FILES = (
    "apps/live-control-ui/src/players/SheetActions.tsx",
    "apps/live-control-ui/src/players/importSheet.ts",
    "apps/live-control-ui/package-lock.json",
    "apps/live_control_server/services/character_evidence.py",
    "src/contracts/character_interpretation.py",
    "evals/character_interpretation/README.md",
    "evals/character_interpretation/reader.mjs",
    "evals/character_interpretation/admission.py",
    "evals/character_interpretation/scoring.py",
)
INPUTS = [f"inputs/{i}.{ext}" for i in range(6) for ext in ("pdf", "json")]
PRIVATE = [
    *INPUTS,
    "review-a/reading.json",
    "review-b/reading.json",
    "reference/gold.json",
    "reference/baseline.json",
]


def frozen(gate, folder):
    return dict(
        files={key: gate.digest(ROOT / key) for key in FILES},
        data={key: gate.digest(folder / key) for key in PRIVATE},
        python=sys.version.split()[0],
        pypdf=pypdf.__version__,
        pydantic=pydantic.__version__,
        node=subprocess.check_output(["node", "--version"], text=True).strip(),
    )


def evidence(folder, index):
    pdf = (folder / f"inputs/{index}.pdf").read_bytes()
    source = Source(
        managed_world="fixture",
        native_world="fixture",
        pc=str(index),
        revision=1,
        sha256=sha256(pdf).hexdigest(),
    )
    rows = json.loads((folder / f"inputs/{index}.json").read_bytes())
    review = None
    if index % 2:
        review = VisualReview(
            source=source,
            regions=tuple(
                ReviewedRegion(
                    page=row["page"],
                    path=(row["key"],),
                    text=row["text"],
                    locator=Region(rectangle=tuple(row["rectangle"])),
                )
                for row in rows
            ),
        )
    result = extract_evidence(pdf, source, review=review)
    observed = [
        (
            s.page,
            s.locator.field if isinstance(s.locator, Widget) else s.path[-1],
            s.text,
        )
        for s in result.evidence.spans
    ]
    if (
        result.unresolved
        or not rows
        or observed != [(r["page"], r["key"], r["text"]) for r in rows]
    ):
        raise ValueError("Transcription mismatch requires review")
    return result.evidence


class Reader:
    name = CONTROL

    def read(self, pages):
        proc = subprocess.run(
            ["node", str(HERE / "reader.mjs")],
            input=json.dumps(pages),
            text=True,
            capture_output=True,
            check=True,
            timeout=20,
            env={"PATH": os.environ["PATH"]},
        )
        return json.loads(proc.stdout)

    def probe(self):
        result = self.read(
            [
                [
                    dict(fieldName="AC", fieldValue="13"),
                    dict(fieldName="Actions", fieldValue="Probe"),
                ]
            ]
        )
        return {
            "fields": int(result["sheet"]["ac"] == 13),
            "sections": int(
                result["sections"] == [{"title": "Actions", "text": "Probe"}]
            ),
        }

    def __call__(self, record):
        pages = [[] for _ in range(max(s.page for s in record.spans))]
        for span in record.spans:
            if isinstance(span.locator, Widget):
                pages[span.page - 1].append(
                    dict(fieldName=span.locator.field, fieldValue=span.text)
                )
        return self.read(pages)


def run(folder, plan, *, check):
    gate = policy()
    pins = frozen(gate, folder)
    worker = Reader()
    actual = {"interpreter": worker.name}
    with gate.experiment(
        FAMILY,
        plan,
        folder / "reference/baseline.json",
        actual,
        pins,
        check=check,
        construct=worker.probe,
    ) as receipt:
        if check:
            return
        out = folder / "runs" / receipt.stem
        out.mkdir(mode=0o700, parents=True, exist_ok=False)
        (out / "receipt.txt").write_text(receipt.name)
        for index in range(6):
            record = evidence(folder, index)
            if frozen(gate, folder) != pins:
                raise ValueError("Input changed after admission")
            start = time.monotonic()
            try:
                result = dict(status="ok", proposal=worker(record))
            except (subprocess.SubprocessError, ValueError) as error:
                result = dict(status="failed", reason=type(error).__name__)
            result.update(seconds=time.monotonic() - start)
            (out / f"{index}.json").write_text(json.dumps(result))
        if frozen(gate, folder) != pins:
            raise ValueError("Run drift requires a new admission")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    run(args.folder, args.plan, check=not args.execute)
