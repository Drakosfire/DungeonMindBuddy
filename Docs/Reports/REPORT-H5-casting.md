# H5 — Casting from the pinned Combat sheet

## What the player sees

Open a saved standard encounter. Use the document icon on a player row,
choose **Cast** beside a supported spell, or **Resume** for an interrupted attack.
The spell name independently opens its description. Sleep and Summon Fey
open their setup inline. Opening setup does not commit a cast. Confirm a selected
feature only if it applies. Assign attacks in order with + and −. Use
Modifiers & defenses for situational rolls or an adjudicated damage
interaction. Enter individual die faces. A miss skips damage. An
interrupted cast resumes from the same entry in the same browser tab.
Cancel discards the transcript. Undo cast appears in the turn rail until
the next encounter edit. Cantrips do not consume a slot.

## What each layer owns

- [Goal](https://github.com/Drakosfire/DungeonOverMind/pull/259).
  [Rules Ingestion](https://github.com/Drakosfire/RulesIngestion/pull/130)
  releases two source anchors from the reviewed H4 control. Copy the
  exported catalog identically into the UI and server. The six unchanged
  artifacts include evidence fingerprints and locators. PHB pages identify
  occurrences. The explicit SRD choice authorizes this casting only.
- [RulesEngine](https://github.com/Drakosfire/RulesEngine/pull/17)
  loads once per process over a serialized private pipe. No agent, search
  or ingestion runs during play. The trusted server sends the current
  snapshot and complete answers every time. Only the next question or
  the completed outcome leaves the evaluator.
- [Binding](https://github.com/Drakosfire/DungeonMindBuddy/pull/8492)
  checks the managed World, private accepted reading, exact occurrence,
  grant, printed hit bonus and scaled dice. A printed flat modifier cannot
  prove feature selection. The session remembers a GM selection on the
  pinned occurrence. Change feature reopens that decision.
- [Application](https://github.com/Drakosfire/DungeonMindBuddy/pull/8494)
  binds replies to revision and prior answers. One compare-and-swap saves
  HP, temporary HP, end ticks, dependent effects, summon review and the
  latest receipt. Replaying the exact final request recovers that save.
  A changed transcript or stale revision cannot reapply it. Undo restores
  affected fields and the previous effect history at a new revision.
- [Interaction](https://github.com/Drakosfire/DungeonMindBuddy/pull/8497)
  uses the same component for both scaling axes. Test the full tracker.
  A sheet-only test missed the defeat-only placement of undo and an
  unnecessary turn-resolution dialog.

## Evidence and limits

The two-target fixture showed distinct order and counts on desktop and
at 375 px. Narrow roll controls fit without horizontal scrolling. Both
spell journeys resumed after remount. Focused tests include loss of
Bless before the second attack, temporary state, duplicate and changed
submissions, older effects without recorded start ticks, linked summons
at zero, access recheck failure, CAS loss and undo. H4 reproduced its
33 case digest with 10 rejected transcripts.

In 100 warmed synthetic final-answer evaluations per spell, median local
binding and worker time was 0.50 ms for two beams and 0.44 ms for a single
two-die hit. P95 was 0.66 and 0.58 ms. This excludes HTTP, database,
authorization, initial worker startup and rendering.

The GM adjudicates eligibility, order, situational flags, unrecorded
defenses, scope and concentration bonuses. Recognized contributions
are Bless and Bane. Choose no modifier only when the effect contributes
none. Unrelated effects remain untouched. Other interacting rules, staged
damage triggers, unresolved conditions, missing facts, repeat hits after
zero, manual profiles and scene runs stay manual. Existing slot-based
Sleep and summon actions remain separate. This slice cannot infer all
character grants, validate spatial legality or run arbitrary spell text.

## Release and recovery

The serving branch lacked the three offline snapshot adapters. Port them
with their tests before enabling casts. The first image (#8496) rejects
both commit and undo while reading the new optional receipt. After the
first cast, use that compatible reader or a later compatible build for
recovery. Earlier readers reject the extra field. No database migration.

[Reader deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51206207461)
activated `335c7d4ec974cc801efe0455572c403f5b19d99a` on attempt four.
The first three attempts stopped at registry push with an unknown blob.
Check that activation was skipped before retrying a publish. Preserve the
reader image ID `sha256:79f5749159ecdd9137d5b0374c3dc02a0aad619d9ab1a01c6b312a7449b58545`.
[Serving change](https://github.com/Drakosfire/DungeonMindBuddy/pull/8499)
enables writes and the spellbook controls together.

The [first UI activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51212762186)
at `78ec81af147` passed readiness after twelve failed registry pushes across
two runs. The signed-in test caught a real gap. The spell expanded and the
cast button appeared, then the client refused the request. A mocked
transport never exercised the production route list. The server also
needed both the Combat and private Players scopes for this single endpoint.
[Main fix](https://github.com/Drakosfire/DungeonMindBuddy/pull/8513)
and [serving port](https://github.com/Drakosfire/DungeonMindBuddy/pull/8515)
add that exact POST. Keep a hosted transport test, production registration
assertion and owner, origin and duplicate-selector tests with every new
action. Check the actual decision while signed in. A visible button and a
green health check cannot establish that an action works.

## Signed-in verification

[Hosted deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51217452400)
activated `729d6fbc9abcdd178a0e4b81b4c9500eb5626564`.
Liveness and readiness returned 200. Signed-out user and encounter requests
returned 401. Both public SPA entry points resolved the new asset.

In a disposable saved encounter, both actions came from the same accepted
sheet against AC 15 and 30 HP. No slots were spent.

- Eldritch Blast asked for the feature ruling. The GM selected Agonizing
  Blast for this test only. Both beams targeted the same creature. A 12
  plus 7 hit, then 3 plus 4 gave 7 damage. Reloading before beam two
  showed unchanged HP and revision. Resume asked for beam two. A natural
  1 skipped damage. One revision recorded one hit and 23 HP. Both HP and
  Undo cast survived reload. Undo restored 30 HP.
- Fire Bolt requested one attack at +7, then two d10 faces on a hit.
  Faces 3 and 5 yielded 22 HP with no inherited invocation bonus. Undo
  restored 30 HP. Each cast and each undo advanced the revision once.

[Publisher recovery](https://github.com/Drakosfire/DungeonMindBuddy/pull/8517)
merged separately after this dispatch. It retries the same checked local
image only for an exact unknown blob error. Release tests exercised the
retry with a stub. The live dispatch used the previous publisher.

## H5.4–H5.6 · Paid attacks

[Goal](https://github.com/Drakosfire/DungeonOverMind/pull/263) ·
[Catalog](https://github.com/Drakosfire/RulesIngestion/pull/132) ·
[Reader](https://github.com/Drakosfire/DungeonMindBuddy/pull/8523) ·
[Transaction](https://github.com/Drakosfire/DungeonMindBuddy/pull/8526) ·
[Spellbook](https://github.com/Drakosfire/DungeonMindBuddy/pull/8527)

### What to reuse

The reviewed attack program already asks for a slot, derives ray count
and proposes a single payment. Keep the six engine artifacts unchanged.
The accepted occurrence supplies the casting grant. A Warlock feature
in the program is conditional and does not establish a Wizard's ability.
Use the reviewed Wizard profile and verify the sheet's Intelligence,
proficiency, hit bonus, damage, source and grant. This release matches
the exact source field `SRD 5.2.1 159`. The pinned index has no verified
PHB title anchor for this spell. Keep unsupported occurrences manual.

Use a saved standard encounter. A single-class Wizard's attack line must
show a matching attack bonus and 2d6 Fire. Printed tier headers on the
spell page supply capacity. The initial balance is unknown. Find the spell
and choose Cast. Check through the last available slot per tier or choose
None left. Save counts, then reopen to cast. Long rest fills the controls
for both supported pools. Save counts confirms the correction. No automatic
rest, manual-spend inference or sheet rewrite occurs.

Reuse the shared latest-balance query under the Players lock. Read each
pool across standard encounters by World, native World, character and tier.
Treat the encounter-local copy as history. Pin the balance sequence as well
as the count. Another encounter can spend and refund to exactly the same
number while invalidating an old decision. Include the sequence in the
worker input and revalidate before committing. Reject a stale refund in
full. A successful refund advances the sequence instead of rewinding it.

The supported turn model is one ordinary turn per actor per round. Hold
paid casting while replaying earlier positions or resolving pending checks.
The history checkpoint removes tick IDs and backing past the first known
turn shifts cursor positions. Neither is a safe stand-alone spend identity.
The actor and round survive both corrections. Extra turns, higher tiers,
multiclass or alternative pools, manual actions, automatic tracking of
unrelated paid spells and shared turn limits with curated actions remain
unqualified. Sleep retains its own Pact grant and staged-save checks.

### Evidence

The pinned Rust worker drove both tiers with split and repeated recipients,
criticals, all misses, interrupted transcripts, stale balances and refunds.
The two-record contention test simulates interleaving. It does not measure
concurrent SQL locking. The local App database test lacked an assigned
owner receipt. No operator database was substituted. The optional private
sheet fixture was skipped. The synthetic PDF bound through the evidence
reader. The browser tests cover read-only inspection, changing a sole
tier, manual counts, per-roll sequences and a rejected refund.

Keep the [receipt reader](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51221953804)
`6dce7836a759d663be21813a79e843d3a95dd472` or a compatible successor for
recovery. It refuses a partial paid undo. Older images can reject paid
drafts. No database schema migration was needed.

### Deployment and signed-in verification

[Serving PR](https://github.com/Drakosfire/DungeonMindBuddy/pull/8529) ·
[Activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/51224294414)

The first SSH connection timed out before staging. Retrying activation
returned a live receipt for `7227b345d5e10b073e4a53606b135412d0ef3988`
with image ID `sha256:d630be95a2a4d35d2f36925dfb39ae59a54bcb6ab8266cc07dcbb55e6dd57709`.
Both health endpoints returned 200. Anonymous account and Combat requests
returned 401. The root and Graph routes loaded the new web bundle.

On December 23, 2026 UTC, a signed-in GM used an accepted synthetic
level 5 Wizard (Intelligence 18, proficiency +3, AC 15, 36 HP). The PDF
had spellSlotHeader2 (`3 Slots OOO`) and spellSlotHeader3 (`2 Slots OO`).
Set remaining counts to 2/3 and 1/2. Start the Wizard's turn before
casting. Only the test Wizard was targeted.

| Test | Observed in saved standard Combat |
|---|---|
| Level 2 | Three rays. The first attack hit on a 12 for 2 + 3 damage. Reload before ray two left HP at 36. Resume reopened ray two. Two natural ones missed. Revision 5 showed 31 HP, one level 2 slot spent and balances 1/3 and 1/2. |
| Turn and sharing | Reload retained the receipt and another paid cast was blocked that turn. The same Wizard in a second encounter showed 36 HP and the same reduced balances. Undo in the original restored 36 HP and 2/3 and 1/2 at revision 6. |
| Level 3 | Four independent natural ones. Revision 7 retained 36 HP, zero hits, zero damage and one level 3 slot spent after reload. Balances were 2/3 and 0/2. Undo and reload restored 36 HP, 2/3 and 1/2 at revision 8. |

**Recovery notes.** The file picker worked when selection and transfer
were separate browser operations. Players timed out on save and on the
same-request retry. A fresh roster initially missed the character.
Opening Add player refreshed the full catalog and revealed one revision.
Check that catalog before starting any new upload. Accept the saved
reading if the timeout interrupted acceptance. Sheet actions were
unavailable once in the second encounter and recovered on reopening.
These delays remain unexplained. The disposable PC and two test
encounters remain saved. The live check used sequential actions only.

## H5.7–H5.9 · Release a graph cohort

[Goal](https://github.com/Drakosfire/DungeonOverMind/pull/270) ·
[Generator](https://github.com/Drakosfire/RulesIngestion/pull/135) ·
[Worker](https://github.com/Drakosfire/RulesEngine/pull/18)

Gold revision 13 supplies the attack and character-level upgrade. The
release builder walks the whole graph, verifies the discovered attacks
against the owned roles and emits one reviewed program. All three earlier
routes and their evidence match. The fourth route, Poison Spray, requires
one attack and scales the number of d12s. No spell-specific handler or
list of eligible IDs is involved. The Rust worker accepts the old and
new releases and rejected a rehashed copy missing a route.

In RulesIngestion use the [revision 13 inputs](https://github.com/Drakosfire/RulesIngestion/tree/main/evals/semantic_lifting/srd_effects/poison_spray).
With Q pointing to DungeonOverMind Docs/Plans/RulesGraph and U pointing
to Buddy apps/live-control-ui/src, reproduce into a fresh directory.

```sh
python -m mechanical_definitions.combat_export "$A" "$Q/srd-poison-spray.json" "$REF" "$U/spells/index.json" "$OUT"
```

Two exports under different hash seeds matched byte for byte. Copy the
bundle to the server and its identical catalog into the UI. Pin the
catalog digest, worker source and checksum together. Check that the
worker and generated program agree before serving. A future revision
still requires graph and release review. Confirm coverage of mandatory
riders and source anchors before promoting any new attack.

A spell's optional damage feature identifies who can apply a modifier.
It cannot establish the caster's ability. For a direct class grant use the
intersection of Gold class membership and qualified sheet profiles. A
printed Eldritch Invocations source remains a separate Warlock grant.
Require an accepted, unambiguous occurrence, matching printed bonus and
damage line. Wizard uses Intelligence, Warlock uses Charisma. Only the
eligible direct class grant offers the selected feature. A zero printed
bonus skips the question. Both SRD 5.2.1 153 and PHB-2024 306 identify
Poison Spray. The GM retains range and other spatial decisions.

For worker regression set BUDDY_ATTACK_WORKER to the locked release
attacks binary built with controls. Run tests/test_graph_cast.py,
tests/test_live_attack.py and tests/test_paid_attack.py. Both level 5
profiles were checked at +7 against AC 15 and 40 HP. Two 11s left 18 HP,
resistance left 29, immunity and misses left 40, and four critical dice
reduced HP to zero. Failed concentration ended the effect. Undo restored
the actor and the effect. Browser component tests cover Cast and Resume.
