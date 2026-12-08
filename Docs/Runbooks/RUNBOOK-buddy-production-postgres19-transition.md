# Buddy production APP-STATE: PostgreSQL 16 to 19

**Status: DRAFT. Do not execute a production cutover from this document.**
The production write-quiescence procedure, complete transfer rehearsal,
independent approvals and post-cutover recovery path still need qualification.
This draft records the required
boundary; it is not a replacement for the
[production deployment runbook](RUNBOOK-buddy-production-deployment.md).

Buddy APP-STATE and WorldGraph currently use separate databases on the same
PG16 server. Move only APP-STATE to a separate PG19 cluster. Keep the existing
server and its WorldGraph database running throughout; never mount its PG16
data directory under PG19. Do not switch Buddy back to the old APP-STATE copy
after new PG19 writes without a data-preserving recovery.

## Release prerequisites

1. Merge and qualify the benchmark, recovery-image, post-write rollback and
   local-upgrade slices. Verify local migration and durable recovery with the
   actual local authority. Record exact reviewed release, recovery image and
   database image IDs, checks, owners and rollback window.
2. Use the host-run database-change procedure in the production deployment
   runbook, and coordinate with the existing shared deployment lock. Prepare
   and rehearse the exact commands for stopping writers, checking admission,
   taking the final backup, restoring the target and switching the protected
   APP-STATE configuration. The image-only Actions command does not perform
   these database operations. A new Actions transport is not a prerequisite
   if the reviewed host-run procedure and required host access are available.
3. The reusable App-fence policy pins the source PostgreSQL image, version and
   container. Preserve its existing program and sealed packets; a PG16 policy
   cannot be treated as PG19-qualified. Qualify the PG19 backup and restore
   path used for this cutover. Before any later use of the reusable App-fence
   operator against PG19, its established owner must install and qualify a
   compatible policy; do not overwrite or bypass the fixed PG16 policy.
4. Inventory the current serving image and source, APP-STATE and WorldGraph
   endpoints, source server, APP schema, locale/encoding, extensions, roles,
   credentials, grants, database ACLs, active sessions and all writers. Verify
   capacity for both clusters, archives, restore witnesses and rollback. Confirm
   the protected release record names the operator, maintenance window,
   expected identities, transport, fence, recovery owner and rollback window.
5. Prepare a PG19 backup and isolated restore witness for after the switch.
   The operator selected a private directory on the cloud server for the
   temporary cutover archive; a new recurring backup schedule is not a
   prerequisite for this cutover. Existing archives remain subject to their
   owning retention and deletion process.

## Provision the side-by-side service

The reviewed service definition is
[`compose.app-state-pg19.yaml`](../../deploy/production/compose.app-state-pg19.yaml).
It uses a pinned PG19 image, a separate external volume, a file-mounted
administrator secret and an existing approved Buddy database network; it
publishes no host port. The startup healthcheck tests PostgreSQL readiness,
not application authentication or data parity. Confirm the configured locale,
server settings and image identity against the source and rehearsal. The
PG19 `max_locks_per_transaction` value is deliberately 128; revalidate it
against the observed PG16 value and representative lock needs.

Use the separate Compose project `buddy-app-state-pg19` for every operation,
including `config`, `up`, and `down`: explicitly pass
`docker compose -p buddy-app-state-pg19 -f deploy/production/compose.app-state-pg19.yaml`.
Do not combine this file with the Buddy application project or use
`--remove-orphans` on either project during this transition. Before changing
either service, inspect the existing containers' Compose project labels and
confirm that the PG19 service and Buddy application are in distinct projects.

Before starting it, independently inspect the selected volume, container and
network names. Refuse an existing resource unless its ownership and intended
contents have been established; `docker volume create` can return an existing
volume. Provision the external volume with an attempt-specific ownership label
and verify that label before mounting. Use a private, root-controlled secret
file readable by the container's initial root entrypoint. Do not print or put
credentials in command arguments, logs, source control or release metadata.
Verify the network membership, port exposure, volume mount, image digest,
running major version, locale and administrator authentication. Startup alone
does not create the application roles or migrate data.

Rehearse this exact configuration and the following transfer on isolated
production-sized data before allowing the real cutover. The production source
continues serving until the separately qualified write fence is established.

## Fenced transfer and acceptance

1. Under the reviewed host procedure and shared lock, drain Buddy and fence
   every APP-STATE writer and privileged schema change for the full transfer.
   Account for runtime, migrator and administrator access and supervise the
   fence; do not assume stopping one container excludes all writers. Preserve
   WorldGraph availability. Abort if source identity, fence or supervision
   changes.
2. Take a fresh, snapshot-bound PG16 APP-STATE backup using the reviewed
   source-matched recovery tool and protected administrative connection.
   Check the archive digest and source fingerprint after the dump. Keep the
   archive and sidecars private and durable, and capture the applicable role,
   ownership and permissions manifest consistently with the backup. Retain the
   pre-cutover PG16 authority and temporary backup until the checks described
   under Recovery and cleanup have passed.
3. Provision the captured application roles and a new, empty APP-STATE
   database on PG19 with the correct owner, database ACL, encoding and locale.
   Use protected credential material and verify real runtime and migrator
   authentication without exposing secrets. Restore the archive with ownership
   and object ACLs preserved; the authority tool's ordinary `restore` uses
   `--no-owner --no-privileges` and alone is insufficient for this step.
   Database ACLs and role definitions must be recreated separately. Refuse an
   unexpected target identity or a populated database.
4. Require matching snapshot fingerprint, expected schema head, extensions,
   object ownership and applicable raw and effective privileges. Account for
   PG19's owner `MAINTAIN` privilege in comparisons; never discard other ACL
   differences. Check relevant settings, run `ANALYZE`, and validate the
   restricted runtime role's allowed and denied operations. Confirm the source
   is still quiescent and WorldGraph remains on its original server.
5. Through the reviewed host procedure, change only Buddy's protected
   APP-STATE connection to the verified PG19 authority, preserving its
   WorldGraph connection and all other release configuration. Verify the
   selected serving image and schema compatibility, PG19 version and volume,
   health and signed-in World/Plan/Play workflow. Take a PG19 backup and restore
   it to a separate empty target; require fingerprint and product-state parity.
   Record the backup, restore witness and recovery procedure.

## Recovery and cleanup

Before PG19 accepts writes, a verified switch back to the preserved PG16
APP-STATE authority and compatible application revision can recover service.
After PG19 writes, first quiesce the new authority and use the reviewed
post-write recovery procedure to a new PG16 target, with fingerprint, role,
privilege and workflow parity. If that reverse path cannot be proved, retain
PG19 and use the approved forward repair. A stale PG16 copy must not receive
traffic. Preserve the prior authority, release-fence policies and recovery
evidence as needed for the verified recovery path. The operator may remove the
temporary cutover archive after the cutover is proven, including the signed-in
workflow and post-cutover backup/restore witness. This authorization does not
cover unrelated existing archives, which follow their owning retention process.
