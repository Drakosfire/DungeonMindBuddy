"""Read-only authority checks for the restored Longmont benchmark. No model inputs."""

from contextlib import contextmanager
import os

import psycopg
from psycopg.conninfo import conninfo_to_dict

WORLD_ID = "dogfood-current-corpus-acceptance-v1"
DATABASE_NAME = "dmb_current_corpus_acceptance_v1"
TERMINAL_HEAD = "rev:cce8d24621d65a018d3e2922552f56f2"
SESSION_TEN = "rev:6d15a3f9f7d2208d444df1097db0166a"
GENESIS = "rev:b31956daf4790c79426381b90cc3fc69"


def connection_options():
    raw = os.environ.get("DUNGEONMIND_WORLD_GRAPH_AUTHORITY_DATABASE_URL")
    if not raw:
        raise ValueError("Set the isolated Longmont authority database URL")
    try:
        options = conninfo_to_dict(raw)
    except psycopg.Error:
        raise ValueError("Invalid Longmont database URL") from None
    if (options.get("dbname") != DATABASE_NAME or options.get("host") != "127.0.0.1"
            or set(options) - {"host", "port", "dbname", "user", "password"}
            or not options.get("port", "").isdecimal()):
        raise ValueError("Use the disposable loopback Longmont acceptance database")
    return options


@contextmanager
def connection():
    options = connection_options()
    with psycopg.connect(**options, hostaddr=options["host"], connect_timeout=5) as conn:
        conn.read_only = True
        conn.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
        yield conn


def read_head(conn):
    row = conn.execute(
        "SELECT head_revision_id FROM dungeonmind.world_graph_heads WHERE world_id = %s",
        (WORLD_ID,),
    ).fetchone()
    if row is None or row[0] != TERMINAL_HEAD:
        raise RuntimeError("Longmont acceptance head changed or unavailable")
    return row[0]


def verify_chain(parents, ledger):
    if len(ledger) != 44 or len(parents) != 45 or parents.get(GENESIS, False) is not None:
        raise ValueError("Expected genesis and 44 accepted Longmont sessions")
    parent = GENESIS
    for number, row in enumerate(ledger, 1):
        campaign, session = (1, number) if number <= 17 else (2, number - 17)
        child = row["receipt_child_revision"]
        if (row["ordinal"] != number or row["campaign_id"] != f"longmont-c{campaign}"
                or row["session_id"] != f"session-{session}"
                or row["sealed_parent_revision"] != parent or parents.get(child) != parent):
            raise ValueError(f"Longmont lineage mismatch at session ordinal {number}")
        parent = child
    if ledger[9]["receipt_child_revision"] != SESSION_TEN or parent != TERMINAL_HEAD:
        raise ValueError("Longmont acceptance pins changed")


def verify_revision(revision, payload, expected_parent):
    from dungeonmind.domain.canonical import canonical_sha256
    from dungeonmind.domain.revision_ids import compute_revision_id

    digest = canonical_sha256(payload)
    calculated = compute_revision_id(
        world_id=revision.world_id, parent_revision_id=revision.parent_revision_id,
        operation_ids=revision.operation_ids, graph_schema=revision.graph_schema,
        graph_payload_sha256=digest,
    )
    if (revision.world_id != WORLD_ID or revision.revision_id != SESSION_TEN
            or revision.parent_revision_id != expected_parent
            or revision.graph_payload_sha256 != digest or calculated != SESSION_TEN):
        raise ValueError("Stored Longmont revision identity mismatch")


def recorded_sources(conn):
    return set(conn.execute("""
        SELECT r.source_artifact_id, r.source_revision_id
        FROM dungeonmind.source_revisions r
        JOIN dungeonmind.source_artifacts a ON a.source_artifact_id = r.source_artifact_id
        WHERE a.world_id = %s
    """, (WORLD_ID,)))


