# Saved Combat encounters

Open a saved encounter with `/combat?world=<managed-world-id>&encounter=<encounter-uuid>`.
Use the World slug from Buddy's World picker. The link uses the existing
signed-in Combat access check. The encounter UUID stays stable as the
record changes, so opening the link loads the latest committed revision.

## Read boundary for future Map and VTT adapters

Read `GET /api/live/combat/encounters/{encounter_id}?world_id={world_id}`
through the authorized Combat client. Combat owns the encounter and its
revision. Use `(world_id, encounter_id)` for encounter identity and
`draft.entities[].id` within that encounter for participant identity.
Participant names, order, and group membership can change. Treat the
numeric encounter `revision` as a version of the entire committed record.

Dispatch on `draft.schema`. The v1 draft carries the active and round-start
actor IDs and round, while v2 carries turn state according to the selected
profile. Both drafts include stable participants and group membership.
A future map can derive its display from each committed snapshot and key
its own token bindings by encounter and participant ID. Keep private notes
and exact mechanics within the current Combat audience. Map positions and
player-facing disclosure belong to the future map or VTT owner.

## Reading a saved statblock during combat

Use the section buttons above the sheet to jump to the creature’s available
actions or traits. Overview returns to the top. Switching actors or docking
the expanded sheet keeps your place for each actor while the encounter stays
open. Reading an action never spends it or changes the turn. Imported original
documents retain their own layout.

## Defeated combatants

In standard encounters, use the skull to mark a participant defeated. Zero HP
alone leaves the participant in play. Defeating the current actor advances the
turn, including a round change when appropriate. Undo reverses that change
until the next edit. Expand Defeated below the roster to inspect or restore a
participant later without healing them or rewinding play. This browser remembers
the expanded or collapsed view for the encounter.

## Check a rule without leaving a turn

Open Toolbox on Combat or choose Rules Lawyer from a Play encounter. While
checking a rule in Play, Escape or the drawer close button returns to the
encounter. The last question and matching passages stay in memory within
the same surface and access session. Reopening checks source availability
before showing them again.

Choose **Rules source** to switch collections. Check the coverage below its
name. Select an example or type a question and press Enter. Shift+Enter
adds a line. The first match shows the source text and page. Open the citation
to verify the full passage, or expand additional matches. Edit the question
to refine a lookup. Each lookup searches the selected collection independently.

Changing sources keeps your question and clears the previous passages.
Only the selected source identifier is saved as a preference for this World
and account in the browser. Newly admitted catalog entries supply their own
title, coverage and examples. The direct reader never combines editions.

### Check docked controls in Play

At 1280 × 720, open a scene encounter with eleven rows and a long boss
statblock. Dock the sheet and scroll the outer drawer to the final row.
The section strip must remain below the turn controls. Select Legendary,
open Rules Lawyer, and dismiss it. Check the same roster position, actor and
section. At 390 px wide the sheet stacks above the roster and scrolls
independently while in view.

## Place a played encounter

Choose **Place in time** beside the encounter. Pick a campaign, a session
and optionally a location. If a recap describes the visit but the battle
happens in the next session, create a fresh occurrence during the latter
session. Use **During an event** or **After an event** only for an
admitted occurrence in that session. Changing a location never selects a
different event. A practice record can be placed later using the same control.

In Play, set encounter time during session preparation or at scene start.
The prepared time is a default. Review it when the World changes. A saved
start intent retains its selection for retry and the source template stays
undated. Do not publish combat as campaign lore through this control.
