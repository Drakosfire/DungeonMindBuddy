# Serve the per-request recovery backup reader

ACTIVE under the recovery-through-production objective. This reader-only port is
stacked serially on #5321 → #5293 → #5330 → #5332 → #5338 →
[#5339](https://github.com/Drakosfire/DungeonMindBuddy/pull/5339), pinned at
`e0b4a457cf3e1d630db57b55cceb990c27d75de0`. Merge/rebase those parents in
order, reconcile with the merged main reader #5347, and repeat exact-head
validation and independent review before delivery.

Port the read-only behavior and tests from #5347 at
`a16790dd37109a82ec6ac060e87a01a1d352956a`: discover and inspect World-scoped
backup envelopes, flag conflicts and malformed data, and wake the existing
conversation owner for an orphan. Never create, modify, remove, or dispatch a
backup. The exclusive scope is this handoff, the shared backup key, activation,
World conversation UI, and their focused tests; no server or schema changes.
The serialized UI parents own the same files.

Validate focused mounted and activation behavior, TypeScript, the exact
cumulative diff, hosted-equivalent checks, and independent review. This reader
creates no records. A later separately reviewed producer must not activate until
a compatible reader and a qualified rollback or forward-recovery floor are
deployed: the tested prior image cannot discover this namespace. Backups alone
do not serialize mixed-version tabs or establish that an uncertain effect is
safe to repeat. Follow the existing App reader-fence cutover for schema changes.
