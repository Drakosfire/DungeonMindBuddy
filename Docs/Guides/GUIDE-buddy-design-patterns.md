# Buddy design patterns

Use these patterns when designing or changing Buddy UI. Follow the linked examples
for implementation and the owning contracts for surface behavior. The
[interaction architecture](../Design/ARCHITECTURE-surface-interaction-layer.md)
owns shared behavior. The [surface contributor map](GUIDE-surface-contributor-map.md)
locates its entry points.

## Use screen space efficiently

Give the primary task the largest useful share of the workspace. Keep spacing
that supports grouping, readable lines, visible focus and comfortable targets.
Combine repeated context and keep frequent actions visible. When a secondary
panel is useful only occasionally, put a clearly labeled control near the
content it affects and return the closed panel’s space to the primary task.

Check wide and narrow windows with representative content. Measure where
the main content starts, how much is visible before scrolling and how much
width each column reserves after its content ends. Count the full height of
toolbars including surrounding gaps. Check that resizing or opening a panel
keeps essential controls reachable.

### Players example from 18 December 2026

With six players and two revisions, the 1440 × 900 layout reserved 19.4% of
grid width for the roster and 18.0% for history. Half the visible history
column was empty. The title, World label and Add player occupied 0.76% of
the visible area below navigation, while their row including spacing took
12.9%. At 693 × 964 the roster took 27.6% of that area and history followed
the entire sheet. Compare a compact player switcher and a history control
beside the current level. Keep Add player visible. These measurements
describe one sheet and serve as a baseline for comparing designs.

### Inventory on character sheets

Keep component commands together in a compact navbar at the top of the
character sheet. Keep it visible as the reader scrolls. Group related actions
when wrapping at narrow widths. Players owns editing and Add to combat.
The Inventory shortcut opens and focuses the section in either host. Read
automatically on first open in Players. In a placed fight, begin one read
when the sheet opens. Attacks and Inventory share that result. Keep
the printed attacks readable while checking. Show fallback gear only on
failure, so the player never sees two different sorted lists on success.
Put refresh and any retry in that bar. Keep
status and item-specific actions with the content. Only Players offers
inventory filters and recording. Keep filters closed until requested,
expand below the commands and return focus to Filters on Escape.

Keep the shared sheet’s Inventory directly after Attacks, before asynchronous
spell and action lists. Leave Inventory closed until requested. When open,
show World items above Sheet gear with independent disclosures and row counts.
Use the same keyboard-operable summary for each sheet section at both widths.
Keep already visible rules expanded by default. A failed World read must
identify missing coverage while the printed rows remain usable.

In Combat, align the docked sheet with the first row below the turn bar.
The conversation reader already excludes the page header. Pin identity,
sheet AC, maximum HP, initiative bonus and speed alongside inventory and
the larger window, dock and close symbols. Keep one copy. Show sheet
values here and live edits in the roster. Wrap the commands on small
screens. Keep window controls available even if the sheet cannot load.

Use one item card in Players and Combat. Keep the collapsed row to name,
quantity if known and a short status. Reuse spellbook paper and typography.
Expand in place for the item, then disclose rules and history separately.
Keep a single report as a small session footnote with Graph’s numbered marker. Group multiple reports under History. Only GM edits expose
the property picker. A comparison never grants an action or a light source.

Keep **Check attunement slots** collapsed inside a reviewed item
on the shared card. In Players use the session from the existing
sheet filters. In Combat use the saved encounter position. Keep
the roster in place and focus on the native disclosure. Stack the
item choices, allow the response buttons to wrap and announce the
result in place. Closing clears this temporary comparison. A slot
check never saves or activates an item.

Keep the optional rest or bond check collapsed below that answer.
Use the same native summary on both sheets. Activation leaves focus
on the summary. Wrap the fields within the card at docked widths.
Show what the GM confirms before submitting and announce the result
below the button. Changing the selection or closing the disclosure
discards the observations. A rest check never advances the clock.

For a verified sheet attack, show its printed total and compatible ammunition
inside the existing item disclosure. Keep the action with the item and wrap
on narrow screens. Off turn, show when the action becomes available.
In the Combat sheet navbar, show the three turn balances together.
Use text for spent and ready. Open GM corrections only on selection.
Block targeting at the source and keep slot management available.
Use compact text actions on the paper. Keep Attack and Throw distinct.
Group targets by side in the sheet dialog. Keep the roll step beside
the closed roll options when space allows. Focus any blocker. Preserve
the user's ability to override a match in Players.

