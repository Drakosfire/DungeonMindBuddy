"""Offline B03 fixture checks. Never return witness prose or execute archived requests."""

import json
from hashlib import sha256
from pathlib import Path

CASES = "533e56bad40b75c0e80f3322aa8b3317b5b56850a017a06aad4e494147949112"
ORACLE = "274766cd122e02911ad502b0f984597b6fe2b49ca3c171c20781d32a36a236cb"
ORIGINAL = "874c14287cfadc68de3a097261fe859be430b90aa267d043bc9d9b7aa6304b3c"
MIGRATED = "9cd67e08680eb41c3473bee214a6b7c2da042d837b8d5ab406fe3366b73383dc"
HEAD = "rev:131d7f948ea7d8b88dec0b7a27fbc912"
DOCUMENTS = (
    (
        "0e155728-33d9-45f8-809d-aae309eaa271",
        "plan",
        2,
        1,
        "5c4e4383a04b1dfd3808644396d20f1885a7445b7493e68f80e870369381ea44",
    ),
    (
        "77940b05-c350-428a-88a3-2fc433ad6df0",
        "worldbuilding_source",
        24,
        23,
        "14cb44f9157dc2f851c21ca244d2973d72b9093eb08d184293d2f116016b4bc6",
    ),
)


def digest(value):
    return sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def questions(manifest: Path):
    data = json.loads(manifest.read_bytes())
    if data["world"] != "elderwyld" or digest(data["cases"]) != CASES:
        raise ValueError("B03 question drift")
    return data["cases"]


def check_ranges(items, corpus):
    ranges = [
        w
        for item in items
        for group in item["groups"].values()
        for path in group
        for w in path
    ]
    required = {w["source"][2] for w in ranges}
    sources = {}
    for file in corpus.rglob("*.md"):
        body = file.read_bytes()
        key = sha256(body).hexdigest()
        if key in required:
            sources[key] = body
    for w in ranges:
        key = w["source"][2]
        if (
            key not in sources
            or not 0 <= w["start"] < w["end"] <= len(sources[key])
            or sources[key][w["start"] : w["end"]] != w["text"].encode()
        ):
            raise ValueError("B03 source or byte range drift")
    return len(ranges), len(sources)


def gold(oracle: Path, corpus: Path):
    raw = oracle.read_bytes()
    if sha256(raw).hexdigest() != ORACLE:
        raise ValueError("B03 oracle drift")
    items = json.loads(raw)
    if len(items) != 72 or check_ranges(items, corpus) != (84, 7):
        raise ValueError("B03 witness inventory drift")
    return {"witnesses": 72, "ranges": 84, "sources": 7}


def documents(conn):
    rows = conn.execute(
        """
    SELECT w.work_object_id::text AS id, w.kind, w.status, w.object_revision, r.revision_n,
           r.content_sha256, encode(sha256(convert_to(r.markdown,'UTF8')),'hex') AS actual
    FROM content.work_object w JOIN content.work_revision r
      ON r.work_revision_id=w.current_revision_id AND r.work_object_id=w.work_object_id
         AND w.world_id=r.world_id
    WHERE w.world_id='elderwyld' AND w.work_object_id::text=ANY(%s)
    ORDER BY w.work_object_id::text
    """,
        ([d[0] for d in DOCUMENTS],),
    ).fetchall()
    observed = tuple(
        (r["id"], r["kind"], r["object_revision"], r["revision_n"], r["content_sha256"])
        for r in rows
    )
    if observed != DOCUMENTS or any(
        r["status"] != "active" or r["actual"] != r["content_sha256"] for r in rows
    ):
        raise ValueError("B03 saved document drift")
    return len(rows)


def graph(conn):
    heads = conn.execute(
        "SELECT head_revision_id FROM dungeonmind.knowledge_heads WHERE space_id='elderwyld'"
    ).fetchall()
    epochs = conn.execute(
        "SELECT epoch FROM dungeonmind.knowledge_native_source_authority"
    ).fetchall()
    if heads != [{"head_revision_id": HEAD}] or epochs != [{"epoch": 1441}]:
        raise ValueError("B03 graph revision or epoch drift")
    return {"head": HEAD, "epoch": 1441}


def verify_fixture(*, manifest, oracle, corpus, original, core_dsn, app_dsn):
    """Private offline audit only. Caller supplies isolated lab connections."""
    from evals.buddy_benchmark.artifacts import row_inventory
    from evals.buddy_benchmark.cohort_capture import readonly

    if digest(json.loads(original.read_bytes())) != ORIGINAL:
        raise ValueError("B03 original inventory drift")
    counts = gold(oracle, corpus)
    counts["questions"] = len(questions(manifest))
    with readonly(app_dsn) as conn:
        if conn.execute(
            "SELECT version_num FROM application_state.schema_migrations"
        ).fetchall() != [{"version_num": "20261220_0293"}]:
            raise ValueError("B03 App schema drift")
        counts["documents"] = documents(conn)
    with readonly(core_dsn) as conn:
        counts.update(graph(conn))
    current = row_inventory(core_dsn, readonly=readonly, project_in_database=True)
    if digest(current) != MIGRATED:
        raise ValueError("B03 migrated inventory drift")
    return counts | {"original": ORIGINAL, "migrated": MIGRATED}
