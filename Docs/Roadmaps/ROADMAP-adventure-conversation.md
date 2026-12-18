# Adventure conversation parity

Active · 2026-12-18 · Buddy conversation owner

A GM should be able to use the same conversation in Build and Adventure.
Adventure supplies the work in view, the permitted actions and the destination
for approved changes. Homebrew play must work without a published book.

## Baseline

A signed-in two-turn check on a saved card found a permanent source lookup
instruction and three submission options. Ordinary Send did not inject the
lookup prompt. A local question returned the whole quoted block after four
controller calls and one writer call. A creative follow-up correctly resolved
the object and took one controller and one writer call. The last writer
response markers were 9.5 and 4.1 seconds. These different requests do not
establish a speedup. Build reopened both turns with prose and collapsed
citations. Compare full and lightweight history before attributing the
difference to the surface.

Keep the [World host](../../apps/live-control-ui/src/agentInteraction/WorldAgentConversation.tsx)
and follow the [shared lifecycle design](../Design/DESIGN-unified-world-conversation.md).
Separate scene focus, edit authority and citation placement. Preserve original
turn identity and saved evidence across changes to the current workspace.

## Serial delivery

1. **Composer.** Use Build’s text box and single Send in preparation and play.
   Remove the always-visible research instructions. Keep lookup and rulings
   available on demand. Check Enter, Shift+Enter, click, disabled states,
   keyboard focus, explicit lookup and an ordinary message with no book.
2. **Answers.** Lead with readable prose, preserve lists and intentional
   quotations, and expose citations and trace on demand. Keep proposed ideas
   distinct from saved facts. Verify the same answer live, reopened, expanded
   and after reload. Preserve review actions and original citation targets.
   Verify both stages signed in on production before proceeding.
3. **Retrieval.** Prefer sufficient visible draft or scene context for local
   questions and avoid forced research for brainstorming. Use World facts,
   rules and books when appropriate. Verify supported paraphrases, conflicts
   between a book and local edits, missing evidence and explicit quotations.
   Compare matched Build and Adventure prompts, reads, provider calls, costs,
   time to first readable text and settlement, and answer correctness.
4. **Authoring.** Brainstorm from blank work, revise selected content, apply
   the second of two ideas and propose linked scenes and choices. Use Build’s
   review flow with exact draft and revision checks. Preserve unrelated text,
   links, notes and encounters. Test dirty work, first save, cancel, stale
   targets and duplicate apply. Validate linked changes atomically.
5. **Session continuity.** Carry the chat through start, inspection, note
   edits, forks, stop and return. Distinguish inspected and active scenes,
   player-safe narration and GM secrets, and session changes and prep.
   Keep history and composition available during recovery. Offer explicit
   alternatives when context is unavailable. Verify no implicit prep edits,
   no accidental advancement and no resend on reload.

## Evidence

[Composer #7591](https://github.com/Drakosfire/DungeonMindBuddy/pull/7591)
merged after eight focused cases, both TypeScript checks and independent
review. [Answer presentation #7594](https://github.com/Drakosfire/DungeonMindBuddy/pull/7594)
shipped with it in [production](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50362106178).
Signed-in prep showed one Send and optional research under Conversation options.
Shift+Enter inserted a newline. Enter and click each sent once. Attribution
opened below the quote. Two brainstormed alternatives remained a list across
reload. A second click on reloaded sources was fixed in
[#7597](https://github.com/Drakosfire/DungeonMindBuddy/pull/7597) and verified
on [the serving branch](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/50366278530).
The test chat was removed. Session and explicit research dispatch were tested
at the host boundary. Live session testing remains open.

The local factual question still took four controller calls and one writer
call. Its first decision saw only the surface and user message. For stage 3,
first accept the new scene scope on read, then enable it only for a submitted
scene. Retain the separate exact-selection decision. Verify direct answers
and requests requiring outside evidence separately before claiming savings.


For each stage record focused checks, independent executable review, merge,
release and signed-in browser outcomes in its PR. Link results here as stages
land. Use disposable test chats and verify cleanup. Record missing coverage
and remaining decisions before closing a stage.
