# Players in Buddy

Players owns accepted sheet revisions and grant choices. Combat owns encounter actions. [Combat integration and open gaps](../Roadmaps/ROADMAP-combat.md#rules-graph-and-combat)

[Semantic character interpretation](../Roadmaps/ROADMAP-semantic-character-interpretation.md) owns the next Players redesign and shared character views.

A GM selects Players in the current World, finds a character and reads the
sheet without opening its PDF. Adding a player starts with a PDF. Updating
a character starts from that character. Neither action publishes an extraction
until the GM reviews and saves it.

## SL11 · Casting sources verified offline

[Mira results and replay](https://github.com/Drakosfire/RulesIngestion/blob/main/evals/semantic_lifting/srd_effects/SL11-results.md)
matched all four development cases and 45 controls without new inference.
Sleep retained Wizard INT DC 13 and Magic Initiate WIS DC 11 together.
An invalid preparation left the feat available.
Keep sheet choices separate by grant, including incomplete choices.
Limited to the level-one profile. Live binding, spending and promotion remain held.

## Surface contract

Use the compact app navigation between Ingest and Combat Tracker. Show
Players, campaign context and a gold Add player action above three columns.
At 1360 px use a roughly 260 px roster, flexible sheet and 242 px history
with 18 px gutters. Use Buddy theme tokens, dark chrome, restrained class
emblems, gold selection borders and a parchment sheet with red serif headings.
At tablet widths move history below the sheet. At phone widths stack regions
with a compact scrollable roster and no page-wide horizontal overflow.

- Search the roster by character or player. Show class and level. Prompt for
  an optional player label separately from character identity. Never infer an
  account from a PDF author or player box.
- Lead with name, species, class levels and background. Show AC, max HP,
  initiative bonus and speed, six abilities and modifiers, saves, skills,
  passive senses, attacks and spellcasting. Keep Inventory collapsed with
  space for items and currency. Defer item management and equipment rules.
- Review the rendered original alongside editable fields. Show missing and
  uncertain values, allow correction and cancel, and show the changes before
  saving an update. Keep printed zero distinct from unknown. A failed import
  can be retried without duplicating a character.
- Show newest first with level, revision, AC and max HP. Mark current.
  Selecting history opens a read-only sheet and its own source. Compare to
  current, including added and removed values. Return to current explicitly.

## Ownership and failure boundaries

Bind each character to a stable World PC graph ID and its campaign membership.
Offer deliberate linking to an existing PC. Never merge by display name.
Use the supported graph write path for identity. Keep private sheets and
PDFs out of public World sources, search and model logs. Verify access to
the selected World and owner on every read and write, including source reads.
Test hosted route policy registration with the feature.

Each confirmed save appends an immutable typed snapshot with predecessor,
source revision and digest, provenance, level, revision number and timestamp.
Use the expected current revision to reject stale edits. Retry the same save
by operation ID without duplicating records. A correction at the same level
gets its own revision. Preserve source access for history. Exercise partial
failure between graph and sheet writes and recover without relinking.
Keep the PC schema independent of creature challenge ratings and threat drafts.

## Serial delivery and acceptance

Start each PR on refreshed main after its predecessor merges. Include focused
tests, migration and recovery instructions where relevant, and independent
review for executable changes. Keep unfinished entry points undiscoverable.

1. **Records and history.** Prove scoped persistence, private source retention,
   graph identity, stale saves, same-level corrections, exact revision reads,
   retry and foreign World denial. Verify migration and rollback compatibility.
2. **Import.** Read D&D Beyond page widgets with PDF.js. Render annotations.
   Use Luna via the configured inference path for scans or unresolved layouts
   with explicit review and a manual recovery path. Treat document text as data.
   Check six private exports against the 32-field baseline, including blank
   current HP. Test expanded fields separately, plus malformed and scanned
   fixtures. Commit only synthetic examples.
3. **Players.** Wire the route, roster, upload, review, save, source, compare
   and history. Check empty, busy, conflict and retry states. Verify reload,
   keyboard use, theme contrast and screenshot fidelity at desktop and phone sizes.
4. **Combat.** Offer the current PC from Players and the tracker. Keep creature
   search defaults intact. Pin the sheet revision and copy editable AC, max
   HP and initiative bonus. Seed blank current HP from max only in combat.
   Preserve explicit zero. Never mutate an ongoing encounter on sheet update
   or write encounter damage back to a sheet. Test save and reopen.

Follow the [production runbook](../Runbooks/RUNBOOK-buddy-production-deployment.md).
Verify the deployed revision and exercise the signed-in flow in a disposable
World with synthetic PDFs. Import, correct, save, reload, add to combat, damage,
level up, compare versions and reopen both the original source and encounter.
Verify the old encounter retains damage and a new one gets updated values.
Record results and any gaps on the owning PR. No player accounts, automated
leveling, inventory engine or live synchronization in this release.

## Records rollout

Application-state migration `20261218_0253` adds two private tables with no
backfill. The managed World and native World jointly scope PC identity and
PDF digests. A revision number identifies its predecessor by subtraction.
The history API must authorize the owner before resolving either table.
Use the normal App backup, isolated restore and migration process. On failure
keep writes disabled and recover forward. Never drop populated tables or
point a binary requiring an older migration head at the upgraded database.

## Owner API

`GET /api/live/worlds/{world_id}/players` returns the latest sheets and
linkable graph PCs. Supply `pc_id` for history and use `/source` with
`pc_id` and `revision` to retrieve one original. Campaign scope follows the
selected managed World. The same path accepts a reviewed POST with the roster
binding, graph revision, operation UUID, expected sheet revision (zero for
first save), typed sheet and base64 PDF. Omitting the PC ID deliberately
creates a graph identity. Only its name and classification enter the graph.
Link by explicit ID when a PC already exists. Retry interrupted saves with
the exact original payload, including operation ID and parent revision.

Migration `20261218_0254` adds a private operation ledger before the first
API rollout. It binds the World, actor and exact save inputs before graph
publication. Retain it during forward recovery to prevent conflicting replays.

A default World may lack PC classification. When `can_create` is false the
Players UI must offer the existing explicit profile review and confirmation
(`prepareProfile` then `confirmProfile`), refresh the roster and recheck the
capability. Never upgrade a World automatically. The existing Build manual
knowledge panel also supports this review.

## PDF import boundary

PDF.js reads page widgets locally. Unknowns stay blank, including current HP.
The owner can explicitly send a readable PDF to `POST /players/extract` under
the selected World. This renders up to ten pages for Luna through GenerationEngine
with provider storage disabled. Explain that visible page content will be
shared before sending. Oversized or unreadable scans require manual review.
Extraction returns a draft with no graph or App writes. The original upload
and edited draft travel together only on Save. Server limits are 20 MiB per
PDF and 18 MiB of PNGs for visual extraction.

## Combat handoff

Add to combat opens Combat Tracker with only the World and sheet operation
ID. Open or create a standard encounter and confirm Add player to draft.
Alternatively use Add combatants → Choose a player. A changed sheet requires
a fresh selection. The initiative bonus appears in the preview and editor.
Enter the rolled initiative separately. Edit tracked AC and HP and save the
encounter normally. The pinned source is immutable. Custom manual profiles
have their own user-defined resource fields and do not assume D&D semantics.

A saved encounter with a player pin needs the Players-capable reader. Retain
the forward recovery image during App migration. Older encounters omit the
optional field and keep their original recovery representation.

## Hosted permissions

Migration `20261218_0255` grants schema usage and the existing hosted runtime role SELECT
and INSERT on the three Players tables. It does not create a role. Keep
the same restricted grants when provisioning a runtime after migration.
Rehearse with the role present and verify UPDATE and DELETE are refused.
Preserve the ACLs and private records during forward recovery.

## RB3 · Bind accepted capabilities

Extend interpretation with a read-only projection over the accepted reading.
Preserve the saved format and reuse evidence spans, known integer facts and
owner-scoped history. Resolve indexed ability, source and context fields on
the same page. Keep global statistics separate. Cite each contributing span.
Fail closed on duplicate, disputed, stale or missing evidence. Recompute after
corrections. Never substitute the latest sheet for the pinned revision.

[Combat acceptance goal](../Roadmaps/ROADMAP-combat.md#rb3--character-capability-binding)
covers a private sheet and a synthetic example. Player sheets and source
coordinates stay private. Printed capacity cannot establish remaining uses.

The [read-only resolver](../../apps/live_control_server/services/character_binding.py)
ships as an internal service for RB4. Call load_binding only after authorizing
the owner and validating the Combat sheet pin. Supply the expected Source and
accepted version. Use results only when gaps is empty. No public route or
casting UI is added. The pinned [profile](https://github.com/Drakosfire/RulesIngestion/blob/3f7468f/mechanical_definitions/fey.binding.json)
is copied byte for byte. Update the profile and its reviewed digest together.

The first profile matches only the printed third-level Pact layout. Exact
literal comparisons can use standalone headings and wording spans without
interpreting free text. Changed labels require review. Remaining resources
and relationship-dependent rules are outside this projection. Run
`python -m pytest tests/test_character_binding.py` with RB_SHEET pointing to
the private reference PDF to include the local acceptance flow. This creates
an in-memory acceptance only and never changes the saved character.

## RB4 and RB5 · Combat sheet actions

The document icon opens the exact pinned sheet even without a reading.
An owner-authorized accepted reading can also expose a supported action
through RB3. Revalidate on confirmation. Keep sheet revisions, owner
corrections and PDF evidence private. Combat owns encounter-local results.
See the [combined milestone](../Roadmaps/ROADMAP-combat.md#rb4-and-rb5--summon-from-the-pinned-sheet).

## RB6 and RB7 · Shared spell inspection

Preserve each indexed spell occurrence on its PDF page, including repeated
grants, caster context, printed details and citation. Use the reading for
that revision. Keep manually entered spell text accessible when evidence
is absent. Reuse the same disclosure in Combat and on creature statblocks.
Keep inspection separate from casting authority. See the [Combat milestone](../Roadmaps/ROADMAP-combat.md#rb6-and-rb7--inspect-every-spell-in-place).

### Spellbook · Explain each occurrence

Expand one spell in place on parchment. Lead with its effect, then the
verified grant and printed casting facts. Keep the exact sheet and book
references under Rules & sources. Preserve repeats and source uncertainty.
Use the shared disclosure in Combat and creature references, with no new
casting authority or model call. Verify narrow layouts and reduced motion.

### RB8 · Live resources before Hex

Use the pinned accepted reading to establish Pact capacity, tier and DC.
Initialize remaining uses explicitly. Keep the most recent pool receipt per
character and pool on each saved standard encounter, independent of roster
removal. Project the highest sequence across the managed and native World
and serialize writes under the Players transaction lock. Rest restores the
pool. Never infer an unused slot from a PDF or mutate the sheet. First
consumer is Sleep. Other spells still require manual cost reconciliation.
