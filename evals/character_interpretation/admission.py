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
    Extraction,
    ReviewedRegion,
    VisualReview,
    extract_evidence,
)
from apps.live_control_server.services import character_structure
from evals.srd_research import policy
from .models import MODELS, Model, fingerprint
from src.contracts.character_interpretation import (
    CharacterReading,
    Evidence,
    Extractor,
    Region,
    Resolver,
    Source,
    Span,
    Widget,
)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FAMILY = "players-semantic-v1"
CONTROL = "players-reader-v1"
FILES = (
    "apps/live-control-ui/src/players/SheetActions.tsx",
    "apps/live-control-ui/src/players/importSheet.ts",
    "apps/live-control-ui/package-lock.json",
    "apps/live_control_server/services/character_evidence.py",
    "apps/live_control_server/services/character_structure.py",
    "src/contracts/character_interpretation.py",
    "evals/character_interpretation/README.md",
    "evals/character_interpretation/reader.mjs",
    "evals/character_interpretation/admission.py",
    "evals/character_interpretation/scoring.py",
    "evals/character_interpretation/proposals.py",
    "evals/character_interpretation/models.py",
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
        model_settings=fingerprint(),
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


def probe_record():
    text = "Paths: North Gate, East, South\n\nMarker • 2 / Cycle\nMove carefully."
    return Evidence(
        schema="evidence/v1",
        source=Source(
            managed_world="probe",
            native_world="probe",
            pc="probe",
            revision=1,
            sha256=sha256(text.encode()).hexdigest(),
        ),
        extractor=Extractor(method="probe", version="1"),
        spans=(
            Span(
                id="probe",
                page=1,
                ordinal=0,
                path=(),
                text=text,
                locator=Widget(field="Options", occurrence=0),
            ),
        ),
    )


class Structure:
    name = character_structure.VERSION

    def read(self, record):
        # evidence() rejects unresolved extraction issues for this comparison.
        return character_structure.interpret(Extraction(record, ())).reading

    def __call__(self, record):
        return self.read(record).model_dump(mode="json", by_alias=True)

    def validate(self, record, output):
        draft = CharacterReading.model_validate_json(json.dumps(output))
        reading = draft.interpretation
        if (
            draft.evidence != record
            or reading.input_digest != Extraction(record, ()).input_digest
            or reading.interpreter.version != self.name
            or reading.interpreter.method != "structure"
            or reading.interpreter.settings_digest
            != sha256(self.name.encode()).hexdigest()
            or reading.review != "draft"
        ):
            raise ValueError("Worker identity or input mismatch")
        by_id = {e.id: e for e in reading.entries}
        if any(
            link.refs != by_id[link.to].refs
            for link in reading.links
            if link.kind == "contains"
        ):
            raise ValueError("Membership citation mismatch")
        return draft

    def probe(self):
        record = probe_record()
        draft = self.validate(record, self(record))
        resolve = Resolver(record).resolve
        entries = {e.id: e for e in draft.interpretation.entries}
        links = draft.interpretation.links
        options = [
            entries[link.to]
            for link in links
            if link.kind == "contains" and entries[link.origin].label == "Paths"
        ]
        usage = [
            f
            for entry in entries.values()
            if entry.label == "Marker"
            for f in entry.facts
            if f.key == "printed_usage"
        ]
        return dict(
            memberships=int(
                [e.label for e in options] == ["North Gate", "East", "South"]
            ),
            usage=int([f.printed for f in usage] == ["2 / Cycle"]),
            cited=int(
                bool(options and usage)
                and all(
                    len(e.refs) == 1 and resolve(e.refs[0]) == e.label for e in options
                )
                and len(usage[0].refs) == 1
                and resolve(usage[0].refs[0]) == usage[0].printed
            ),
        )


WORKERS = {Reader.name: Reader, Structure.name: Structure}


def run(folder, plan, *, check, arm=CONTROL):
    gate = policy()
    pins = frozen(gate, folder)
    worker = Model(arm, folder) if arm in MODELS else WORKERS[arm]()

    def construct():
        if frozen(gate, folder) != pins:
            raise ValueError("Changed before construction")
        if isinstance(worker, Model):
            text = "Beacon 7"
            probe = probe_record()
            span = probe.spans[0].model_copy(
                update=dict(text=text, locator=Widget(field="Statistics", occurrence=0))
            )
            return worker.probe(probe.model_copy(update=dict(spans=(span,))))
        return worker.probe()

    actual = {"interpreter": worker.name}
    with gate.experiment(
        FAMILY,
        plan,
        folder / "reference/baseline.json",
        actual,
        pins,
        check=check,
        construct=construct,
    ) as receipt:
        if check:
            return
        out = folder / "runs" / receipt.stem
        out.mkdir(mode=0o700, parents=True, exist_ok=False)
        (out / "receipt.txt").write_text(receipt.name)
        if isinstance(worker, Model):
            (out / "probe.txt").write_text(worker.probe_path.name)
        for index in range(6):
            record = evidence(folder, index)
            if frozen(gate, folder) != pins:
                raise ValueError("Input changed after admission")
            if isinstance(worker, Model):
                result = worker(record)
                (out / f"{index}.json").write_text(json.dumps(result))
                if result["status"] == "route-mismatch":
                    raise ValueError("Unexpected provider model")
                continue
            start = time.monotonic()
            try:
                proposal = worker(record)
                if isinstance(worker, Structure):
                    try:
                        worker.validate(record, proposal)
                    except ValueError:
                        result = dict(status="invalid", rejected=proposal)
                    else:
                        result = dict(status="ok", proposal=proposal)
                else:
                    result = dict(status="ok", proposal=proposal)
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
    parser.add_argument("--arm", choices=(*WORKERS, *MODELS), default=CONTROL)
    args = parser.parse_args()
    run(args.folder, args.plan, check=not args.execute, arm=args.arm)
