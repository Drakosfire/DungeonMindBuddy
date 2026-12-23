# Preparing a one-shot in outlines

Proposed desktop interaction, December 4, 2026. A GM should be able to sketch an evening in scene titles, see where players have a choice, and open any title to prepare the card they will run. The four figures illustrate the proposed experience. Current controls for tomorrow are in the final section.

## Start by naming what might happen

On an empty Plan, put the cursor in a first scene title. Accept a title alone. Enter adds a sibling. A visible **Add beat** groups related scenes, and **Add scene** offers the same operation to a mouse user. Give the first scene a default containing beat that can be renamed later. Make save status and the Plan title visible in the Plan toolbar. An empty scene can remain a useful reminder during prep.

From Cards, **Show outline** backs out one level with the current card selected. At the widest scale each beat shows its name and a few scene titles. Expand one beat to see the local forks. Open a scene to return to its editable card. Returning restores the selection and viewport. A keyboard-accessible ordered list exposes the same titles, moves, destinations and return action. Layout is automatic. Authors can add or reorder scenes without arranging boxes.

![Three beat groups for Hempholm, its aftermath and the descent](assets/outline-whole-plan.png)

## What the adventures teach

**Of Conks & Cons** needs a conditional fork and a reunion. The state of the village determines whether the GM reaches for celebration or firefighting. The caretakers can interrupt either if the party stays. Leaving ends the party’s immediate involvement. Earlier, delaying at the tree can trigger growth. Later, what happens to the child and how much resin the party harvests are independent decisions. Draw them on the same Marrow card so choosing one never dismisses the other. Town sites such as the store can stay in a beat’s references until the GM chooses to prepare a scene there. The source-to-Plan study identifies these distinctions by printed folio, including the aftermath on p. 14 and the Marrow on pp. 15–16. [Source study and branch inventory](../../evals/conks-source-to-plan-gold.md)

![After the tree falls, celebration or firefighting can lead to the raid if the party stays](assets/outline-conks.png)

