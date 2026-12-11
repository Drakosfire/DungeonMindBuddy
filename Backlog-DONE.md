# Completed backlog history

The completed and dropped records formerly kept here are preserved in
[the exact historical log](https://github.com/Drakosfire/DungeonMindBuddy/blob/ea9726ca8e9730f2cea0f7cb323bf190f0c7bf62/Backlog-DONE.md).

- Historical size: 296,911 bytes.
- SHA256: `b2244132d35b5a80cbf89ac1ce7d940d9dde2d8cdc3e8be2a9337c00468c44c3`.

Those dated records describe earlier implementation and verification outcomes.
They do not certify current runtime behavior, deployment readiness, or completion
of the ongoing cleanup audit. Open owner follow-ups remain open.

For current work, consult [the product backlog](Backlog.md), the
[maintenance queue](Docs/Backlog/MAINTENANCE.md), the
[release rehearsal checklist](Docs/Runbooks/RELEASE-REHEARSAL-buddy-checklist.md),
and the owning issues and PRs. Repository operating policy lives in
[AGENTS.md](AGENTS.md).

## [DONE] Inline World context and verified workspace polish — 2026-12-06

- [#6180](https://github.com/Drakosfire/DungeonMindBuddy/pull/6180)
  puts World search and direct Add in Build, Plan, and Play context.
  Hosted Pilot Plan save and reopen retained its reference. A fresh Play
  session autosaved and reopened its own reference while its source Plan
  retained its original context.
- [#6175](https://github.com/Drakosfire/DungeonMindBuddy/pull/6175)
  keeps the empty Play fork action compact. Hosted Enter focused the form
  title and Cancel returned focus to the action. The compact button also fit
  at 390 px.
- [#6182](https://github.com/Drakosfire/DungeonMindBuddy/pull/6182)
  fixes Combat setup text on paper. Hosted Create and Load sample measured
  at least 11.26:1 across all three presets and fit at 390 px.
- [#6183](https://github.com/Drakosfire/DungeonMindBuddy/pull/6183)
  keeps the shared controls together. All seven hosted routes retained their
  links at 390 px without page overflow and returned focus on account close.
  Six routes gave back 34 px of header height. Home gained 3 px and the
  320 px sample still occupied 202 px.
- [#6184](https://github.com/Drakosfire/DungeonMindBuddy/pull/6184)
  records the shared action placement and normal-entry review pattern in the
  [design guide](Docs/Guides/GUIDE-buddy-design-patterns.md).
- [#6185](https://github.com/Drakosfire/DungeonMindBuddy/pull/6185)
  surfaces ready extraction reviews beside Build's Extraction control.
  At 1280 and 390 px, hosted keyboard entry opened and focused the saved
  review with configuration collapsed. Repeat entry refocused the panel,
  and Close returned focus to the opener.
- [#6187](https://github.com/Drakosfire/DungeonMindBuddy/pull/6187)
  gives conversation history and options distinct symbols with visible
  keyboard labels. Hosted Enter opened each destination at 1280 and 390 px.
  The history label also appeared in floating placement.

## [DONE] Remove the shared Edit and Tools drawers — 2026-12-05

Buddy removed the two edge tabs, drawer UI, keyboard handlers, compatibility
registrations, Edit command validation and dispatch, and the Tools peek claim.
Build and Plan expose authoring controls in their workspaces. Play exposes
scene encounters, prepared tables, and Rules Lookup. Ingest exposes Diagnostics
in the Graph Review Workbench header. Local World keeps inline title, save and
export, and local Live Control exposes Inspector in its header.

On hosted Buddy at `7558249ab61c9132e7f5bd2336f4b7702b882b22`, verified the
drawer-free saved and blank Build and Plan canvases and signed-in navigation
to Home, Graph, Play, Ingest and Combat Tracker in Buddy Cloud Pilot. Opened
Build object search, Rules Lookup and Statblocks, Plan and Play scene
encounters, Play Rules Lookup, and Diagnostics on the exact Sealed Tower
Ingest run. Escape returned focus to the Build object search and Plan
encounter launchers. Keyboard Save and cold reopen preserved the synthetic
Build and Plan titles and content. The synthetic Play session opened its
saved Lantern check d2 table directly and recorded roll 2 as “A flickering
glow.” Local World save, rename and export and Live Control Inspector passed
targeted integration tests at the deployed revision.

[Design and inventory](Docs/Design/DESIGN-retire-edit-tools-drawers.md)
· [Edit removal #6081](https://github.com/Drakosfire/DungeonMindBuddy/pull/6081)
· [Tools removal #6084](https://github.com/Drakosfire/DungeonMindBuddy/pull/6084)
· [Final contract cleanup #6087](https://github.com/Drakosfire/DungeonMindBuddy/pull/6087)
· [Production deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47538450801).

## [DONE] Distinct Build document title — 2026-11-28

Build displays the saved document title and Rename control in a compact interface
header above the editable canvas. Owned hosted World pages use the existing
revision-checked save path for title changes. The authored page keeps its own
typography and headings.

On hosted Buddy at `47f5fb751eef` (App schema `20261128_0218`), the header and
Rename control fit at 1440 px and 390 px. The disposable Pilot document had its
own first heading, “The Amber Observatory.” Keyboard activation opened Rename,
the title update returned HTTP 200 and showed Saved, and a reload kept the new
title while preserving the authored heading and body.

[Backlog capture #5006](https://github.com/Drakosfire/DungeonMindBuddy/pull/5006)
· [Title UI #5054](https://github.com/Drakosfire/DungeonMindBuddy/pull/5054)
· [Hosted rename #5065](https://github.com/Drakosfire/DungeonMindBuddy/pull/5065)
· [Production deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46197118793)

## [DONE] Permanently delete a statblock from Build — 2026-11-28

The World-scoped Build toolbar permanently deletes the selected statblock's
live mechanics revisions and exclusively owned published portrait. Buddy retains
an identifier-only receipt so retries are safe and old revision links report
that the statblock was deleted. The World creature, source PDF and review,
shared artwork, and saved encounters remain independently owned.

Hosted Buddy deployed revision `114db4321a73` on App schema `20261128_0218`.
In Buddy Cloud Pilot, the disposable illustrated Clockwork Mote had two published
mechanics revisions. The toolbar returned HTTP 204 and left a usable Build.
The picker omitted the statblock after reload. Both old URLs showed the deleted
message and their Buddy APIs returned HTTP 410. DungeonMindServer returned HTTP
404 for both exact revisions. The App storage check found zero retained
revision-operation rows and zero published portrait rows for the deleted
statblock, with the completed receipt present. The source review still held its
artwork, the creature opened in Graph, an unrelated saved statblock opened, and
Buddy's runtime read service reopened the existing Pilot encounter.

Permanent deletion applies to live storage. Retained operator-managed backups
can contain pre-deletion copies until their retention period ends. Buddy does
not automatically expire those backups.

[Buddy serving release](https://github.com/Drakosfire/DungeonMindBuddy/pull/5045)
· [Hosted deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46182915359)
· [Producer deletion](https://github.com/Drakosfire/DungeonMindServer/pull/57)

## [DONE] Shared semantic block writing and hosted round trips — 2026-11-23

Buddy uses shared writing guidance for Read Aloud and GM Note blocks. Hosted
benchmarks in Buddy Cloud Pilot verified that the blocks survived Save and
reopen in Build, Plan, and Play. The suite also recorded Ingest source
preservation, Home eligibility, and the Combat no-write control.

The hosted Graph benchmark recovered the original Sealed Tower publication
and selected it in Graph. That surface offered no composer, so the
selected-object no-write control passed with the same Graph revision before
and after. Elderwyld was untouched.

The benchmark suite still tracks full route qualification, including the
remaining live repetitions and quality checks.

- [Benchmark suite](https://github.com/Drakosfire/DungeonMindBuddy/pull/4275) and [shared writing contract](https://github.com/Drakosfire/DungeonMindBuddy/pull/4277)
- [Hosted release](https://github.com/Drakosfire/DungeonMindBuddy/pull/4618) and [benchmark evidence](Docs/Reports/REPORT-semantic-block-writer-observations.md)

## [DONE] Permission-aware guidance for a loaded empty Graph — 2026-11-24

[#4626](https://github.com/Drakosfire/DungeonMindBuddy/pull/4626) shipped on
`386bdf65`. A writable empty Graph prompts users to add an object. A read-only
empty Graph offers an available navigation step. Tests on the deployed source
covered both cases and loading. Hosted smoke checks covered unavailable and
filtered, nonempty Graphs.

## [DONE] Plain-language GM facts review label — 2026-11-24

[#4631](https://github.com/Drakosfire/DungeonMindBuddy/pull/4631) shipped on
`826d6220`. The shared Build and Plan fieldset now uses “Review GM facts” for
its visible legend and accessible name. The saved Pilot review reached
confirmation with its existing evidence. The check stopped before publishing.

## [DONE] Conversation library lifecycle — 2026-11-27

Hosted release `bef1f4b5` on App schema `20261126_0215` defaulted to Recent and
supported deliberate Archive, individual and bulk Trash/Restore, and single and
bulk permanent deletion from Trash. Legacy chats remained accessible. In signed-in
Buddy Cloud Pilot, switching kept prior chats in Recent, an archived chat reopened
with its saved reply, and Restore left the original current chat selected.

After confirming the targets, one disposable chat was deleted individually and two
as a batch. All disappeared after reload. The signed-in transcript route refused
all three, and both export modes in a stale tab refused the individually deleted
chat. Production readback found no associated conversations, turns, traces,
composer drafts, or outstanding erasure-file work. Copper Lantern Post, its
separate artwork fixture, and the published Pilot Graph still opened. Pilot had
no published statblock fixture for this smoke. Production signed-out access returned
401. The exact-source hosted authorization tests covered a synthetic signed-in
non-owner, and focused tests covered command replay and restore/delete conflicts.

Permanent deletion removes live conversation-owned content. Operator-managed
backups may retain copies according to the deployment retention policy. See the
[recovery runbook](Docs/Runbooks/RUNBOOK-application-state-authority-recovery.md#conversation-erasure-and-retained-backups).
The independent hosted Rename issue is tracked separately in [#5011](https://github.com/Drakosfire/DungeonMindBuddy/pull/5011).

- [Backend #4860](https://github.com/Drakosfire/DungeonMindBuddy/pull/4860) and [delete controls #4868](https://github.com/Drakosfire/DungeonMindBuddy/pull/4868)
- [Combined release #5010 and hosted evidence](https://github.com/Drakosfire/DungeonMindBuddy/pull/5010) and [production activation](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46104134466)

## [DONE] Delete the current Build page — 2026-11-28

This entry records the hosted verification of page Trash and statblock archival.
[Permanent statblock deletion](#done-permanently-delete-a-statblock-from-build--2026-11-28) was verified separately.

Verified both direct toolbar actions in hosted Buddy Cloud Pilot on healthy release
`e217670f9b47f0e0c5f00a95f8afbddad5aea9ce`.
[Deployment evidence](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46167726548)

- Page Delete moved the open disposable page to World Trash and returned to the
  Build workspace. Restore removed it from Trash, and reopening its saved URL
  displayed the original content.
- Statblock Delete archived the open disposable Clockwork Mote from discovery
  and returned to Build. After reload, the picker omitted the fixture and still
  listed an unrelated saved page. The exact saved statblock URL still rendered
  its mechanics. The archive has no World Trash restore action.
- The statblock fixture used a saved Workbench revision associated with a
  disposable World creature. This verification did not require PDF review
  writes or a production database grant.

## [DONE] Collapsible execution trace and readable prompt sections — 2026-11-28

Hosted Buddy Cloud Pilot verified release
`8ab145d205e22eb1ac00db4a73a5044bd0430ff7`.
[Deployment and readiness checks](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46200866155)

- A fresh Build reply completed and displayed the exact user question under
  **Current request**. At 1440 px the section menu and text were side by side.
  At 390 px they stacked and the selected text fit without horizontal overflow.
- A saved multi-turn Luna capture showed system instructions, World context,
  chronological You and Buddy dialogue, the current request, and model settings.
- A saved Pilot turn with a recorded provider failure reopened its error report
  and execution details. The saved turn was viewed without replaying it.
- Enter collapsed the trace and Space expanded it. The selected section and
  expanded exact-JSON disclosure were retained. Server access logs recorded
  zero additional trace or prompt reads across the observed fold cycles.
- 55 focused tests covered the release. Trace collection and latency profiling
  remain in the [open trace performance item](Backlog.md#idea-optimize-buddy-trace-collection-and-presentation--captured-2026-11-19).

[Trace fold #5069](https://github.com/Drakosfire/DungeonMindBuddy/pull/5069),
[prompt layout #5070](https://github.com/Drakosfire/DungeonMindBuddy/pull/5070),
[historical grouping #5073](https://github.com/Drakosfire/DungeonMindBuddy/pull/5073),
and [fresh request label #5076](https://github.com/Drakosfire/DungeonMindBuddy/pull/5076).

## [DONE] Retire Graph standing across hosted Worlds — 2026-11-29

**Shipped:** The recap review uses Add to World and leaves unselected records in review. Buddy Cloud Pilot reopened the published fact, attributed belief, and plan. The deferred item stayed out of Graph and References. The audience-schema reader and writer rollout is live in serving revision `3c86834bd23e1c911169839a09170422ee6282c1`. [Serving PR #5142](https://github.com/Drakosfire/DungeonMindBuddy/pull/5142) · [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46240272425)

**Elderwyld:** Production moved from `rev:5293c1b237a0064bd16fffd080bfa6b1` to `rev:d139e89ad2a44cb3d2f651cb7b3f67b8` on Graph V2. The isolated PostgreSQL restore passed migration and exact payload rollback. On hosted Buddy, Elderwyld opened and Thrin's details loaded. The pinned server projections each returned 3,011 nodes and 5,456 edges. Edge, Thrin, and Lysandra each kept the same five ranked, evidence-backed hits. Elderwyld and Pilot had no active guest release pointer at cutover.

**Shipped since:** Recap and extraction requests carry audience and evidence without a standing value. In hosted Pilot, the saved Sealed Tower extraction reopened and prepared an existing object with its exact excerpt. In hosted Elderwyld, Thrin's V2 node details and exact supporting excerpt opened. Hosted revision `9c907342e1978c493565d1487200ea375f29e835` also supports signed-out V2 edits, fresh V2 copies, and selecting an exact prior guest document bundle. The deployed bundle selector picked the seven-document V1 bundle for a synthetic session with a V1 pin. [Recap #5145](https://github.com/Drakosfire/DungeonMindBuddy/pull/5145) · [Extraction #5153](https://github.com/Drakosfire/DungeonMindBuddy/pull/5153) · [Inspection #5151](https://github.com/Drakosfire/DungeonMindBuddy/pull/5151) · [Bundle-selection deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46290552068)

**Rehearsed:** A fresh network-isolated restore passed V2 publication and exact-payload rollback for 82 active V1 Graphs. The inventory identified three managed Worlds, including Pilot, and 79 guest sessions. The separately pinned guest template passed the same rehearsal. The read-only checks preserved admitted claims, aliases, evidence, and explicit release eligibility. One active public manifest was verified through the public manifest reader.

**Production cutover:** All four managed Worlds now use Graph V2. Pilot's live head is `rev:a0bf05bb95040d9e004ee7e9f5f79621`. The four-Graph cutover restore-tested a fresh backup before publishing the three remaining managed heads and guest template `rev:564052afc98f5cb67757f5a8e7551294`. The active public manifest matched its pre-cutover fingerprint. The maintained wrapper includes the import correction used for the successful run. [Cutover wrapper #5155](https://github.com/Drakosfire/DungeonMindBuddy/pull/5155) · [Import fix #5180](https://github.com/Drakosfire/DungeonMindBuddy/pull/5180)

**Fresh guests:** Healthy serving release `82295d453bbd03290ee50c5ae344968de7f0c8ff` moved new sessions to the V2 template and retained the exact V1 starter bundle. A fresh signed-out test World reopened on V2 with all seven starter documents. The live bundle checks verified that both revisions carry the same seven documents. Existing guest-session Graphs were left unchanged by operator instruction. [Template deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46320648566) · [Host helpers #5164](https://github.com/Drakosfire/DungeonMindBuddy/pull/5164)

**Retirement prerequisite met:** The operator identified the 106 unexpired V1 sessions as disposable Onboarding fixtures and approved expiring them. The production transaction changed expiry timestamps only and the readback reported `V1_SESSIONS_EXPIRED=106 ACTIVE_V1=0`. Before expiry, all 65 seeded V1 sessions had receipts for the exact deployed prior bundle. The other 41 had yet to seed documents. Both bundles passed digest verification.

**Hosted retirement:** Hosted guest access requires Graph V2. Release `21ec4ff946267275ee3ff5452802c5a1b8429df9` is healthy with the prior V1 bundle absent from the active container and zero active V1 pins. A fresh signed-out guest reopened the same V2 Graph and seeded all seven starter documents. A read-only production check loaded both Elderwyld’s historical V1 payload and current V2 head. The template-rotation test confirms the retained historical revision opens through the repository while an old V1 allocation cannot enter the hosted guest flow. [Runtime #5184](https://github.com/Drakosfire/DungeonMindBuddy/pull/5184) · [Rotation test #5186](https://github.com/Drakosfire/DungeonMindBuddy/pull/5186) · [Deployment](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46323445996)

**Pilot retrieval:** On the V2 head, the signed-in Build conversation retrieved Juniper Landing with three Graph assertion citations. The deferred Mara Bell item did not appear as a standalone Graph object or retrieved claim. The published report retained her attribution, verified in the Graph object details.
