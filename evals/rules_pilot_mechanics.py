"""Generate source-bound typed proposals from a Buddy development candidate."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

from evals.rules_pilot_cli import add_paid_arguments, pilot_runner
from evals.rules_pilot_citations import PhysicalCitationIndex
from evals.rules_pilot_source_branches import repeat_termination_evidence
from evals.rules_pilot_spend import DEEPSEEK_FLASH

PROMPT = """Extract explicitly supported tabletop rules from the numbered source.
Candidate observations are navigation hints. Use source lines as authority.
Return a JSON object with rules and unresolved arrays. Each rule has a subject,
operation, operands, scope, evidence_lines and, where present, exclusions,
decision_actor, timing and termination. Use structured operands with values,
units, references or nested operators. Preserve alternatives and ordering.
Use separate operations for eligibility, selection and state transitions.
Use unresolved for references whose definition is outside the source.
Do not infer missing mechanics or add relationships from shared inputs.
"""


BRANCH_GUIDANCE = """
For each conditional branch, emit its outcome only if source text explicitly
states that outcome for that branch. An outcome on failure does not establish
an outcome on success. Record an unspecified outcome as unresolved, and retain
the supported branch independently. Attach evidence_lines to each branch.
"""


def main():
    parser = argparse.ArgumentParser()
    add_paid_arguments(parser)
    parser.add_argument("--stage", choices=("mechanics", "continuation"), required=True)
    parser.add_argument("--graph-dir", type=Path, help="Directory containing page graph receipts")
    parser.add_argument("--continuation-report", type=Path, help="Saved continuation delta staging report")
    parser.add_argument("page", type=int, nargs="?")
    parser.add_argument("--explicit-branches", action="store_true")
    parser.add_argument("--physical-citations", type=Path, help="Host-only citation manifest bound to the source packets")
    args = parser.parse_args()
    packets = json.loads(args.packets.read_text())
    selected = [p for p in packets if args.page is None or p["pdf_page"] == args.page]
    if not selected:
        parser.error("no saved development packet matched")
    if args.stage == "continuation":
        if args.continuation_report is None:
            parser.error("continuation requires a saved delta staging report")
        staged = {entry["page"]: entry for entry in json.loads(args.continuation_report.read_text())}
        for packet in selected:
            page = packet["pdf_page"]
            entry = staged.get(page)
            if (not entry or entry["novel_lines"] < 1
                    or entry["input_bytes"] != len(packet["source_text"].encode())):
                parser.error(f"page {page} does not match a staged continuation delta")
    args.citation_index = None
    if args.physical_citations:
        raw = args.physical_citations.read_bytes()
        args.citation_sha256 = sha256(raw).hexdigest()
        try:
            args.citation_index = PhysicalCitationIndex(packets, json.loads(raw), [p["pdf_page"] for p in selected])
            for packet in selected:
                output = receipt_path(packet, args)
                if output.exists() and json.loads(output.read_text()).get("physical_citation_input") != receipt_identity(packet, args):
                    raise ValueError(f"{output} uses another citation manifest or source. Use a fresh output directory.")
        except (ValueError, TypeError, KeyError) as error:
            parser.error(str(error))
    args.output.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=4) as workers:
        list(workers.map(lambda packet: propose(packet, args), selected))



def bind_rules(rules, source, lines, offsets, page):
    valid, rejected, bindings = [], [], []
    line_numbers = {str(number): number for number in source}
    for ordinal, rule in enumerate(rules, 1):
        selectors = rule.get("evidence_lines") if isinstance(rule, dict) else None
        if (not isinstance(selectors, list) or not selectors or
                any(type(n) not in (int, str) or str(n) not in line_numbers for n in selectors)):
            rejected.append({"ordinal": ordinal, "reason": "missing_or_invalid_evidence", "proposal": rule})
            continue
        selectors = [line_numbers[str(n)] for n in selectors]
        valid.append({**rule, "evidence_lines": selectors})
        bindings.append([{"pdf_page": page, "line": n, "start_byte": offsets[n-1],
                          "end_byte": offsets[n], "sha256": sha256(lines[n-1].encode()).hexdigest()}
                         for n in selectors])
    return valid, rejected, bindings


def receipt_path(packet, args):
    page = packet["pdf_page"]
    suffix = "-explicit-branches" if args.explicit_branches else ""
    return args.output / f"{args.stage}-page-{page:03}{suffix}.json"


def receipt_identity(packet, args):
    return {"manifest_sha256": args.citation_sha256, "source_sha256": packet["source_sha256"],
            "source_artifact_id": packet["source_artifact_id"]}


def propose(packet, args):
    page = packet["pdf_page"]
    output = receipt_path(packet, args)
    if output.exists():
        if args.explicit_branches:
            source_text = packet["source_text"]
            source_sha256 = sha256(source_text.encode()).hexdigest()
            sidecar = output.with_suffix(f".source-branches-{source_sha256}.json")
            if not sidecar.exists():
                sidecar.write_text(json.dumps({
                    "source_sha256": source_sha256,
                    "source_branch_evidence": repeat_termination_evidence(source_text, page),
                }, indent=2) + "\n")
        return
    runner = pilot_runner(args, output.with_suffix(".provider.jsonl"))
    graph_dir = args.graph_dir or args.output / "initial"
    receipt = json.loads((graph_dir / f"page-{page:03}.json").read_text())
    # The frozen continuation stager writes a filtered hint projection without status.
    if receipt.get("status", "reviewable" if args.stage == "continuation" else None) != "reviewable":
        raise ValueError(f"page {page} graph is not reviewable")
    lines = packet["source_text"].splitlines(keepends=True)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line.encode()))
    observations = [{"label": n["label"], "description": n["description"]}
                    for n in (receipt["candidate_graph"] or {}).get("nodes", [])]
    payload = {
        "source": {i: line for i, line in enumerate(lines, start=1) if line.strip()},
        "candidate_observations": observations,
    }
    started = perf_counter()
    response = runner.extract(
        args.stage, instructions=PROMPT + (BRANCH_GUIDANCE if args.explicit_branches else ""),
        user_content="Return JSON for this source packet.\n" + json.dumps(payload),
    )
    elapsed = perf_counter() - started
    raw = {"response_id": response["response_id"], "model": DEEPSEEK_FLASH,
           "elapsed_s": elapsed, "usage": response["usage"],
           "output_text": response["raw_text"]}
    with output.with_suffix(".raw.json").open("x") as stream:
        json.dump(raw, stream, indent=2)
    result = response["parsed"]
    valid, rejected, bindings = bind_rules(result["rules"], payload["source"], lines, offsets, page)
    citation_fields = {}
    citations = getattr(args, "citation_index", None)
    if citations is not None:
        valid, rejected, bindings, contexts = citations.route(page, valid, bindings, rejected)
        citation_fields.update(physical_citation_input=receipt_identity(packet, args), owner_context=contexts)
    result["rules"] = valid
    with output.open("x") as f:
        record = {"page": page, "model": DEEPSEEK_FLASH, "elapsed_s": elapsed,
                  "usage": response["usage"], "proposals": result,
                  "bindings": bindings, "rejected": rejected, **citation_fields}
        if args.explicit_branches:
            record["source_branch_evidence"] = repeat_termination_evidence(packet["source_text"], page)
        json.dump(record, f, indent=2)
    print(f"Page {page}: {len(bindings)} source-bound proposals, {elapsed:.2f}s")


if __name__ == "__main__":
    main()
