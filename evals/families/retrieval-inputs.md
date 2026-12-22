# B03 qualification inputs · 2026-12-21

Offline preparation for [the current baseline](current-674202b.md).
No model calls, retrieval score or authority to launch. The audited
[qualification](../../Docs/Reports/REPORT-shared-retrieval-qualification.md)
combines two different development database backups. The earlier shared
App template's companion graph has epoch 194. Using it changes the test.

1. Restore the private wave3 Core dump (SHA-256
   `575262f2aa71f9e19765491f47c013ef5df3a766963ab4a4b5d75dfb33100bc9`)
   without owners or ACLs on disposable pgvector 0.8.6 PostgreSQL 16.
   Save the result of `row_inventory(core_dsn, readonly=readonly, project_in_database=True)`
   as JSON before migration. Import these helpers from
   `evals.buddy_benchmark.artifacts` and `evals.buddy_benchmark.cohort_capture`.
   Require the ORIGINAL digest in retrieval_inputs.py. The 47 tables and
   81,398 rows matched the archived inventory including Core 0025.
2. Restore only the isolated benchmark_shared_app_template from the
   development cluster 7711451860937605159, database OID 199369, App 0189.
   Use disposable copies. Apply the locked DungeonMind a27f6e7 migrations
   through 0029 with the non-login deletion guard and Buddy 674202b
   application_state.cli.upgrade_to_head through 0293.
   Keep the original backups untouched.
3. Verify from a private offline process using trusted isolated lab DSNs.
   Give the Core reader read-only access to every Core table. Use the
   original build manifest, reconciled compact oracle and pinned checkout.
   Do not pass the oracle, archive settings or prior conversations into a
   product request.

```python
from pathlib import Path
from os import environ as env
from evals.families.retrieval_inputs import verify_fixture

print(verify_fixture(
    manifest=Path(env["B03_BUILD_MANIFEST"]),
    oracle=Path(env["B03_ORACLE"]),
    corpus=Path(env["B03_PRODUCT"]) / "corpus/eldyrwild-markdown",
    original=Path(env["B03_BEFORE_JSON"]),
    core_dsn=env["B03_LOCAL_READER"],
    app_dsn=env["B03_LOCAL_TEMPLATE"],
))
```

The migrated inventory has 50 tables and 81,550 rows. The ledger of
changes comprises the schema version, two empty tables, 152 identity
claims and the new nullable retired payload digest on 2,336 graph
revisions. Hashing row_to_json in the original column order excluding
that null column reproduced all 2,336 original row hashes. Both saved
documents matched their pinned UTF-8 content and revision numbers.

The check binds 15 ordered questions, 72 oracle items, 84 UTF-8 byte
ranges and seven source files. It does not verify all App rows, fresh
conversation isolation, source reopening or provider inputs. Those require
separate runtime evidence on each of the four routes.

## Current World request binding

Run `python -m pytest tests/test_benchmark_families.py -k b03` in the
locked Buddy environment. The developer fixture check uses
`questions(build_manifest)` from retrieval_inputs, then for each route
in retrieval_routes.ROUTES and each of the 15 ordered cases:

```python
from evals.families.retrieval_routes import Position

# Allocate the two client IDs before submission. Read a fresh empty App conversation.
position = Position(route, case["id"], client_id, surface_instance_id,
                    history["active_conversation_id"], history["pointer_revision"])
request = position.request(cases)
position.validate_send(cases, history, request)
```

Retain the scheduled position separately from observed bytes. At capture
call `position.verify(cases, history, observed_request, ready, prepared, terminal)`
with the original history and the three local transport artifacts. Require
World context capture on **all** four routes. Saved Build and Adventure
provide origin_work only. The pinned Adventure has no selected scene.
A World-only route omits origin_work. Matching the original intent,
idempotency key, first sequence and attempt prevents substitution by
another saved turn. The authorization reports an admitted excerpt,
unavailability or no saved excerpt separately from the attached origin.
It does not prove any writer used the evidence. The route adapter does
not launch, grant permission, deduplicate a batch or score retrieval.

This measures the current World API shape. Historical direct editor
requests have different semantics. Keep comparisons descriptive and
report historical denominators separately.

## Offline service rehearsal

The first Send must include `observed_reply_id: null`. The request
parser alone accepts omission, but the service rejects omission with
422 before a decision. A new conversation must be active, empty, have
no pagination cursor and match the new pointer.

