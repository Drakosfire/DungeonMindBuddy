# WorldGraph restore rehearsal for World removal

Operator scope · Buddy release operator under the user's isolated restore
approval. This procedure exercises data recovery on the serving schema.
The [provider decision](https://github.com/Drakosfire/DungeonOverMind/issues/119#issuecomment-7661390099)
separately governs the schema change, reader release and activation.

## Rehearse without changing the serving database

1. Check the running graph image digest, serving schema, extension versions,
   free RAM and filesystem space. Budget for the archive, restored tables,
   indexes and WAL. Identify the graph database explicitly. APP, rehearsal
   databases and cluster-wide credentials are outside the backup scope.
2. Record the effective runtime privileges on the five guarded relations
   and the schema version table, migration ownership, role attributes and
   default ACLs in a read-only transaction. Use SET LOCAL ROLE for the
   runtime checks. Never print connection strings or table contents.
3. Start a fresh instance of the same PG16 image by immutable ID. Disable
   networking and container logs. Publish no ports, mount no live storage,
   use a fresh anonymous volume, cap resources and record the container ID.
   Verify PostgreSQL accepts connections to the empty destination.
4. Stream a custom archive from the serving database into a private file in
   the isolated container. Use pg_dump with a three-second lock wait limit,
   compression level 1, no ACLs and no ownership replay. Require successful
   exit of both pipeline stages. Keep the dump on the host. Restrict access
   to the isolated PostgreSQL user. Never publish the dump or its TOC.
5. Inspect the archive TOC. Use pg_restore with --single-transaction,
   --exit-on-error, --no-owner and --no-acl on the isolated database.
   Keep errors private. Independently stream the archive's data section,
   counting one row per line between each dungeonmind table COPY header
   and its terminator. Compare by table name with exact restored counts,
   including empty tables. Verify version, vector extension and valid
   indexes. Fail on missing tables, extra tables or count differences.
6. Record aggregates only. After checks, confirm the disposable container
   ID and isolation, then remove that instance with its anonymous volume.
   The temporary dump is never the production rollback backup.

## Cutover and recovery boundary

This replay omits grants and ownership. Before cutover, prove equivalent
roles and effective privileges on the separate synthetic migration fixture.
Follow the [release runbook](RUNBOOK-buddy-production-deployment.md) for
fresh protected backups and reader compatibility. Never apply 0026 alone.
If either migration fails inside the approved atomic transaction, roll back
that transaction and verify the original schema and writer. After commit,
stop affected writes on a failed integrity check. Retain the original
authority and backups. Reconcile later writes and use reviewed forward
recovery before switching readers. Never overwrite the serving database
with the rehearsal copy or silently rewind acknowledged writes.

## 2026-12-19 result

The isolated single-transaction restore succeeded. All 47 archive table
entries matched the restored table names and row counts. Zero invalid
indexes. Schema 0025_native_span_terms, vector 0.8.6. Removed the isolated
container and verified its anonymous volume was gone. No live role or
schema changes. This comparison covers row counts, not byte-level parity.

The serving migration role owns 46 tables and can create in the schema.
The cluster administrator owns one. Neither runtime nor migration role is
superuser, CREATEROLE or BYPASSRLS. Runtime lacks schema CREATE. There
were zero default ACL entries. Runtime has SELECT, INSERT, UPDATE and DELETE
on 44 tables including all five future guard targets, SELECT on alembic_version,
SELECT and INSERT on knowledge_native_read_artifacts, and SELECT, INSERT
and UPDATE on knowledge_native_span_terms. No runtime TRUNCATE on these
47 tables. Recheck at cutover. No new receipt or guard privileges have
been proven on the live authority.

## 2026-12-20 production upgrade

The [operator record](https://github.com/Drakosfire/DungeonOverMind/issues/119#issuecomment-7892213155)
covers the coordinated upgrade from 0025 through 0029. The protected
pre-upgrade archive retained owners and ACLs. Its checksum passed before
restore and again before migration. The isolated restore matched all 47
table counts, the ownership split and the runtime grants checked. The same
single transaction passed there and under the production deployment lock.
The three guard functions run under the restricted owner. All 180 graph
heads resolved. The serving reader opened a saved revision. The temporary
restore and its volume were removed. Keep the protected archive.

For future restores preserve function ownership and ACLs. The earlier
no-ACL exercise alone cannot verify an upgraded database. Verify the three
security-definer functions, both ledgers and the identity table before
enabling writes. Never grant the ordinary runtime access to the ledgers.

## Restricted World deletion rehearsal

Use only the opt-in disposable native PG16 cluster and a separate
disposable APP fixture. Pair DungeonMind a27f6e7b (#348) with WorldKeeper
20d82c31 (#26). Put both checkouts' src directories first on PYTHONPATH
and set DMB_NATIVE_RECAP_TEST_CORE_ROOT to that DungeonMind checkout.
The fixture upgrades the native database to the selected checkout's head.
Require the 0027 guard, 0028 identity claims and 0029 decisions. Create an unprivileged NOLOGIN
NOINHERIT role named dmb_fixture_purge there before running
`python -m pytest -q -rs tests/application_state/test_world_native_deletion.py`.
Check that all restricted-role cases ran, including mixed batch retirement.
The tests skip without this role and grant privileges only inside fresh fixture databases. Dispose
of the cluster after qualification.

The purge_database fixture records the tested permissions. Core reads
knowledge_deletion_receipts during preview and inserts the receipt during
commit. The paired reservation provider also needs SELECT on
dungeonmind.world_identity_claim to verify retirement in both namespaces.
The deletion connection reads dungeonmind.deletion_decision and can
insert only operation_id, purge_id, cancellation and fingerprint. Core's
trigger alone writes success markers. APP 0289 requires its separate
settlement grant and preserved function privileges. Check cancellation
after lost response before enabling it. Keep mutation of identity claims
inside Core. World removal also deletes
read artifacts and span terms. Several
tables need column UPDATE permission for SELECT FOR UPDATE. The fixture
uses SET ROLE at connection startup with an administrator session.
It proves effective query permissions only. It does not test service
credentials, login isolation or the serving role configuration.

Keep ordinary writers isolated from receipts. Before activation, review
the separate deletion identity and verify its actual connection and
effective grants, including absence of receipt modification and removal
rights. Do not apply the fixture grants to the running service.

## Hosted registration (release held)

Leave DMB_WORLD_DELETION_ENABLED unset or 0 until the coordinated
migration, backup, reader, grants and activation approvals clear. Set
the two passwords only through the protected service environment. Buddy
uses the existing database coordinates and transport settings. Do not
supply a second database target or a connection with service or options
overrides.

Check database CONNECT with the actual login over the service connection.
Production required an explicit grant on dmb_graph. SET ROLE on an existing
connection does not exercise this check. Grant CONNECT only on the assigned
database. Check APP separately after its settlement functions exist.

* DMB_WORLD_PURGE_PASSWORD authenticates dmb_world_purge on WorldGraph.
  Require the scoped rights exercised by purge_database above. The login
  cannot update or erase either ledger or insert a success marker directly.
* DMB_WORLD_SETTLEMENT_PASSWORD authenticates dmb_world_settlement on APP.
  Only terminal cancellation release uses this login. It must read the
  schema version, owner and pending journal, lock the original binding
  and call workspace.lock_world_admission and workspace.release_world_claim.
  Verify the permissions in test_hosted_registration_with_disposable_logins.
  Keep PUBLIC execution revoked. Ordinary connections retain their existing
  authority. Never substitute an administrator or grant journal deletion.

In isolated fixtures only, require the ordinary dmb_app_runtime role on
the disposable APP cluster. Precreate the two LOGIN roles with random secrets
on their respective clusters. Grant the first membership in dmb_fixture_purge.
Supply the two matching passwords and DMB_TEST_WORLD_LOGINS=1 when running
the registration test. It grants permissions in temporary test databases.
Remove both fixture logins afterward.

When approved, set DMB_WORLD_DELETION_ENABLED=1 and restart the hosted
worker through the release process. Startup checks both identities and
ledger restrictions before exposing the Library action. Verify actual
provider privileges and disposable World deletion independently. Disable
further dispatch by restoring the flag to 0 and restarting. Preserve all
pending journals and recover their original decisions before re-enabling.