## Shared navigation and page identity

**Stable navigation from first paint is mandatory.** Reserve the final route's
navigation and toolbar space before loading the World, document or processing
status. Fill those slots in place. Keep loading, empty and error messages within
the reserved layout. Preserve focus and keep controls and the content below
them stationary as data arrives. Only user actions or viewport changes should
alter the layout.

Build acceptance covers desktop browser widths, including resized windows.
Verify cold deep links, reloads and document switches on supported viewports
with delayed and failed responses. Compare header height, control positions
and the top of the content at every visible transition from first paint through
settlement. Fail review on any loading-induced shift, even if the final layout
fits. Desktop navigation uses 44px plus 36px on routes with contextual actions.
Target 80px throughout. Reserve room for long World names and lazy controls.
Allow larger text and recovery messages to expand the rows when necessary.

- Keep the workspace navigation in the shared shell. Show the same destinations
  in the same order across surfaces, make the active destination recognizable,
  and keep navigation visible by default. The compass collapses it. Carry the
  selected World through navigation and preserve ordinary link behavior,
  including opening another tab and browser Back.
- Use the folder button in shared navigation for the World library. The drawer
  opens over the current page, with the current World expanded and its folders
  closed. Load one folder at a time per World. Keep search and close reachable
  at narrow widths. Escape cancels confirmation first, then closes the drawer
  and returns focus. Keep existing World Trash recovery inside its own branch.
  Under Pages, use Check page coverage to compare the saved revisions with Core on demand. Keep per-page flags collapsed by default. Compare revision hashes shows the saved digest and each current Core link by page ID. Keep hashes collapsed and retain the private JSON download for full source metadata.
  Use Load more for Sessions, PDFs, Pages and Adventures. Sessions show 40 at a time, newest first.
  A failed continuation keeps earlier results visible while Retry reloads only that page.
  Name the World, object and effects before permanent deletion.
  After confirmed removal, keep loaded folders and pagination. Focus the next
  link, previous link or folder button. If the outcome is uncertain, close the
  affected folder for a fresh read when returning to the tree.
  Page deletion includes layouts, working copies and revisions. Keep existing
  graph data, media and conversations. Block Pages tied to guest releases,
  connected Page operations, confirmed lore or recap sessions.
  Adventures use the same check and confirmation as sessions. Keep an open
  Adventure, saved sessions and encounter templates safe by blocking removal
  while linked. Deleting an Adventure removes its draft and saved revisions.
  Recheck the active route, pending imports and local Adventure edits at preview
  and confirmation. Discard confirmation if the selected item becomes active.
  For sessions, check the selected version before enabling confirmation.
  Leave the source Adventure intact. Block removal of open sessions and
  sessions with combat, saved rolls or pending edits.
- In Build, open New page for Blank page or Import a document. The folder beside Toolbox in the main navbar opens the Build picker (Alt+Shift+O).
  Use this same folder on narrow screens. Choose a World first if needed.
  Outside Build, load the catalog on demand and navigate only on selection.
  Keep destructive controls in Build and inline reference links in the reader. Group Rules Lawyer, Statblocks, Link node and Images in Toolbox. Retain owner admission checks and restore focus on Escape.
- In compact Build, use a continuous chrome surface with a fine divider.
  Underline the active route and selected document type. Let the title
  share the document's serif character. Reserve the filled accent for
  the current processing action or receipt. Keep prior results secondary.
  Use a vertical timeline for existing receipt history. Preserve authored
  Markdown themes and the chosen paper preset.
- Keep desktop destinations and utilities in one navigation row. Put creation
  inside the World switcher above its list. Filter loaded Worlds locally
  with Find a World. Clear the query on reopen. Escape returns to the switcher.
  Keep graph browsing and Open document as icon buttons beside the World
  controls, before Appearance and account. Only context actions use the
  separate workspace toolbar. Build and Adventure contribute Toolbox to
  the main navigation beside Open document. Keep the trigger and its permissions
  owned by the active editor. Ingest is available only via source links or direct URLs.
