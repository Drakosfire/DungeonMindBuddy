# Serve the per-request recovery backup reader

ACTIVE under the recovery-through-production objective. This reader-only port is
stacked on [#5339](https://github.com/Drakosfire/DungeonMindBuddy/pull/5339),
pinned at `ec096b2f4635d03e5d023e7b684fecd7b393b746`. Its merged serving
ancestors include #5338, #5332 and #5330; their schema changes are not deployed.
The editor parent remains held on old-tab qualification. Reconcile with the main
reader #5347 after it merges and repeat exact-head validation and independent
review before delivery; this reader does not clear the parent hold.

Port the read-only behavior and tests from #5347 at
`384c4901c327b72c606dd7a23b8c79b308aaa190`: discover and inspect World-scoped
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
