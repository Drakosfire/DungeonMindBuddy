# Seven-day guest graph retention

Guest session expiry ends access immediately. The operator job removes the guest copy
once PostgreSQL reports **168 hours since expiry**. Run hourly. The next successful
run picks up newly eligible copies and incomplete operations. Existing guest
conversation cleanup is independent. Session rows without an initialized graph
are outside this job.

The job requires a unique guest copy binding, matching Core allocation and completed
copy receipts and either the exact session-owned World or no catalog binding.
Sources, aliases, granted Worlds, hosted admissions and changed ownership block
deletion. The session row and the same World and native advisory keys as the catalog
are locked again before confirmation. Expired guest pages, play sessions, encounters
and the copy's history are included. The shared source and ordinary managed Worlds
stay in place. This policy does not enable general World removal.

## Host setup

Use a separate non-superuser login named `dmb_guest_retention` on each database
cluster, with separate random credentials and no role memberships. As the database
operator, run the corresponding [App grants](../../deploy/guest-retention/app.sql)
and [graph grants](../../deploy/guest-retention/graph.sql) in those databases.
The App grants are for schema 0295. The graph grants support Core 0053 and its
record-backed copy completion receipts. The web service uses its existing grants.
Use a private directory owned by the scheduler account, mode 0700, containing the
following files.

* Copy [run.sh](../../deploy/guest-retention/run.sh) and
  [cleanup_expired_guest_graphs.py](../../scripts/cleanup_expired_guest_graphs.py)
  from the same reviewed commit.
* Put the local immutable ID of the tested Buddy image in `image.id` and retain
  that image on the host. On hosts with automatic image pruning, retain a
  stopped container created from that image with its network disabled.
  Rehearse replacements before advancing this pin.
* Write `config.json` with mode 0600. Its two string keys are `GUEST_APP_DSN`
  and `GUEST_GRAPH_DSN`, using the private database network and the two job
  logins. Set connection and lock timeouts. Never commit this file or log either DSN.

When enabling record-backed guest creation, install the reviewed worker script and
pin its matching image before activating the web writer. The worker can verify
existing and record-backed completion receipts. Rehearse both on isolated copies.

Before changing writers, inventory interrupted allocations that were converted
while the old writer was active:

```sql
SELECT count(*) AS converted_guest_copies_awaiting_completion
FROM dungeonmind.knowledge_space_provisioning_receipts a
JOIN dungeonmind.knowledge_graph_storage g USING (space_id)
WHERE g.record_backed
  AND a.allocation_id LIKE 'native-world-copy:%'
  AND NOT EXISTS (
    SELECT 1 FROM dungeonmind.knowledge_publication_receipts p
    WHERE p.space_id = a.space_id AND p.publication_id = 'native-copy-complete'
  );
```

Reconcile any such allocations before rollout. The existing writer can resume an
unfinished guest allocation while it still has snapshot storage. Let these copies
finish before converting them and enforcing record-only registration.

Run `./run.sh` to preview. For the first batch, verify the eligible count and
cohort digest against an independent inventory. Test an active guest, an expired
copy with and without a catalog entry, and receipt recovery on an isolated restore.
Keep a protected recovery backup. Then use
`./run.sh --apply --expect COUNT --cohort DIGEST` once.
Install a crontab entry with absolute paths, for example

    17 * * * * cd /path/to/private/job && ./run.sh --apply >>retention.log 2>&1

Check the exit status and restrict log access. A nonzero result or a deferred
count requires inspection. A lock prevents overlapping runs. An individual
failure does not stop later candidates. Remove this entry to pause.

## Recovery

The exact preview and original head are journaled in the guest binding before
confirmation. App cleanup and deferred constraint checks run in a transaction.
Core verifies the head and commits its own deletion receipt. App commits only
after that receipt reads back correctly. If the response is lost, rerun the job.
It verifies the original receipt before completing App cleanup. Changed identity
or head requires investigation. Never replace a pending intent or broaden the
selection to clear a failure. Completed deletion is permanent. Existing protected
backups expire separately and any restore must reapply retention before service.
