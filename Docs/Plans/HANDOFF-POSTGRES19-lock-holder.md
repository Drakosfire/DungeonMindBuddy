# PostgreSQL 19 cutover lock-holder component

**Status: draft component, not an operational cutover or complete write fence.**
The root-owned Actions transport, full cutover operator, admission controller,
process watchdog, recovery journal, privileged-DDL controls and deployment
packet remain separate dependencies. Do not use this component on a live
authority until those pieces are integrated, independently reviewed and
rehearsed together.

`lock_holder.py` expects a trusted caller to have closed ordinary admission
with the original setting durably recorded, stopped writers and established
exclusive administrator control. It verifies the specific database OID,
cluster system identifier, exact server version, database name, administrator
role and zero connection limit. It refuses prepared transactions, enabled
subscriptions, logical slots, unexpected database sessions and background
backends. It holds SHARE locks on the observed regular/partitioned tables and
transactional locks on sequences, and exports its repeatable-read snapshot.
Foreign tables and materialized views are refused pending separate qualification.

Each check verifies the holder backend, exact relation locks, admission,
sessions and the table/sequence catalog through a second autocommit connection
with a fresh snapshot. At most one explicitly named backup connection from
the same administrator is admitted. A check failure or stalled holder must
cause the caller's independent watchdog to stop and verify closure of all
dependent backup/restore work. Closing the holder releases its locks but does
not reopen ordinary admission.

These observations cannot prevent a privileged administrator or background
worker from changing an untracked object between checks. They do not cover
all functions, ACLs, role settings or database object kinds. The caller must
enforce the administrator/DDL exclusivity assumption and compare the complete
applicable catalog and permissions manifest separately. A live server can lose
its holder or network without a timely exception; the future supervisor must
enforce bounded heartbeats, fail closed and retain a durable recovery journal.

The opt-in `scripts/verify_pg19_lock_holder.sh` creates only uniquely labeled,
isolated PG16 and PG19 Docker resources and synthetic data. It requires an
exact local recovery image ID and explicitly refuses to run without the
disposable-test opt-in. In the December 7 rehearsal, each engine refused open
admission, wrong identity, existing sessions, prepared transactions, multiple
backup sessions and materialized views. It exported a snapshot used by a real
PG19 `pg_dump`; verified table and sequence write locks and loss of those locks;
detected an unexpected administrator and a newly created table through the
fresh observer; detected termination of the holder backend; and kept ordinary
admission closed until explicit test cleanup. Both test runs removed their
labeled containers, network and volumes. This is synthetic component evidence,
not a production-data or full cutover rehearsal.
