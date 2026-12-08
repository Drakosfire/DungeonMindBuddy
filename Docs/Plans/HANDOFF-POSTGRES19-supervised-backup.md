# PostgreSQL cutover supervised backup component

**Status: draft component; not an operational cutover or complete fence.**
This builds on the bounded lock holder in #6284. A separate root-owned cutover
operator must still close and journal ordinary admission, establish exclusive
administrator/DDL control, supervise all subsequent transfer and switch work,
restore owners and grants, verify live behavior, and recover safely from loss.
The established production operator must install reviewed, hash-pinned code;
the Actions transport alone does not provide this integration.

`SupervisedBackup` starts a private holder worker using a DSN passed over stdin.
The worker locks the source, exports a snapshot and fingerprints it in the
same transaction. During a single, non-parallel `pg_dump`, the parent requires
nonce-bound lock/observer checks and observes the named backup connection on
the fenced source. A lost, stalled or mismatched holder cancels and reaps the
dump; incomplete output is not published. On Linux, the dump child also uses a
parent-death signal so it is killed if its supervisor dies. The holder worker
also binds itself to supervisor death before acquiring locks or computing its
initial fingerprint. It rejects ambiguous multi-host DSNs,
DSN options not yet qualified, unsuitable client versions and existing output
paths. Passwords do not appear in argv; bounded client diagnostics are
redacted. Successful dump, checksum and fingerprint files are private and are
published only after final holder checks. A private `.accepted.json` marker is
published last after the archive entries are synced and the final holder check
passes; consumers must reject archives without a matching marker. A crash may
leave unaccepted destination files, which must be treated as incomplete.

An abrupt supervisor or host death can leave an unpublished private staging
directory; the full operator must inspect and clean only its own leftovers.
The holder remains open after backup. This component does **not** run a
background watchdog while the caller performs other work; the future
operator must continuously supervise it and every later dependent process.
The backup files must remain in a private directory and must not be consumed
until the full operator accepts them. The holder's fresh observer covers the
relation and session checks described in #6284, not every catalog or ACL
category, and cannot alone exclude privileged DDL between observations. Source
admission is not automatically reopened on failure. Package and pin all
worker and holder source bytes together with the root-owned operator.
Enabled event triggers and large objects are refused, because sequence locking
can invoke DDL triggers and large objects are outside the table-lock coverage.

The opt-in `scripts/verify_pg19_supervised_backup.sh` creates uniquely labeled
isolated PG16 and PG19 databases with synthetic Buddy schemas and data. In the
December 7 rehearsal, each engine produced a snapshot-bound backup that
restored to PG19 with matching fingerprint and a readable synthetic Plan.
Existing output and unsupported helper processes were refused. Killing or
freezing the holder cancelled a live dump without publishing it; killing the
supervisor also closed its active dump and holder connections. Ordinary
admission remained closed. A fake successful dump without a source session was
refused, ambiguous source DSNs were refused, and simulated holder/client errors
retained diagnostics without the synthetic password. Files were 0600, and
test-labeled containers, networks and volumes were removed. This is synthetic
component evidence, not a production-sized rehearsal or a complete cutover.

Three initial rehearsals using a production-sized isolated PG19 copy stopped
without publishing a backup. The third identified an autovacuum worker as the
unexpected backend. The current guard deliberately rejects it; ordinary
maintenance can therefore prevent the backup from starting or cancel it.
The isolated resources were removed and production was not changed. Handling
that worker without weakening the source fence remains unqualified; do not
disable autovacuum on the shared production cluster to work around it.

An additional production-sized rehearsal used the deployed PG16 image and a
PG19 target, with autovacuum disabled only in its disposable containers. The
starting fingerprint matched the source-bound archive; the supervised backup
and restore matched the fingerprint and a synthetic Plan was readable. Backup
took 32.620 seconds and restore took 24.817 seconds in that run. Killing the
holder during a second dump stopped the dump, published no interrupted backup,
and left ordinary admission closed. The archive checksum passed, task-labeled
resources were removed, and the live database and Buddy containers remained
running. This result does not qualify the guard for a live database with
autovacuum enabled or establish the complete cutover and rollback process.
