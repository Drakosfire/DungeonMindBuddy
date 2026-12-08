# Buddy local APP-STATE: PostgreSQL 16 to 19

**Status: DRAFT.** A separate candidate may be prepared from a private backup
while review is pending; it must not receive Buddy traffic and is not yet the
authority. Do not switch the local service until the qualification,
recovery-image and post-write rollback changes have merged, this procedure has
been independently reviewed, and the selected source, tools and target have
passed rehearsal. Build the final candidate from a fresh quiesced backup.
This procedure moves only Buddy APP-STATE. DungeonMind's dev and durable World
PostgreSQL services are separate; do not stop, alter or use their volumes.

On December 7, a private snapshot-bound source backup was restored into the
separate PG19 candidate and migrated to `20261205_0227`. Its migrated
fingerprint matched the previously rehearsed result. A PG19 backup of that
candidate restored into a disposable PG19 witness with matching fingerprint.
Buddy's local HTTP routes listed and opened an existing Plan from the
candidate, and its fingerprint did not change during those reads. This was an
in-process route check, not a rendered workflow or post-switch verification.
The candidate is stopped with its data in the labeled external volume; the
PG16 source remains running. Its ownership receipt and private backups are in
`out/pg19-local-final-preparation.FXqc0wiM`. This candidate was captured before
the write fence and must not be activated. The authority fingerprint omits some
mutable tables, so a matching fingerprint does not prove the source is unchanged.
Create a fresh final candidate from the quiesced source; do not reuse this volume.

The PG19 Compose definition requires `DMB_APP_STATE_PG19_VOLUME` to name the
verified external PG19 volume. An unset variable or missing volume causes
startup to fail; an empty volume is not an upgraded authority. Do not persist
this opt-in in `.env`. Never mount the previous PG16
`dungeonbuddy_app_state_data` volume under PG19. Retain that volume and the
verified backups until the rollback window closes.

## Before the maintenance window

1. Confirm local Docker and Docker Compose work, all agents and other writers
   are coordinated, and the application can be stopped. Check free disk space
   for two databases, both pre- and post-migration backups and a restore witness.
   Record the source container ID and image digest, database identity, port,
   schema revision, encoding, locale, extensions, roles, ownership, grants and
   active connections. Verify `dungeonbuddy-app-state` is the intended PG16
   APP-STATE server on loopback 54331, and record its actual Compose project
   labels; it may have been started directly without Compose.
2. Identify the reviewed recovery tool whose application schema head matches
   the source and confirm it can create a snapshot-bound backup with PG16
   clients. Identify the reviewed PG19 recovery image for the eventual migrated
   authority. Never substitute a current-schema fingerprint tool for an older
   source if it cannot inspect that source correctly.
3. Choose protected, fresh backup paths on durable storage; record the expected
   database identity and backup digests outside the dump directory. Confirm the
   pinned PG19 image is available and loopback port 54332 is unused. Verify the
   final candidate volume and container names are unused. If either exists,
   stop and establish ownership; do not reuse or remove an unknown resource.
   Capture and restore a source backup to an isolated target before the window.
4. Rehearse the exact application-schema migration from the observed source
   revision to the selected current head on an isolated restored PG19 copy.
   Record a pre-migration backup, post-migration fingerprint and compatibility
   with the chosen application version. The schema migration is an explicit
   operation, separate from the engine switch.

## Prepare the side-by-side target

1. Stop Buddy and all APP-STATE writers. Confirm no remaining writers can
   change the source; leave the PG16 database available for the read-only
   backup. Take a **fresh** source-matched snapshot-bound backup and checksum
   it. Compare its fingerprint with the quiesced source after the backup; stop
   if the source changed. Preserve the dump and sidecars separately from both
   database volumes.
2. Create a new, uniquely named and labeled external PG19 volume after
   confirming it does not exist. Record its exact name and ownership receipt.
   Check its label before mounting it; `docker volume create` can return an
   existing volume. The pre-fence prepared volume is not the final target.
   Start the PG19 candidate container on loopback
   54332 with that volume mounted at `/var/lib/postgresql`, the pinned image,
   and the source's database name, roles, encoding and locale. Use protected
   credentials; do not place passwords in shell history or repository files.
   Verify its container ID, volume, server major, authenticated connection and
   locale. Do not reuse the source port or volume.
3. Restore the verified fresh PG16 backup into the empty candidate using the
   source-matched recovery tool and an independently qualified client path.
   Require matching fingerprint and schema head.
   Recreate and compare required roles, ownership, database ACL and object
   grants; the authority restore deliberately omits owner and privilege
   commands. Verify actual runtime authentication, expected allowed and denied
   actions, extensions and locale.
4. Back up the candidate before applying any application-schema migration,
   then apply the separately rehearsed migration explicitly with the selected
   Buddy code and candidate DSN. Check the expected migration head and
   product reads and writes. Verify a PG19 recovery backup and its checksum
   and fingerprint by restoring it to a second empty disposable PG19 target;
   require fingerprint and product-state parity. Keep its data separate from
   the real authority.

## Switch and verify

1. Keep writers stopped. Verify the candidate's final fingerprint and target
   volume identity. Stop the temporary candidate so its volume is detached.
   Preserve the original PG16 container and volume. If the old container is
   not owned by the current Compose project, stop it and rename it to a
   checked, unused retention name before starting Compose; Compose cannot
   adopt an unrelated container with the same name. Do not remove that container
   or volume. Record its ID and original name for recovery.
2. After verifying the final volume name against the recorded ownership receipt,
   export `DMB_APP_STATE_PG19_VOLUME` with that exact name in the operator's
   shell. Confirm `docker compose -f compose.postgres.app-state.yml config` selects
   the pinned PG19 image, external PG19 volume and loopback port 54331. Start
   it with `docker compose -f compose.postgres.app-state.yml up -d --wait`.
   If this fails, keep writers stopped and restore the old container name and
   connection only after verifying the intended PG16 identity and port.
3. Verify the running image digest, PG19 server version, mounted volume,
   authenticated Buddy connection and expected fingerprint. Run the actual
   local Buddy workflow, including a persisted change and reopen, and confirm
   the current PG19 backup can be restored to a separate target. Record the
   outcome and actual paths without exposing credentials or private content.

Before any PG19 writes, rollback can return to the verified preserved PG16
authority with its compatible application revision. Once PG19 accepts writes,
that PG16 authority is stale: use the independently reviewed post-write recovery
procedure and prove parity, or retain PG19 and apply the approved forward
repair. Never point Buddy at a stale PG16 copy as a shortcut.
