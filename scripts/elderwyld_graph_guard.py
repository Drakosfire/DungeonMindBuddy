"""Private, model-free replay of the matched Graph discovery component."""

import hashlib
import json
import math
import os
import statistics
import sys
import time
from pathlib import Path
from types import SimpleNamespace

from psycopg.conninfo import conninfo_to_dict, make_conninfo

from dungeonmind.infrastructure.postgres.database import PostgresDatabase
from apps.live_control_server.services import native_graph_reads as graph
from apps.live_control_server.services.record_graph_discovery import RecordDiscovery, _metadata


BASELINE = Path(__file__).with_name("elderwyld_graph_baseline.json")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def evaluate(rows, baseline):
    expected = baseline["proofs"] * 3
    if len(rows) != 21 or [r["proof"] for r in rows] != expected:
        raise ValueError("Incomplete schedule or discovery evidence drift")
    times = sorted(r["ms"] for r in rows)
    if not all(math.isfinite(t) and t > 0 for t in times):
        raise ValueError("Invalid timing")
    median = statistics.median(times)
    p95 = times[19]
    passed = (median <= min(400, baseline["median_ms"] * 1.15)
              and p95 <= min(650, baseline["p95_ms"] * 1.15))
    return dict(median_ms=median, p95_ms=p95, passed=passed)


def snapshot(dsn, baseline):
    # This fixture intentionally projects all copied sources for the GM.
    # Never use the lab adapter with a production repository.
    parts = conninfo_to_dict(dsn)
    if (parts.get("host") != "127.0.0.1" or parts.get("dbname") != "current"
            or not parts.get("port") or {"service", "hostaddr"} & parts.keys()):
        raise ValueError("Use the isolated loopback snapshot database")
    db = PostgresDatabase(make_conninfo(dsn, hostaddr="127.0.0.1",
                                       options="-c default_transaction_read_only=on"))
    pin = SimpleNamespace(native_world_id="elderwyld", revision_id=baseline["revision"],
                          scope_mode="world", campaign_id=None)

    def sources(space, rows):
        if space != pin.native_world_id:
            raise ValueError("Unexpected source scope")
        return [artifact for artifact, _, _ in rows]

    return SimpleNamespace(repo=SimpleNamespace(record_database=db), pin=pin,
                           principal=SimpleNamespace(role="gm"), allowed=lambda: True,
                           _sources=sources)


def reader(records, baseline):
    head = _metadata(records)
    if head is None or head.source_epoch != baseline["epoch"]:
        raise ValueError("Snapshot authority drift")
    return RecordDiscovery(records, head)


def read(records, baseline, question):
    cache = {}
    hops = []
    start = time.perf_counter()
    source = reader(records, baseline)
    space, revision = source.head.space_id, source.head.revision_id
    result = source.search_entities(question)
    if result.completeness.status != "complete":
        raise ValueError("Incomplete Graph search")
    ids = tuple(hit.entity.entity_id for hit in result.hits)

    def prefetch(_, keys, context):
        pending = tuple(dict.fromkeys(k for k in keys if k not in cache))
        if pending:
            cache.update(zip(pending, source.get_entity_claims(pending), strict=True))

    matches, claims, gaps, _ = graph._entity_catalog(
        ids, None, space=space, revision_id=revision, scope_mode="world", campaign_id=None,
        read_entity=lambda _, key, context: cache[key], prefetch_entities=prefetch,
        assertion_digest=graph._selective_offer_digest((space, revision)), discovery_hops=hops,
    )
    elapsed = time.perf_counter() - start
    proof = [ids, matches, claims, gaps, hops, [
        (key, row.found, row.completeness.status,
         [(a.assertion_id, graph._wire_assertion_digest(a)) for a in row.assertions])
        for key, row in cache.items()
    ]]
    raw = json.dumps(proof, sort_keys=True, default=lambda x: x.model_dump(mode="json")
                     if hasattr(x, "model_dump") else str(x)).encode()
    return dict(ms=round(elapsed * 1000, 2), proof=digest(raw))


def main():
    baseline = json.loads(BASELINE.read_text())
    raw = Path(sys.argv[1]).read_bytes()
    if digest(raw) != baseline["workload"]:
        raise ValueError("Private workload changed")
    questions = json.loads(raw)
    records = snapshot(os.environ["ELDERWYLD_LAB_DSN"], baseline)
    if not reader(records, baseline).search_entities(questions[4]).hits:
        raise ValueError("Empty construction probe")
    rows = [read(records, baseline, q) for q in questions * 3]
    verdict = evaluate(rows, baseline)
    print(json.dumps(dict(**verdict, rows=rows)))
    return 0 if verdict["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
