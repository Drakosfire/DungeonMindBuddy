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
`0052_record_genesis`. Check the application role against the ordinary
record reader and writer requirements. In particular, initialization needs
SELECT on `dungeonmind.knowledge_graph_storage` and
`dungeonmind.knowledge_record_versions` in addition to normal publication
and receipt access. Migration 0052 adds no grants. Keep permission to
update registrations with maintenance.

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

## Recovery

Stop new creation before rolling back the migration or changing hosts.
Changing the setting to `snapshots` only affects future empty creation.
Keep record-capable readers and writers for any World already registered.
When Core has committed but the catalog is pending, retry the same managed
World. Do not create a replacement, move its head or edit storage flags.
Use the Core history runbook for owner-controlled conversion and recovery.
Live migration, deployment and activation require separate approval.