Use a separate evaluation process and a disposable App template from
the audited restore. Overlay only retrieval_inputs.py, retrieval_routes.py,
retrieval_capture.py under evals/families and tests/test_benchmark_families.py
onto an isolated checkout of 674202b. Keep its worker, apps, dependencies
and src unchanged. Use the pinned Python and Node from the family baseline.
Set B03_TEST_OWNER to the loopback PostgreSQL administrator URL ending in
/postgres. Set B03_TEST_TEMPLATE to the App pin JSON (host, port, database,
oid and system_identifier), B03_LOCAL_READER to the locked read-only
Core URL and B03_BUILD_MANIFEST to the private archived input path.
Exclude real model credentials. Run in isolation with the managed test runner.

```sh
python -m pytest -q --import-mode=importlib -p no:cacheprovider \
  tests/test_benchmark_families.py::test_b03_four_offline_packets
```

The test clones App and uses local operator with a synthetic discussion
decision for Q01 on each route. The ordinary writer transport stops at
the SDK boundary. Require an exact surface-specific delivery failure
plus the original durable interrupted row and prepared bytes. An arbitrary
503 cannot pass. Private artifacts include source and request text. Keep
them local. This rehearsal has no score or live registration. No source
selection, successful answer, citation or timing claim follows from it.

## Exact text readback

Run offline on the audited graph. Keep the local App connection read-only
and use the restricted Core reader. Use the product checkout and overlay
above plus retrieval_readback.py. Supply an archive root per route with
the private question directories and original narrowed citation ledger.
The frozen ledger digests belong only to historical verification.

```python
from os import environ
from pathlib import Path
from evals.families.retrieval_inputs import questions
from evals.families.retrieval_readback import ARCHIVES, historical

cases = questions(Path(environ["B03_BUILD_MANIFEST"]))
for route in ARCHIVES:
    folder = Path(environ["B03_" + route.upper().replace("-", "_")])
    packets = historical(route, folder, cases)
    print(route, len(packets), sum(len(p["rows"]) for p in packets.values()))
```

Set DUNGEONBUDDY_APPLICATION_STATE_DATABASE_URL and
DUNGEONMIND_WORLD_GRAPH_AUTHORITY_DATABASE_URL to the isolated endpoints.
The historical checks require the old surface for each archived turn.
For a new position first validate the current route and original Send
with Position.verify. Use reopen(ready, prepared, terminal) on the same
three objects and join the returned turn, frame and request hashes.
No archived result can stand in for a new read.

Readback reconstructs the authorized writer evidence, verifies the full
acquired section and counts only the lines actually offered. Assertion
batches stay inside the original grant and require exact support on the
pinned revision. No text leaves the lab. Unsupported statement handles,
non-text assertion support, missing or changed bytes stop verification.
A valid empty packet returns zero rows and earns no witness credit.
Keep timing of readback outside the ordinary request.

## Offline coverage scoring

Keep the oracle outside every capture process. In the readback environment
above, include retrieval_score.py in the evaluation overlay and use the
following instead of the historical loop to check coverage.

```python
from evals.families.retrieval_score import replay

for route in ARCHIVES:
    folder = Path(environ["B03_" + route.upper().replace("-", "_")])
    report = replay(route, folder, cases, Path(environ["B03_ORACLE"]))
    print(route, report["totals"])
```

On 2026-12-21 the restored graph and the pinned reader reproduced the
[historical comparison](../../Docs/Reports/REPORT-shared-retrieval-qualification.md#per-question-observations).
All 60 original per-question coverage and reopening counts matched. Each
route missed only the Q06 escape with Ephanna and offered zero whole bodies.

| Archived route | Items | Exact options | Direct support | Passages |
|---|---:|---:|---:|---:|
| Saved Build | 71/72 | 4,149 | 168 | 476 |
| World Build | 71/72 | 5,014 | 174 | 481 |
| World Adventure | 71/72 | 5,275 | 179 | 479 |
| Saved Adventure | 71/72 | 4,434 | 193 | 536 |

Each required group needs one complete alternative. Within that alternative
all intervals must be covered. Join overlapping or touching ranges only
within the same artifact, revision and content digest. Direct support counts
an option once when a single span covers at least one whole interval.
This lower bound does not grade the usefulness of other options.

For current packets call score_position with the frozen oracle, cases,
original scheduled Position, initial fresh history, observed request,
ready, prepared and terminal receipts. It rechecks first-attempt binding
and reopens the packet. Empty evidence earns zero. Absent or unverified
packets cannot enter the complete historical matrix. Keep missing positions,
failed attempts and unobserved cases in the separate schedule ledger.
This component does not determine admission, timing, recap limits or
answer quality. All four Q01 simulated discussion packets scored zero
coverage in a separate negative check.