def recap_span_witness(ledger, evidence, root):
    """Rebuild the original export IDs offline. This confers no source-open authority."""
    from hashlib import sha256
    from dungeonmind.contracts.evidence import EvidenceRef, SourceDomain
    from dungeonmind.domain.canonical import canonical_sha256
    from graph_memory.evidence.source_artifact import build_recap_source_artifact_id
    from graph_memory.source_span import build_source_span_index_for_text
    from apps.live_control_server.integrations.dungeonmind.contribution_mapping import (
        exported_contribution_evidence_ref_id,
    )

    directory = root / "corpus/eldyrwild-markdown/Longmont Campaign/Campaign 1/Session Recaps"
    candidates = {}
    artifacts = set()
    for number, row in enumerate(ledger[:10], 1):
        path = root / row["original_path"]
        if (row["campaign_id"] != "longmont-c1" or row["session_id"] != f"session-{number}"
                or path.suffix != ".md" or path.resolve().parent != directory.resolve()
                or not directory.resolve().is_relative_to(root.resolve())):
            raise ValueError("Longmont recap outside accepted scope")
        raw = path.read_bytes()
        digest = sha256(raw).hexdigest()
        artifact = build_recap_source_artifact_id(
            campaign_id=row["campaign_id"], session_id=row["session_id"], content_sha256=digest)
        revision = "sha256:" + digest
        if (row["original_sha256"], row["source_artifact_id"], row["source_revision_id"]) != (
                digest, artifact, revision):
            raise ValueError("Longmont recap differs from accepted source")
        artifacts.add(artifact)
        text = raw.decode("utf-8")
        lines = text.splitlines(keepends=True)
        index = build_source_span_index_for_text(
            source_artifact_id=artifact, content_sha256=digest, text=text)
        for span in index.spans:
            key = f"evidence:{artifact}:{span.source_span_id}"
            binding = EvidenceRef(evidence_ref_id=key, source_artifact_id=artifact,
                                  source_revision_id=revision, source_domain=SourceDomain.OTHER,
                                  can_open_source=False, can_highlight_span=False)
            exported = exported_contribution_evidence_ref_id(key, binding)
            paragraph = "".join(lines[span.start_line - 1:span.end_line])
            candidates[exported] = (artifact, revision, span.start_line, span.end_line,
                                    sha256(paragraph.encode()).hexdigest())

    matched = {}
    for ref in evidence:
        if ref["source_artifact_id"] == "artifact:party-registry:longmont-c1":
            continue  # The genesis roster is not a recap.
        key = ref["evidence_ref_id"]
        if (key in matched or key not in candidates or candidates[key][:2] != (
                ref["source_artifact_id"], ref["source_revision_id"])):
            raise ValueError("Longmont evidence lacks a unique original paragraph")
        matched[key] = candidates[key]
    if len(artifacts) != 10 or {item[0] for item in matched.values()} != artifacts:
        raise ValueError("Longmont recap coverage is incomplete")
    return {"recap_count": len(artifacts), "paragraph_count": len(matched),
            "witness_sha256": canonical_sha256(matched)}


def inspect_fixture(ledger):
    from pathlib import Path
    from dungeonmind.application.compatibility import (
        decode_legacy_graph_revision, verify_historical_semantic_parity,
    )
    from dungeonmind.application.graph_snapshot import VersionedUnionGraphSnapshotReader
    from dungeonmind.contracts.graph import WorldGraphRevision
    from dungeonmind.infrastructure.semantic_profiles import StaticSemanticProfileRegistry
    from dungeonmind_dnd.application.world_object_vocabulary import load_builtin_v3_descriptor

    with connection() as conn:
        read_head(conn)
        parents = dict(conn.execute(
            "SELECT revision_id, parent_revision_id FROM dungeonmind.graph_revisions WHERE world_id = %s",
            (WORLD_ID,),
        ))
        verify_chain(parents, ledger)
        raw, payload = conn.execute(
            "SELECT revision_payload, graph_payload FROM dungeonmind.graph_revisions "
            "WHERE world_id = %s AND revision_id = %s", (WORLD_ID, SESSION_TEN),
        ).fetchone()
        sources = recorded_sources(conn)
    revision = WorldGraphRevision.model_validate(raw)
    verify_revision(revision, payload, parents[SESSION_TEN])
    profiles = StaticSemanticProfileRegistry([load_builtin_v3_descriptor()])
    parsed = decode_legacy_graph_revision(
        revision=revision, graph_payload=payload, profile_registry=profiles,
    )
    snapshot = VersionedUnionGraphSnapshotReader(profile_registry=profiles).parse(
        graph_schema=revision.graph_schema, graph_payload=payload,
    )
    equal, witness, _ = verify_historical_semantic_parity(snapshot, parsed)
    if not equal:
        raise ValueError("Historical Longmont graph differs after decoding")
    evidence = payload["evidence_refs"]
    references = {(item["source_artifact_id"], item["source_revision_id"]) for item in evidence}
    return {
        "offline_recap_spans": recap_span_witness(ledger, evidence, Path(__file__).resolve().parents[2]),
        "revision_count": len(parents), "semantic_witness_sha256": witness,
        "object_count": len(payload["objects"]), "relationship_count": len(payload["relationships"]),
        "evidence_count": len(evidence), "openable_count": sum(item["can_open_source"] for item in evidence),
        "referenced_source_count": len(references), "recorded_source_count": len(references & sources),
    }
