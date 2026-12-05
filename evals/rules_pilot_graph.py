"""Run Buddy's graph preview controller on verified rulebook packets."""
import argparse
from dataclasses import replace
import json
from time import perf_counter

from evals.rules_pilot_cli import add_paid_arguments, claim_output_route, pilot_runner
from evals.rules_pilot_spend import route_identity
from graph_memory.extraction.extraction_profile import (
    ExtractionPassSpec,
    register_extraction_profile,
)
from graph_memory.extraction.graph_preview_runner import (
    ProductionExtractionRequest,
    run_production_extraction,
)
from graph_memory.extraction.source_adapter import NormalizedExtractionSource
from graph_memory.extraction.worldbuilding_plumbing_profile import WORLDBUILDING_PLUMBING_PROFILE

from apps.live_control_server.services.source_artifact_registry import _register_page_source
from graph_memory.evidence.source_artifact import GraphMemorySourceArtifact

PROFILE = register_extraction_profile(replace(
    WORLDBUILDING_PLUMBING_PROFILE,
    profile_id="rulebook_pilot",
    profile_version="0.4",
    use_model_evidence_aliases=True,
    admitted_source_domains=frozenset({"rules"}),
    admitted_document_classes=frozenset({"rulebook_page"}),
    node_passes=(ExtractionPassSpec(
        pass_id="object_pass",
        default_node_type="concept",
        instruction=(
            "Extract independently citable rule clauses and named definitions. "
            "Preserve scope, prerequisites, exceptions, timing, quantities, "
            "decision authority, and effect termination. Interpret table cells "
            "with their headers and notes. Keep evidence for each clause."
        ),
        progress_label="Extracting rules",
        include_dispositions=False,
    ),),
    edge_pass=replace(
        WORLDBUILDING_PLUMBING_PROFILE.edge_pass,
        instruction="Connect rules and definitions only when the supplied text supports the relationship. Preserve direction and qualifications.",
    ),
    enable_session_relationship_sweep=False,
    enable_automatic_identity_consolidation=False,
    enable_edge_evidence_inheritance=False,
    defer_unsupported_edges=True,
))


class MeteredPassClient:
    """Persist provider usage as each pass returns, including partial runs."""

    def __init__(self, delegate):
        self.delegate = delegate
        self.receipt = None
        self.prompt_aliases = None

    def retain_model_evidence_aliases(self, context):
        self.prompt_aliases = context

    def run_pass(self, pass_name, **kwargs):
        started = perf_counter()
        entry = {"pass": pass_name, "model": kwargs["model_id"]}
        try:
            result = self.delegate.run_pass(pass_name, **kwargs)
            entry.update({key: result.get(key) for key in (
                "usage", "cost_usd", "cost_info", "elapsed_ms", "response_id"
            )})
            raw_path = self.receipt.with_name(self.receipt.stem + ".passes.jsonl")
            with raw_path.open("a") as stream:
                stream.write(json.dumps({
                    "pass": pass_name, "response_id": result.get("response_id"),
                    "parsed": result["parsed"], "prompt_aliases": self.prompt_aliases,
                }) + "\n")
            return result
        except Exception as error:
            entry.update(error_type=type(error).__name__,
                         provider_status=getattr(error, "status_code", None))
            raise
        finally:
            entry["host_elapsed_s"] = perf_counter() - started
            with self.receipt.open("a") as stream:
                stream.write(json.dumps(entry) + "\n")


def main():
    parser = argparse.ArgumentParser()
    add_paid_arguments(parser)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--page", type=int)
    parser.add_argument("--variant", choices=("evidence-first", "distinct-endpoints"))
    args = parser.parse_args()
    route = route_identity(args.model)
    profile = PROFILE
    if args.variant:
        profile = register_extraction_profile(replace(
            PROFILE,
            profile_version="0.5" if args.variant == "evidence-first" else "0.6",
            edge_pass=replace(PROFILE.edge_pass, instruction=(
                "Before emitting an edge, select the exact source lines that "
                "establish the proposed relationship. Cite those lines on the "
                "edge itself. Omit unsupported relationships and comparisons "
                "inferred solely from shared inputs."
                + (" Connect two distinct inventory nodes. A supported node alone "
                   "does not warrant an edge. Return an empty edge list if needed."
                   if args.variant == "distinct-endpoints" else "")
            )),
        ))
    packets = json.loads(args.packets.read_text())
    if args.page is not None:
        packets = [packet for packet in packets if packet["pdf_page"] == args.page]
    if not packets:
        parser.error("no saved development packet matched")
    mode = args.variant or "initial"
    output = args.output / mode
    output.mkdir(parents=True, exist_ok=True)
    pending = []
    seen_pages = set()
    for packet in packets[:args.limit]:
        page = packet["pdf_page"]
        if page in seen_pages:
            parser.error(f"Duplicate source packet for PDF page {page}.")
        seen_pages.add(page)
        receipt = output / f"page-{page:03}.json"
        if receipt.exists():
            previous = json.loads(receipt.read_text())
            if (previous.get("profile") != profile.qualified_id
                    or previous.get("pilot_route") != route
                    or previous.get("source_artifact_id") != packet["source_artifact_id"]
                    or previous.get("source_sha256") != packet["source_sha256"]):
                parser.error(f"{receipt} uses another extraction profile, route, or source. Use a fresh output directory.")
            if previous.get("status") == "reviewable":
                continue
        pending.append((packet, receipt))

    try:
        claim_output_route(args.output, args.model)
    except (OSError, ValueError) as error:
        parser.error(str(error))

    for packet, receipt in pending:
        page = packet["pdf_page"]
        client = MeteredPassClient(pilot_runner(args, output / f"page-{page:03}.provider.jsonl"))
        client.receipt = output / f"page-{page:03}.usage.jsonl"
        source = NormalizedExtractionSource(
            **{key: value for key, value in packet.items() if key not in {"pdf_page", "outline_export"}},
            campaign_id=None,
            session_id=None,
        )
        _register_page_source(output, GraphMemorySourceArtifact(
            source_artifact_id=source.source_artifact_id,
            source_domain=source.source_domain,
            document_class=source.document_class,
            uri=source.source_uri,
            content_sha256=source.source_sha256,
        ), source.source_text)
        start = perf_counter()
        result = run_production_extraction(ProductionExtractionRequest(
            repo_root=output,
            source=source,
            profile_id=profile.profile_id,
            profile_version=profile.profile_version,
            category_client=client,
            model_id=args.model,
            allow_llm=True,
        ))
        receipt.write_text(json.dumps({
            "page": page,
            "profile": profile.qualified_id,
            "pilot_route": route,
            "source_artifact_id": source.source_artifact_id,
            "source_sha256": source.source_sha256,
            "run_id": result.run.run_id,
            "status": str(result.run.status),
            "failure_kind": result.failure_kind,
            "diagnostics": result.diagnostics,
            "elapsed_s": perf_counter() - start,
            "candidate_graph": result.candidate_graph,
        }, indent=2, default=str) + "\n")
        print(page, result.run.status, result.failure_kind, flush=True)
        if result.failure_kind is not None:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
