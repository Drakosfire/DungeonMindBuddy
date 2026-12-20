"""Offline SDK serialization check. Never send a request or generate a reply."""

import argparse
import asyncio
import hashlib
import json
from pathlib import Path
from unittest.mock import patch

import httpx
from pydantic import ValidationError
from generationengine import GenerationEngineError, text_dispatch

from apps.live_control_server.services import rules_lawyer as lawyer
from apps.live_control_server.services.precision_evidence import (
    EvidenceIndex,
    ReaderSelection,
    Selection,
)
from evals.srd_research import policy
from rules_precision.local_worker import BOOK


def verify_wire(raw, ask, sources):
    wire = json.loads(raw)
    payload = json.loads(wire["input"][0]["content"])
    if payload.get("question") != ask.question or payload.get("conversation") != [
        item.model_dump() for item in ask.history
    ]:
        raise ValueError("Question or history changed")
    actual = payload["passages"]
    expected = {k: dict(section=p.section, text=p.text) for k, p in sources.items()}
    if list(actual) != list(expected) or actual != expected:
        raise ValueError("Altered passage delivery")
    alias = next(reversed(sources))
    answer = lawyer.resolve(
        json.dumps({"answer_segments": [dict(role="clarification", text="probe?", sources=[alias])]}), sources
    )
    if answer["passages"] != [sources[alias].model_dump()]:
        raise ValueError("Late citation mismatch")


async def capture(ask, sources):
    gate = text_dispatch.TextDispatchGate
    result = {}

    def intercept(authorize, record):
        async def inspect(request):
            verify_wire(request.body, ask, sources)
            result.update(size=len(request.body), allowed=await authorize(request))
            return False

        async def observe(event):
            if event.outcome != "known_not_sent":
                raise AssertionError("Unexpected dispatch")
            result["not_sent"] = True
            return await record(event)

        return gate(inspect, observe)

    async def check():
        pass

    def forbidden(_):
        raise AssertionError("Unexpected transport call")

    with patch.object(text_dispatch, "TextDispatchGate", intercept):
        try:
            await lawyer.write(
                ask,
                sources,
                forbidden,
                check,
                transport=httpx.MockTransport(forbidden),
                api_key="offline-fixture",
            )
        except GenerationEngineError:
            if result.get("not_sent") and "allowed" in result:
                return result
            raise
    raise AssertionError("No dispatch captured")


def align(queries, packets):
    keys = [q["id"] for q in queries]
    if len(set(keys)) != len(keys) or keys != [p["id"] for p in packets]:
        raise ValueError("Question order mismatch")


def run(plan, archive, artifact, output):
    gate = policy()
    evidence = archive / "3F-precision/L/packets.jsonl"
    questions = (archive / "3B-full-srd/benchmark/queries.json").read_bytes()
    digest = gate.digest(artifact)
    frozen = dict(
        artifact=digest, queries=hashlib.sha256(questions).hexdigest(), writer="off"
    )
    actual = dict(selection="reviewed-l", transport="full-text")
    choice = Selection(book=BOOK, edition=digest)
    cases = []

    def construct():
        raw = evidence.read_bytes()
        if hashlib.sha256(raw).hexdigest() != gate.load(plan)["evidence_sha256"]:
            raise ValueError("Packet digest drift")
        index = EvidenceIndex(choice, artifact)
        queries = json.loads(questions)
        packets = [json.loads(line) for line in raw.splitlines()]
        align(queries, packets)
        for q, p in zip(queries, packets, strict=True):
            selection = ReaderSelection(**choice.model_dump(), ids=p["ids"])
            sources = index.resolve(selection)
            if not sources or len(sources) != len(p["ids"]):
                raise ValueError("Incomplete resolution")
            try:
                ask = lawyer.Ask(
                    **choice.model_dump(), question=q["question"], history=[]
                )
            except ValidationError as exc:
                if [(e["loc"], e["type"]) for e in exc.errors()] != [
                    (("question",), "string_too_long")
                ]:
                    raise
                ask = None
            cases.append((ask, sources))
        ask, sources = next((q, s) for q, s in cases if q is not None)
        first = asyncio.run(capture(ask, sources))
        return dict(
            joined_queries=len(cases),
            ordered_ids=sum(len(p["ids"]) for p in packets),
            bound_sources=sum(len(s) for _, s in cases),
            wire_bytes=first["size"],
            late_citation=1,
        )

    with gate.experiment(
        "precision-delivery", plan, evidence, actual, frozen, construct=construct
    ) as receipt:
        history = [
            lawyer.Exchange(question="Q" * 1600, answer="A" * 8000) for _ in range(3)
        ]
        results = {}
        for label, prior in (("empty", []), ("full_ascii", history)):
            records = [
                asyncio.run(capture(q.model_copy(update=dict(history=prior)), s))
                for q, s in cases
                if q is not None
            ]
            results[label] = dict(
                count=len(cases),
                intake_rejected=len(cases) - len(records),
                dispatch_rejected=sum(not r["allowed"] for r in records),
                largest=max(r["size"] for r in records),
            )
        with output.open("x") as f:
            json.dump(dict(receipt=receipt.name, results=results), f, indent=2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("plan", "archive", "artifact", "output"):
        parser.add_argument(name, type=Path)
    run(**vars(parser.parse_args()))
