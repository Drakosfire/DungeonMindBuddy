# Read per-request recovery backups

ACTIVE under the operator's recovery-through-production objective and the
mixed-version counterexample on #5339. Branch
`codex/recovery-request-backup-reader` is stacked on main editor
[#5311](https://github.com/Drakosfire/DungeonMindBuddy/pull/5311) at
`9bc47b72ad34c8559c8503292b87c52465b85d1f`, after merged #5316, #5307, #5274 and #5282. The editor parent remains held on old-tab qualification. Merge it only after its hold clears, then rebase this slice on the actual merged main parent and repeat checks and review. A separate serving port
must follow the equivalent serving stack before any backup producer activates.

Outcome: a reader can discover and inspect exact World-scoped request envelopes
in a disjoint per-turn backup namespace, alongside existing pending, kept and
rejected recovery records. Preserve unknown or conflicting bytes, clearly show
conflicts, suppress only byte-identical duplicates already visible elsewhere,
and never automatically dispatch, create, alter or remove a backup. Inspecting
one is not evidence that a request was sent, settled or safe to retry. The
existing pending/kept/rejected paths and their authorization remain unchanged.

Exclusive expected writes: this handoff; backup key/reader and read-only
inspection in `WorldPlanAgentConversation.tsx` (a small focused storage helper
may be introduced if useful); and focused mounted tests in
`WorldAgentConversation.planPlay.integration.test.tsx`; the shared backup-key
helper and `worldConversationActivation.ts` with its focused tests, so an
orphan alone wakes the existing owner. The parent UI owners
#5311 and #5339 are serialized with this lane. No server, schema, source,
provider, existing wire or production-state changes.

Verify valid Build and Play backups, foreign World/key mismatch, malformed data,
identical and conflicting existing copies, retained/rejected coexistence,
storage read failures and no dispatch/write on load or inspection. Inspect the
exact cumulative diff and obtain independent review. No producer may write this
namespace until a compatible reader and qualified rollback/forward-recovery floor
are deployed: the exact prior image does not discover it. A separately reviewed
producer must preserve bytes before every relevant dispatch, explicitly refresh
this owner after same-document backup creation or retirement even if no pending
state changes, handle crash and retirement, and test old/new tabs. Backups alone do not serialize distinct old
and new requests or prove effects safe; qualify a separate host fence or an
actual old-client drain before relying on single-owner behavior.
