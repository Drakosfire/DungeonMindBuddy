# Buddy APP-STATE PG19 to PG16 post-write rollback

**Status: DRAFT.** Do not use this as an approved production recovery path until
the exact procedure, client image, target topology, role and permission checks,
and live release record have passed review and an isolated rehearsal. This
procedure does not upgrade or stop WorldGraph's PG16 server.

After Buddy has written to PG19, the old PG16 APP-STATE database is stale.
Pointing the application back to it loses those writes. Keep traffic and all
APP-STATE writers stopped through recovery. If any check below fails, keep the
PG19 authority and its backup intact and pursue the approved forward recovery;
do not switch to an unverified PG16 target.

## Prepare

1. Record the approved maintenance window, operator, exact serving and rollback
   application images, source and target server identities, APP-STATE database
   names, schema heads, locale/encoding, extensions, credentials and service
   references in the protected release record. Credentials stay in their
   protected stores. Confirm WorldGraph is a different database authority and
   exclude its connections and storage.
2. Stop the Buddy API and workers and any other APP-STATE writers. Confirm
   quiescence at PG19, accounting for existing sessions and background jobs.
   Do not assume that stopping the API alone closes all writers.
3. Create a fresh, private backup directory owned by the operator with mode
   0700 and enough free space for the custom archive plus two full SQL copies
   during conversion. Use the reviewed PG19 recovery image and the protected
   administrator connection to run its `backup` command into a fresh path.
   Verify the archive checksum and snapshot-bound fingerprint sidecars, and
   check the source against that fingerprint after the backup. Keep writers
   stopped. Record the archive digest separately in the release record.
4. Provision a **new, empty** PG16 APP-STATE database on the approved target;
   never restore over the former authority or the WorldGraph database. Match
   encoding, locale, required extensions, roles, role attributes, memberships,
   object owners and database-level privileges to the captured source. Role
   credentials must come from the protected credential store. Database ACLs and
   role definitions are not restored by rendering an archive into a pre-created
   database; capture and apply their reviewed equivalents separately. Verify the
   target connection and absence of application schemas before proceeding.

## Prepare and apply the SQL

Use the exact reviewed converter and PostgreSQL 19 `pg_restore` client. For
example, with `pg_restore` on PATH inside a controlled recovery environment,
the directory mounted at `/recovery` and the expected digest read from the
independently checked release record:

```sh
umask 077
python3 scripts/prepare_pg19_rollback_sql.py \
  --archive /recovery/post-write.dump \
  --expect-sha256 "$APPROVED_POST_WRITE_SHA256" \
  --output /recovery/pg16-restore.sql \
  --timeout-seconds 600
```

The output directory must be owned by the executing user and inaccessible to
group and others. The converter renders the verified archive with PG19
`pg_restore`, removes the unique early `transaction_timeout` setting that PG16
does not recognize, and publishes a 0600 SQL file only if these checks succeed.
It prints the SQL SHA-256; record and verify that digest before use. It does not
establish that all remaining PG19 SQL or data is valid on PG16. It preserves
archive ownership and grant commands. The recovery image may need the reviewed
script mounted read-only and an operator-owned private output mount; its normal
entrypoint is the authority CLI, not this converter. An abrupt process or host
termination can leave private `.pg19-raw-*` or `.pg16-sql-*` files in this
directory. Inspect and remove only this attempt's verified leftovers before a
retry, using a fresh output filename; do not discard the original backup.

Check the target identity again, then apply only to that new empty database
using a protected PostgreSQL service definition and credentials, for example:

```sh
psql 'service=buddy-pg16-rollback-target' -X -v ON_ERROR_STOP=1 \
  --single-transaction --file=/recovery/pg16-restore.sql
```

The service name is a placeholder: verify its host, database and role in the
release record before the command. The SQL and service definition must be
available in the execution environment. A failure or interruption invalidates
the target until inspected; use a newly provisioned empty target for any retry.
Never remove a shared database or volume as a retry shortcut.

## Acceptance before switching

- Compare the PG16 target with the protected PG19 backup fingerprint using the
  matching reviewed authority tool; require READY, not merely an observed
  schema head. Check the source remains quiescent and still matches.
- Compare source and target role attributes, memberships, database ACL,
  schema/relation/column/function owners and ACLs, effective privileges,
  extension and locale metadata, and other applicable object categories.
  Account explicitly for PG19-only owner `MAINTAIN` privileges. Validate
  actual runtime authentication and both expected allowed and denied actions.
- Verify the previously serving application version can use the recovered
  schema and data. Switch only the protected APP-STATE connection configuration
  to the verified target, then start the compatible app and perform the
  required signed-in workflow. Keep WorldGraph on its own connection.
- Retain the PG19 authority, original PG16 authority, verified backup and
  evidence through the agreed rollback window. Confirm a current backup and
  isolated restore on the active target before removing temporary copies.

The tested snapshot and listed permissions are bounded evidence. PostgreSQL
does not promise that a newer server's dump will load into an older server;
future PG19-only features may prevent this rollback. See the official
[pg_dump documentation](https://www.postgresql.org/docs/19/app-pgdump.html) and
[pg_restore documentation](https://www.postgresql.org/docs/19/app-pgrestore.html).

## Rehearsal evidence and limits

On December 7, an isolated cloud copy of the production snapshot received one
synthetic Plan write through the restricted runtime role. An earlier converter
candidate refused a wrong archive digest, then prepared a PG16 SQL restore from
the PG19 archive. A fresh PG16 target restored it transactionally, matched the
post-write authority fingerprint, and read the Plan as the runtime role. The
converter's client-version check was then tightened; source SHA-256
`395d25ddeea9969b2e43f873c5d84a3d60efa280381ac296e6253ad3eab15989`
prepared new SQL from the same checked archive. A second fresh pair restored
that archive and SQL after verifying both checksums.
All 16 checked raw and effective owner/privilege categories matched after
comparison-only normalization of 88 PG19 owner `MAINTAIN` additions. The source
catalog was stable across those observations. The isolated containers, networks
and volumes were checked absent; private dumps, SQL and logs remain under the
temporary cutover backup root until the rollback window closes.

The first converter attempt refused the incorrect checksum but failed because
the real `pg_restore` invocation omitted `--file=-`. The diagnostic was
improved and the argument corrected before the successful rehearsal. These runs used synthetic trust-authenticated credentials,
explicitly recreated roles and database ACLs, and a limited set of catalog and
fingerprint domains. They do not prove the live authentication, the full
operator procedure, later PG19-only constructs, all privilege categories, or
the duration and success of an actual cutover. Independent approval and a
rehearsal of the selected deployment procedure remain required.
