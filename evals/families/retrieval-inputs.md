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
