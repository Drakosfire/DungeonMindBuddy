# Opening new Worlds on record storage

`DMB_NEW_WORLD_GRAPH_STORAGE` selects how Buddy creates a missing graph when
opening an empty World, saving the first source or confirming the first
signed World import. It accepts `snapshots` (the transition default) and
`records`. Unknown values stop creation. Core's stored choice governs every
subsequent open, even if the catalog write was interrupted or the setting
has changed. The setting does not convert existing Worlds.

## Before activation

Use an isolated, owner-preserving restore. Install the matching Buddy,
WorldKeeper and Core pins and migrate the Core copy through
`0052_record_genesis`. Migration 0052 adds no grants. Keep registration
updates and deletion privileges separate from the ordinary graph writer.

### Check the serving writer

Creating an empty World can succeed even when confirming the first person
will fail. Connect to the restored Core database as the intended Buddy
graph writer. This read-only query lists missing table privileges for
registration reads, record inserts, publication results and Undo.

```sql
SELECT relation_name, privilege
FROM (VALUES
    ('dungeonmind.knowledge_graph_storage', 'SELECT'),
    ('dungeonmind.knowledge_record_versions', 'SELECT'),
    ('dungeonmind.knowledge_record_versions', 'INSERT'),
    ('dungeonmind.knowledge_prospective_publication_results', 'SELECT'),
    ('dungeonmind.knowledge_prospective_publication_results', 'INSERT'),
    ('dungeonmind.knowledge_native_source_withdrawals', 'SELECT'),
    ('dungeonmind.knowledge_native_source_withdrawals', 'INSERT')
) AS required(relation_name, privilege)
WHERE NOT has_table_privilege(current_user, relation_name, privilege);
```

Review any rows with the database owner. An empty result covers only these
table grants. Verify normal source, head, revision and receipt access by
adding a person, connecting them to an existing location and undoing the
connection. Use the serving role throughout. Verify that repeating each
confirmation leaves the head unchanged and repeating Undo leaves the
withdrawal epoch unchanged.

If confirmation returns an unverified outcome, retain the operation ID.
The evidence may already be saved. After correcting access, look up that
operation under the same owner and World binding. Reuse a committed result.
In the managed graph editor, use **Check status**. If the server verifies
that the saved review matches the draft and offers **Retry save**, that
button confirms the same operation. A status check alone cannot dispatch
the confirmation. An unknown status does not establish that publication
failed. Keep the draft and check again. Never replace an unresolved
operation with a fresh one.

### Verify first publication

In the isolated application, set the option to `records`, open an empty
World as its owner, save a page, reopen and verify the citation. Retry
the original request after a simulated interruption. Verify one genesis
event, the same initialization ID, and a single new record publication.
Confirm the application refuses an unauthorized open.

Also create a World by uploading a PDF, then review and confirm an event.
For a separate World, confirm the original signed first-World import with
both a new and a previously admitted document. The initial source stages
store the original receipt format on records until the reviewed publication.
After activation verify a new page save, then retry the original import.
The original receipt must match and the page must remain at the head.

## Check the deployment package

Render the selected Compose configuration before rollout. Inspect only
`services.buddy.environment.DMB_NEW_WORLD_GRAPH_STORAGE` and keep the
complete configuration private. The example resolves an unset option to
`snapshots`. Check that the installed host configuration passes the option
through and that the candidate process sees the approved value. Verify
the parent revision and original signed receipt after retrying an interrupted
import. A profile change should preserve the graph and all record intervals.

Keep the existing [World removal hold](RUNBOOK-worldgraph-restore-rehearsal.md#hosted-registration-release-held).
On a disposable restore, also run the record case of
`test_restricted_world_deletion_recovers_ack` with the isolated purge role.
In addition to the snapshot privileges, the rehearsal uses SELECT on
`dungeonmind.knowledge_graph_storage`, SELECT, DELETE and column UPDATE
on `space_id` for `dungeonmind.knowledge_record_versions`, and EXECUTE on
`dungeonmind.release_record_world(text)`. Only the separate purge role needs
that release function. The test checks effective permissions under SET ROLE.
Verify actual service logins independently before enabling removal.

## Recovery

Stop new creation before rolling back the migration or changing hosts.
Changing the setting to `snapshots` only affects future registrations.
Keep record-capable readers and writers for any World already registered.
When Core has committed but the catalog is pending, retry the same managed
World. Do not create a replacement, move its head or edit storage flags.
Use the Core history runbook for owner-controlled conversion and recovery.
Live migration, deployment and activation require separate approval.