- In [compact Build](../Reports/REPORT-build-ingestion-r7.md), measure the
  entire distance from viewport top to paper. Target 80px on desktop. Keep type, target, save status and one
  processing action or receipt together. At narrow widths move title editing
  into Page details and type selection into the target picker. Keep layout
  and populated outlines in Page details. Format selections in the editor.
- When a signed-in destination requires a World and none is selected, place
  Home’s illustrated welcome inside the workspace. Keep the route heading and
  show one New / Load World control group there. Omit the duplicate header
  picker. Start closed at every width, load the catalog on demand, and return
  focus to the opener on Escape. Load stays on the selected surface. New opens
  Build. Keep the welcome scrollable within the available height.
- Keep one Adventure entry in the shared header. Use the Play triangle to
  start or resume and the Stop square to leave live play. Reset opens the
  opening card without clearing session progress. Keep the same
  content frame, contextual toolbar, and reference pane mounted during
  same-World mode switches while the incoming page is verified.
  Link to `/adventure` for Prep and use `mode=run` for Run. A World switch
  keeps the mode and clears selectors owned by the previous World.
  Carry the focused card between a saved Plan and its admitted run when the
  destination still has that scene. This changes the card in view only.
  Open playable adventures on a card by default. Put choice creation on the
  card where the new choice will appear.
- Carry unsent Buddy text and selected references between a saved Plan and
  its admitted run. Keep the request tied to whichever view the GM sends it
  from. Preserve any earlier run-specific draft with its original references.
- Use the Adventure Toolbox in both Prep and Run. Keep rule lookup,
  scene encounters, and World statblocks in that drawer. Use the current
  scene and workspace to scope actions from a tool.
- Toolbox → Images opens Image Studio on Image library. Generation shares
  the same window and draft. Keep contextual prompts on Generation and
  require an explicit Generate action before submitting.
- On entry at 600 px or narrower, show the current surface label and keep the
  route list closed behind the compass. Keep World and account controls visible.
  On wider entry, show the route list. Preserve the user's open or closed choice
  during in-app navigation. Escape closes an open route list and returns focus
  to the compass.
- Review shared navigation and surface toolbars as one vertical stack. Place
  related actions together in the existing toolbar. Give a separate row to
  controls only when the workflow needs that space. Check desktop and narrow
  widths around actual wrap points. Keep primary actions visible and group
  secondary actions in an existing disclosure when space runs short.
- Put World, account, and Appearance controls in shared chrome. Put page
  identity and primary document actions in the surface toolbar. On enrolled Build pages,
  show the acknowledged save state and autosave edits. Keep the first
  authored heading in the document.
- Use shared in-app navigation for document switches. Keep surrounding controls
  steady while the new content loads. At narrow widths, preserve reading and tab
  order and keep primary actions reachable.