**A Wild Sheep Chase** works as three short beat groups: the interruption, the woodland compound, and the wand’s fate. In the opening, Guz taking Shinebright creates an opportunity for pursuit. If the party keeps him, there is time to hear his request. Reaching the tower depends on what they choose. At the compound, keep the map close to the approach. Give Noke’s retreat and the Bed Dragon’s arrival a cue inside the confrontation. If the party recovers the wand, the last card asks whether to risk using it on Shinebright. The GM needs access to that consequence before resolving the choice. The map is on PDF p. 4, the confrontation on p. 5, and the wand decision on p. 6. [Publisher’s adventure](https://winghornpress.com/adventures/a-wild-sheep-chase/) · [Pinned map and statblock evidence](../../evals/document_extraction_gold/adventure_pdf_source_gold_v1.json)

![Guz’s intervention leads to a conversation or an optional pursuit](assets/outline-sheep.png)

## Translate an ingested adventure

1. In the current World, select the saved source in Build. In Plan, offer **Outline from this source**. Open its named passages alongside accepted World objects. For Sheep, select the tower passage, its map and Noke. A connection between a person and a place helps locate material. The passage supplies the reason to go there.
2. Start manually with three beat titles, or ask Buddy for a proposed outline with one sentence per scene and the passage behind each proposed branch. For Conks, inspect the fire condition and the delayed raid before accepting. Show unsupported transitions as questions for the GM. Mark invented connective scenes as the GM’s additions. Keep the ability to type and save when graph evidence is sparse.
3. Accept, rename, split, reorder or omit individual scenes. A scene opens its source at the relevant passage or map. Keep a link to the reviewed source version. A later source revision offers a reviewable update. A change to a card updates the same Plan in Document and Outline.
4. Document order supplies the reading sequence. A labeled link names a possible destination and the condition for taking it. Keep exits and open questions as valid endings. When a destination is deleted, show the author which link needs repair. Preserve other scenes, source links and attached encounters across reordering, undo, save and reopen.
5. From the selected Marrow card, prepare one guardian and two caretakers. Inspect their saved mechanics and counts, then save the encounter with the scene. Missing mechanics should be visible and recoverable from the scene. The GM can still prepare the surrounding adventure.

Plan owns beats, scene identities, order and authored choices. The World graph supplies sources, entities and evidence. Derive the outline from the same Plan edition and scene IDs Cards already uses. Check option destinations against the actual saved format before extending it. A visual arrow must round-trip through Document and Cards before it can carry a party into another scene. [Cards design](DESIGN-plan-play-cards-navigation.md)

The delivered manual path brings these together on the scene card. **Add source passage** in the Plan navbar attaches a chosen passage, and **Edit → Insert blocks → Insert World reference** places a reviewed object after the current cue. A saved passage records its source revision. A World object link keeps the object identity and resolves its current reviewed record in the same World, then reads supporting evidence from that record’s graph revision. The GM can close either reader and stay on the same card. See the [desktop guide](../Guides/GUIDE-desktop-one-shot.md#prepare-the-scene-for-play).

## Run the outline at the table

Start Play on the saved Plan, choose an opening scene and inspect its captured encounters. On a scene card, the GM can read aloud, consult a map, open a rule or record a decision. In the proposed outline, distinguish **current**, **visited** and **possible** with text as well as color. Inspecting a future scene leaves the current scene and Notes in place. Following an exit moves the session only on the GM’s action. Let the GM jump elsewhere or record an improvised outcome. Returning to prep should show the authored possibilities, while resuming this session should show what the players actually did.

![The Marrow scene beside a prepared guardian and two caretakers with an explicit encounter start](assets/outline-play-encounter.png)

Project the prepared fight into the GM’s Play workspace alongside the scene. On entry show the captured roster and an explicit **Start this encounter**. If the players negotiate, the GM can continue without starting combat. On start, use the session encounter in the existing tracker. After a turn or HP change, inspect another scene and return to the same fight. A later Plan edit applies to a future session. The current [combat projection](../../apps/live-control-ui/src/combat/combatProjection.tsx) already chooses preparation or live controls from the surface and scene. The [run encounter](../../apps/live-control-ui/src/combat/RunSceneEncounter.tsx) previews initialization and reopens an existing fight. The side-by-side layout is proposed. A player-facing second display would be a separate design choice.

## One workspace from cold open to live detour

These desktop concepts use the same Sheep adventure throughout. The gate and mill are the GM’s inventions for this exercise. In each frame the outline previews the pending action and the right panel shows what the GM confirms.

**1. Insert a cold open.** In Plan, open the menu on *A sheep seeks help*, choose **Insert scene before**, and type *Hooves at the gate*. **Save opening** gives future sessions a new suggested start and connects it to the previous opening. Existing sessions retain their starting point and history. Canceling dismisses the preview.

![Plan mode previews Hooves at the gate before A sheep seeks help, with Save opening in the inspector](assets/adventure-workspace-cold-open.png)

**2. Follow an idea during play.** Later, at *Guz arrives*, the party spots a shortcut. Choose **Add path**, label it *Take the shortcut*, and name the new scene *The old mill*. **Enter scene now** records one session-local path and arrival together. Guz remains in visited history. The mill can have an open end while the GM improvises. **Add path only** is useful when the GM wants to hold the idea in reserve.

![Play mode previews a second route from Guz arrives to a session-only mill, alongside the prepared road to the tower](assets/adventure-workspace-fork.png)

**3. Rejoin the adventure.** On the mill card choose **Add path → Existing scene**, select *Woodland tower*, and choose **Connect scenes**. The mill remains current. Its new exit now offers **Go to Woodland tower**. Inspecting the destination or connecting the path leaves the party and its notes at the mill. Following the exit opens the original tower card with the encounter captured for this session. Starting combat still takes an explicit action.

![The mill’s proposed outgoing path reconnects to the same prepared tower reached by the original road](assets/adventure-workspace-rejoin.png)

After a reload, restore the current scene, the visited route, notes and the added path. An untouched session still uses the saved adventure it began with. On **Keep in adventure**, preview the mill and both links against the latest Plan. If the tower has been removed, let the GM pick a destination or leave that exit open. Keep the original session history intact.

## Tomorrow’s planning exercise

Use **Copy for Plan → Open Plan** from a saved Build page. Sketch beat and scene names first in Document or Markdown, then use the playable structure controls in Edit to give the opening a playable identity. Save and inspect Cards. For Conks, ask someone to locate the fire route, point out where it rejoins, and prepare the Marrow encounter. For Sheep, ask them what they would open if Guz escapes with Shinebright. Start Play from the saved Plan, inspect the roster before starting combat, and reopen after one turn. Record the first point they need coaching, any repeated typing, and whether they can find their place after opening the tracker. Use the figures as paper prototypes when the current UI cannot show a route. [Current desktop walkthrough](../Guides/GUIDE-desktop-one-shot.md)

The December 4 desktop critique observed a blank signed-in Sizzek Plan and a successful saved audit Plan → Cards → Play opening. Previous Conks and Sheep ingestion evidence covers different stages and environments. This design study did not qualify a new production import, branch editor or combat rehearsal for either module. [Adventure evidence ledger](../../evals/adventure-to-follow-up-benchmark.md) · [Sheep reviewed ingestion](https://github.com/Drakosfire/DungeonMindBuddy/pull/1589)