Follow [AppChrome](../../apps/live-control-ui/src/chrome/AppChrome.tsx),
[WorkspacePrimaryNavigation](../../apps/live-control-ui/src/chrome/WorkspacePrimaryNavigation.tsx),
and [Plan's document controls](../../apps/live-control-ui/src/planSurface/components/PlanDocumentNavbarControls.tsx).
See the [navigation readiness report](../Reports/REPORT-navigation-readiness-2026-12-02.md)
for verified desktop and narrow behavior.

## Writable canvas and semantic content

- Give the authored content the space and visual hierarchy. A blank document
  should fill the available reader height and keep longer drafts scrollable.
  Keep infrastructure messages, secondary
  controls, and page metadata out of the authored body.
  At 1427 × 802, a Build draft with **Give this page a title** and **The mill at
  dusk** visibly ended around y=302, with its first paragraph at the edge and
  about 500 pixels of empty viewport below. Hiding **Context** and widening
  the saved workspace did not fix the draft height. A draft has no context
  rail. Its invisible reference capability must consume no layout space.
  Measure the visible paper against the reader’s available height, and keep
  the final line of a long draft reachable through the reader’s scroll area.

- Accept familiar Markdown while the user writes in the document. Keep the
  document editor as the ordinary writing path. Plan demonstrates direct
  formatting and a repair path for content that cannot safely round-trip.
- Use typed blocks when they carry meaning or behavior. Read Aloud marks prose
  the GM can speak. GM Note marks material for the GM. Roll tables retain their
  data and roll behavior. Verify these blocks through save and reopen, including
  edits to nearby content.

Follow the [callout node](../../apps/live-control-ui/src/tiptap/extensions/CalloutNode.ts)
and [prepared table node](../../apps/live-control-ui/src/preparedTables/PreparedTableNode.ts).

## Shared control placement

Before implementing or materially changing a shared control, agree on its
entry point and placement across affected surfaces, its default state, and
its narrow layout. Specify what content it acts on, how it opens and closes,
and what happens to the primary workspace and keyboard focus. Record the
decision in the shared design guide or its linked owning contract. If
placement, default state, or narrow behavior is unclear or conflicts with
an existing pattern, bring the specific question to design discussion and
resolve it before implementing the shared interaction.

### Empty authoring surfaces

Keep the body empty in Build and Adventure. Hints stay outside editor
content. Build offers **Use mill example** in the local
draft toolbar, including on narrow screens. It appears only with an empty
body before first save. Insert the example in the current editor and return
focus there. Keep any title and let the user undo the insertion. Never
identify a draft as disposable by comparing its content to an example.

## Context and progressive disclosure

- Place **Context** in the same position in the workspace toolbar on Plan
  and Play. Use the shared link symbol with an accessible Context name.
  Context starts closed. The button toggles an anchored panel that can stay
  open while working, without resizing the document or scene. At narrow
  widths, use a dismissible overlay with the same controls and order. Escape
  dismisses the panel and returns focus to the toolbar button.
- Compact Build omits the Context action and rail. Preserve saved
  references and insert new links through Toolbox. In Plan, show Plan context first, then context for the selected scene if one
  exists. In Play, follow the same Plan and current-scene order, with Party
  locations below in a single group that starts collapsed.
- Show saved references in compact rows. Where adding is available, keep
  **+ Add** visible even when the group is empty. Open search in that group
  on demand and bound the result list. Reuse the picker interaction for
  conversation references and label their scope as the conversation.
- Check Context in a populated workflow with the conversation open at desktop
  and narrow widths. The user should be able to read and work on the page,
  scan saved references, add one where permitted, and dismiss Context from
  the keyboard.
- Put item actions beside their target. A saved reference can open its World
  object from its own row in one dialog that stays open as it loads. Use a
  document link for a confirmed page target. Label a same-title match as a
  matching page and offer it only when it is unique in the active World.
  In Adventure's scene context, put the matching page's book link beside the
  Graph reference. Open the committed page in the shared document dialog. Keep
  the scene mounted underneath and return focus and scroll on close. Use the
  full viewport at narrow widths. Scroll to a linked heading once its body has
  rendered, and report a missing heading in the dialog.
- Open document uses the Build picker across surfaces. Clear the picker on
  account, World or surface changes. Inline document inspection still closes
  when its source changes.
  Recent loads only the source catalogs needed for this World's recent links
  and active source. Pages uses the existing page list. Search and All documents
  omit extraction drafts. Load those only under Statblock drafts and verify
  publication before showing them. Scope loading and errors to the selected
  category. Reuse completed requests within the World and check the latest
  version again when deleting an open statblock.
  Keep the empty Play fork action compact and reveal
  the form when the user asks to create a fork. Show party names and assigned
  locations at a glance. Reveal move and group controls on the selected row.
- Reserve menus for occasional actions that have a clear shared purpose.
  Conversation export and diagnostics belong in Conversation options. Use
  anchored panels for inspection and avoid reintroducing generic Edit and Tools
  drawers.
- Keep the primary workspace visible and recognizable while inspecting a
  reference or object. Let users dismiss the inspection and return focus to
  where they opened it. Make an explicit action advance Play or commit a
  reviewed change. Browsing the underlying material is its own action.
  Reopening an adventure outline restores its inspected scene and viewport
  across Prep and Run. Mark the live scene separately.
- Give Graph the canvas and its immediate controls. Keep node detail and
  chronology in companion views. In Play, give the current scene and its
  decisions priority, with notes and encounter controls nearby. Plan and Play
  use the same authored content.
- Combat Tracker uses the 36px context row below primary navigation.
  Keep encounter selection, turn controls and Save in reach. Open Add combatants,
  Setup and More over the roster. The toolbar and the last row open the same
  combatant picker, even for an empty encounter. Search players, saved statblocks
  and World creatures together. Add directly and keep search focused for the
  next entry. Show pre-add overrides only on request. Add party skips players
  already present by sheet identity. Copies stay independent.
  Right-click a row or use Shift+F10 to duplicate a fresh combatant. Identify
  copies that cannot retain a player or managed sheet link as custom. Wrap turns onto a separate line on narrow
  screens. Custom systems keep their turn rules beside the roster. Embedded
  encounters retain their own controls inside the Adventure drawer.
- Keep Play’s scene arrows, scene picker, active party, and Notes in the
  toolbar. Open party setup and reference tools in anchored panels so
  the card stays in place.

Follow [ProjectionHost](../../apps/live-control-ui/src/surfaceInteraction/projection/ProjectionHost.tsx),
[document references](../../apps/live-control-ui/src/documentReference/DocumentReferenceSurfaceHost.tsx),
the [Plan and Play navigation design](../Design/DESIGN-plan-play-cards-navigation.md),
and the [Play cockpit design](../Design/DESIGN-play-current-moment-cockpit.md).

## Conversation and evidence

Use [SavedAction](../../apps/live-control-ui/src/agentInteraction/SavedAction.tsx) in the assistant reply for a verified change. Put the factual summary first, then destination links and a collapsed **View changes** disclosure. Place **↶ Undo** beside **View changes**. Wrap it below the details when expanded or space is tight. Keep the card keyboard accessible. After a lost acknowledgement show **Check Undo** on this result only. After verification show **Undone**, retain the original summary and difference, and retire the original destination links. The owner supplies the verified difference. Preserve older links without inventing missing details.

- Keep the same composer available on unsaved Build and Adventure pages.
  Show the scope in **Show context**. A World question needs no source picker
  or save prompt. For populated drafts, explain how to include an excerpt
  by mentioning this draft or the selected text. Keep page-specific actions
  scoped to an eligible target. After a requested local insertion, identify
  Undo in the editor. If the target changed, keep the answer in chat.

- In Adventure, keep Send beside the message as in Build. Enter sends the
  ordinary message. Put optional rulings and passage searches in Conversation
  options. A scene accepting citations never implies a search request.
- Lead with the reply. Keep literal quotes marked and put the source below
  the quote. Show creative alternatives as separate paragraphs without
  repeating labels. Label suggestions mixed with factual evidence.
- Use the shared conversation dock and a text-first composer. Let ordinary
  requests refer to the current page, selection, or saved artwork by description.
  Ask the user to choose a target when context leaves a meaningful ambiguity.
- **Show context** closes Conversation options and focuses the revealed panel
  so keyboard users can scroll it or tab into its controls. **Hide context**
  returns focus to Conversation options. Preserve drafts and context selections.
- Stream real answer text as it arrives. Keep progress, failures, and recovery
  legible without reshaping the composer or bouncing an open Details panel.
  Preserve the draft or saved turn and offer an explicit recovery action when
  the outcome is uncertain.
- Show **Open draft N** below a saved chat edit on every surface. Keep it
  closed until requested. Open the current numbered editor inline at full
  available width and focus the text. Opening it elsewhere in the thread
  closes the previous editor while retaining local edits. Keep Undo beside
  revision details and wrap the controls on narrow screens.
- Show **Open saved passage in [title] ↗** below a committed revision in
  the shared conversation dock. Wrap long titles on narrow screens. Open
  Build in a new tab with the saved reader expanded at the verified lines.
  Closing the tab returns to the original workspace and its unsent draft.
  When the revision has changed, explain why no highlight is available.
- Use the shared numbered citation marker in answers and Graph records.
  Show attribution on hover or keyboard focus inside the active dialog.
  Dismiss the tooltip when the passage opens so its header stays visible.
  In an opened session passage, place other citations from the same verified
  session and review below the quote. Use the original numbers with clickable
  source labels that wrap on narrow screens. Load each passage only on request.
- Show the latest linked attempt at its own place in the conversation.
  Keep earlier attempts under **Previous attempts**. Identical wording
  alone never joins messages. Opening history cannot retry a request.
- Keep **Trace** collapsed below the saved reply in the shared World dock.
  Use the same disclosure on every page. Open and close it with the summary.
  Keep keyboard navigation within the existing tab strip and let tabs wrap
  on narrow screens. Reading a trace leaves the workspace and composer intact.
- Put citations and execution details behind disclosure. Organize the trace by
  meaningful operations. Show the composed prompt and call configuration
  together when inspecting a model call. Keep credentials out of diagnostics.

Follow the [shared conversation dock](../../apps/live-control-ui/src/ui/ConversationDock.tsx)
and [conversation experience contract](../Design/DESIGN-conversation-experience.md).

## Empty, loading, and durable states

- Distinguish a blank workspace, a World with no content, loading, a failed
  read, and insufficient access. Offer the next useful action for that state.
  A failed Graph read should be identifiable even when it leaves an empty canvas.
- Place save state near Save and derive success from the durable result. Keep
  authored work visible when related reads fail. Make recoverable removal and
  permanent deletion distinct actions with clear outcomes.
- In Ingest and Graph review, show the source, affected World, and consequence of
  publication. Keep provenance available where it helps the user inspect a
  decision. Use plain workflow language on the main surface.

Follow [WorkspaceStart](../../apps/live-control-ui/src/ui/WorkspaceStart.tsx),
[DurableSaveStatus](../../apps/live-control-ui/src/components/DurableSaveStatus.tsx),
the [blank-to-Graph design](../Design/DESIGN-blank-surface-to-world-graph-canvas.md),
and the [source-to-World authoring contract](../Design/DESIGN-source-to-world-authoring-interaction-contract.md).

## Appearance and accessible interaction

- Use shared components and semantic tokens for interface roles. Keep one
  component implementation across presets. A preset can supply a different
  glyph, palette, or typeface while the control keeps its accessible name and
  behavior.
- Keep interface appearance independent of page style and saved content.
  Follow the shared preview, apply, cancel, and reset behavior. Restore the
  selected values before first paint.
- Use visible keyboard focus, descriptive names, and clear selected and
  disabled states. Verify keyboard use, focus return, and contrast in the
  affected presets.

Follow the [appearance and authored-content contract](../Design/ARCHITECTURE-surface-interaction-layer.md#appearance-and-authored-content),
[semantic tokens](../../apps/live-control-ui/src/ui/tokens.css),
and [hosted Wayfinder evidence](../Reports/REPORT-wayfinder-hosted-verification.md).

## Button symbols

- Use a shared, recognizable symbol alone when it clearly communicates the
  action in context. Save, close, and open document are examples.
- Give every symbol button an accessible name that describes the action.
  Reveal the label on hover and keyboard focus. Keep the activation area
  comfortable even when the symbol is small.
- Use a visible text label when the action needs wording to be understood,
  especially when a user must distinguish between consequential choices.

## Layout counterexamples from Play and Plan

- **Play with no session forks.** A full-width card with a heading, generous
  padding, and one Add session fork button gives an optional action the weight
  of scene content. Keep the entry action compact near the relevant scene
  controls. Give the fork editor and saved forks space when there is something
  to edit or read. Check the empty, editing, and populated states.
- **Play decisions.** A decision heading should sit directly above the choices.
  Keep the readable title and full button labels in a compact group that wraps
  at narrow widths. Reserve extra space for authored framing and consequences.
- **Adventure transport.** Keep Play, Stop and Reset with the Adventure
  toolbar’s primary actions. Play opens the Adventure’s existing run or
  starts its first run. Reset returns to the opening card of the same run.
- **Plan at an intermediate window width.** When the account button wraps
  onto a row by itself, the shared header consumes another row and pushes the
  plan down while leaving most of that row empty. Check widths around the
  actual wrap point. Keep related controls together and let secondary actions
  use an existing disclosure when space runs short. Preserve visible and
  reachable navigation, World selection, plan title, and Save.

- **Play party locations.** Keep reference search behind the visible Add
  action in each context panel. Give each character or group a compact row
  with its name, current location, and a proportionate Move control. Use
  one destination picker for the active move. Repeating full-width character
  buttons, status lines, and destination selectors makes the roster hard to
  scan. Allow long names to wrap within their own row and keep click and tap
  areas comfortable.

In these cases, judge the space a control takes in the surrounding workflow.
Check what remains visible before scrolling and keep control targets easy to
activate.

## Before handing off a UI change

1. Identify the applicable pattern and reuse its shared owner. Put a new shared
   decision in its owning contract and link it here when it applies across
   surfaces.
2. Exercise the actual interaction at desktop and narrow widths. Check keyboard
   use and the relevant blank, saved, loading, or failed states. For saved
   content, reopen it through the normal picker.
3. Give a reviewer the user’s task and normal starting page without pointing
   them to the control. Record whether they can find and finish it, where they
   hesitate, and any extra clicks that only reveal the next action. A direct
   link or component test alone cannot establish discoverability.
4. Check the neighboring surface when changing shared chrome, references,
   conversation, or appearance. Use the
   [focused visual checks](../../apps/live-control-ui/README.md#concurrent-visual-verification)
   to record proof. For performance claims, measure to usable content and keep
   cold entry, warm navigation, and saved-document opens distinct.


### Plan to Play

The Play triangle starts a session directly from the saved Plan. Keep editing
on the surface where the content is used, and offer fixes beside the relevant
content. Show save failures, conflicts, and unavailable material where they
occur. Starting Play still verifies and captures the exact saved revision.

## Signed-in Home

Lead with the woodland inn illustration and the actions **Continue [World
name]**, **New** and **Load World**. Continue remembers the workspace on this
browser for the signed-in account. Keep it above New and Load World. The two
secondary actions open one panel beneath them. New opens the naming form and
Load World opens the World list. Both start closed on Home. Escape returns focus
to the trigger. At narrow widths keep the actions together below the focal
point of the artwork and keep long lists scrollable.

### Managing lists of objects

Place search above the list and the selection actions next to it or directly
below it. Start with nothing checked. A leading checkbox selects an object
independently of opening it or expanding its children. Use native controls
and keep their focus indicators. Allow the actions to wrap below search in
a narrow panel. Keep Clear selection reachable while a filter hides rows.

Use Select shown for loaded pages and Select all matching only for a complete
result set. Show the selected total and the number outside the current view.
Review every target before a permanent World deletion. Preserve existing
conversation lifecycle rules. See the [shared selection contract](../Design/ARCHITECTURE-surface-interaction-layer.md#library-selection).

Keep Review deletion with the selection actions in the shared Library
drawer. Hide it until the signed-in owner has a selection and the service
advertises deletion. Replace the list with a focused review in the drawer.
Name all included and excluded Worlds, disambiguate identical names with
IDs, and keep shared counts per World. Show one permanent action with the
eligible count. Keep Cancel beside it, wrapping when space runs out. Escape
returns to search outside submission. Closing the Library restores the
launcher. Show pending receipt checks above search even if the original
World no longer appears.

### Rules Lawyer

Use the navbar Toolbox on every signed-in surface. Show the current rulebook and editable starters in the same panel. Enter sends, Shift+Enter adds a line. The original gavel accompanies real work only, with a text alternative for reduced motion. Treat streaming text as provisional. Numbered citations open complete retrieved passages inline. Escape closes the focused passage before dismissing the Toolbox.

Keep up to twelve recent exchanges per account, World and published edition in this tab. Clear chat removes that thread. Closing mid-request retains the question for deliberate resubmission. Send at most three supported exchanges for context. A new edition begins a separate discussion. The local operator pilot reader remains available without hosted books.

**Saved Rules** follows the selected edition. Only a cited ruling offers ☆ Save rule. Keep its question, answer and passage snapshots on this browser, scoped to the admitted account, World and edition. Reopening requires the current catalog. Clearing chat leaves saved references intact. Remove saved rule affects only the selected reference. The standalone app's saved collection is separate.

### Inspecting private model calls

Keep Copy trace in the existing attempt diagnostics on every conversation
surface. Resolve the selected attempt only on explicit demand. The copy
includes private prompts, history, provider outputs and source passages.
Never log the clipboard payload. Preserve the legacy single-attempt JSON
reader and list missing evidence in new exports.
Keep provider dispatch offsets and turn observations on separate timelines.
A receipt and usage update for one attempt describe the same call.
On an interrupted provider stream, retain only complete validated events.
Call out any omitted tail and keep the interruption distinct from a later attempt.

Saved discussion captures Responses HTTP bodies. An injected Rules-only child
may expose only prepared requests and native SDK replies.
Label that format separately from raw HTTP, retain each lookup with its
producing call and leave interrupted replies absent.

Place Explore trace beside Copy trace. Both controls wrap in narrow docks.
Open a focused full-window dialog without changing the active conversation
or editor. Default to the first step with the full sequence accessible.
Allow paste and local files inside the dialog without executing imported
markup or loading referenced resources. Escape or Close restores focus to
the trigger. Stack the inspector below the flow on narrow screens.

### Private import diagnostics

Keep Diagnostics collapsed next to the import result, outside the editable
fields. Copy trace and Explore trace share a line where space permits and
wrap on narrow screens. Warn that the trace includes uploaded content.
Players returns the owner a no-store response on explicit trace requests.
The UI keeps the extraction trace in memory until another scan, file change
or closing the review. It never includes diagnostics in saved sheet data.
Build applies the same pattern to Ask Buddy about this capture, scoped to the submitted crop and cleared on a new read.

Image generation and editing return transient diagnostics for the authorized
operation only. A guest can inspect only their own generation response.
Queue receipts, image delivery links and provider error bodies are excluded.
The raw record gives the terminal response digest and numeric dimensions
when available. Each SDK resubmission is separate from queue polling.

PDF OCR diagnostics include the exact PNG input encoded in base64 and the
returned transcription. Statblock review lists each OCR call before the
structured model request. Only an immediate same-tab transition carries the
private trace to the review. Saved reviews and URLs contain no trace.
Reopening an existing review does not repeat extraction or reconstruct calls.

In Image Studio open an image, then expand Visual reading trace. This
fetches private reader attempts on demand. Missing historical or expired
attempts show as a difference between attempts started and records captured.
Closing the disclosure drops the client copy. The reader stores a separate
versioned diagnostic per settled provider attempt in media.visual_reading,
in the same transaction as settlement. These records contain the actual
model input image. The existing asset deletion and World purge remove all
versions. Diagnostics are never used as candidate regions or map evidence.

### Trace inspection

Use the same TraceExplorer.html for the conversation panel, standalone exports
and benchmark collections. Back and Next move within one attempt. A collection
adds separate question and build selectors above the trace. Changing either
returns to the GM message. Stack the selectors on narrow screens.

Lead with the selected domain or action and its probability. Expand alternatives, history
and technical details on demand. Label routing separately from executed tools.
Show the proposed and accepted text as checkpoints, preserving the original
records. Missing provider data stays unavailable.
For edit_document, show the proposed operation and the path from that request’s
outline. Keep source selections separate. Show the benchmark revision and diff
on the reply only when the save record belongs to the same turn. A model choice
alone never establishes that the edit was applied.

For private offline comparisons the embedded JSON or file input accepts
`{"schema":"buddy_trace_collection_v1","builds":["New","Old"],"cases":[{"title":"A01","traces":[...]}]}`.
Each row holds one ordinary trace export per build in the stated order.
Keep campaign data local. From apps/live-control-ui run
`node tests/traceDomain.mjs` for the responsive and navigation checks.

In Step through, keep adjacent retrieval rounds together. Show the included
source annotations per batch and their inclusion probabilities immediately.
Keep other options and model details expandable. A vote is neither a read
nor a citation. Preserve the individual calls in Models and Full flow.

### Encounter time

Use the same **Place in time** dialog beside the encounter name in Combat
and in Play preparation. Open the timeline list only on demand. Show the
campaign and session in one compact control after placement. Start with
**During session** when the exact position is unknown. Reveal the event
picker only for relative placement, and the prior inventory cutoff only
when the GM opts in. Keep the dialog inside the viewport on narrow sheets.
Preparing a reusable scene does not claim a point in time.

### Standard actions on the character sheet

In a placed Combat encounter, put a collapsed Standard actions disclosure
immediately above Attacks. Keep current allowances in the sheet navbar.
Read the pinned turn on demand. Put alternate costs beside the same
action and route weapon and spell selection to the existing sheet lists.
Players keeps the printed reference and has no live spending controls.

Use the sheet's small anchored action dialog. Show just the current
choice and the observations needed to resolve it. On narrow screens wrap
the compact text actions and keep the dialog inside the viewport. Escape
or × dismisses without spending and returns focus to the invoking action.
Keep initiative and the open sheet in place after settlement. A ready
trigger is a GM observation, never a spatial inference.
