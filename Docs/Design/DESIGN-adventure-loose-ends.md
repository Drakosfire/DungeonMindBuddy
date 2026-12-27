# Loose ends in Adventure

A GM can open **Loose ends** from any Buddy workspace's **Toolbox** after
selecting a managed World. This includes Build, Adventure Prep and Run, Combat,
and the shared Toolbox on other workspaces. The ledger opens on the list for
that World over the current workspace. On a narrow screen, open a record and
use **Back to list** to return to the search and filters. Closing the ledger
returns focus to the Toolbox or its Loose ends entry.

## Manual tracking

A new loose end starts in Tracking. Give it a title and optionally add the
people involved, a scope label and a description. Scope labels are searchable
GM annotations. World membership and ownership determine access. Set a record
aside, dismiss it, or close it with a reason. Reopen closed and dismissed
records. Track a set-aside record to return it to Tracking.

Evidence added by hand includes a source label and a GM-supplied excerpt.
Buddy shows the excerpt separately from the description. Split a bundled record
by editing the part that remains and creating a separate part in the same
operation. The original retains its evidence and the two histories link to each
other. Merge into the record you want to keep. The destination retains its
decision and wording, carries forward the source's evidence, and links to the
source history. A merged record stays readable from its history link and from
the Merged status filter.

## Private card cues

On a saved Adventure card in Prep, open **Loose end cues** and pin a record.
Add an optional reminder for this card. In Run, the same cue appears on the
card from the session's admitted Adventure. A cue belongs to the card's stable
identity and is private to the GM. Use the remove button on the cue to unpin it.

The cue and the thread's tracking status have separate lifecycles. Closing a
record keeps its cue available on the card. Removing a cue keeps the ledger
record and its decision history available. The
[scene-pin check](../../tests/application_state/test_loose_end_scene_pins_http.py)
covers both surfaces and verifies that a card with the same ID in another
Adventure has its own cues. The permanent deletion preview counts the
Adventure's cues and requires another review after a cue changes.

## Find loose ends in saved recaps

In the ledger, open **Find loose ends**. Each campaign shows how many current
saved recaps have been fully scanned. Expand **Saved recaps** to check individual
revisions. A changed recap or a recap scanned only through an earlier passage
shows **Needs scan**. Choose **Scan recaps** to look for loose ends in a campaign
with unread revisions. Buddy reuses compatible reads of earlier recaps when
checking for later outcomes. Use **View findings** or **Resume scan** on the
campaign to return to its widest saved scan. Opening the tab only checks scan status.

Use **Advanced scan** to choose your own ranges, check campaigns together in
play order, or stop at a passage. Enter a campaign ID to review a range without
any saved recaps. Choose a recap in the final session and paste its last exact
passage to end the review there. The passage must occur once in the selected
saved revision. If the order changes the final session, choose a passage in
the new final session or select its full session explicitly. **Review selected
recaps** shows included excerpts, sessions without a saved recap, and sessions with more than one account whose
relative order is unknown. When a passage sets the cutoff, other accounts of
its session stay outside the review until their relative order is established.

Coverage uses committed pages designated as recaps in the selected World.
Each included excerpt names its saved revision. The reviewed text ends at
the chosen passage. The [mounted cutoff checks](../../tests/application_state/test_loose_end_history_scope_http.py)
cover ordered campaigns, gaps, foreign Worlds, player access, stale revisions,
and exclusion of drafts, standalone planning pages and text beyond the cutoff.

## Historical discovery

In **Advanced scan**, choose **Scan selected recaps** after reviewing the scope.
You can also ask a historical question here. Buddy reads each included saved revision through
the selected passage, then checks related observations in campaign order.
The scan shows progress and a provisional observation as recaps are read.
Buddy runs an explicitly started scan on the server and the panel checks saved
progress. Closing the panel or navigating away leaves the scan running. After a
Buddy restart, **Resume scan** continues from the last committed step. Timing
depends on the number of unread recaps and how long the evidence takes to
compare. Checking outcomes can continue after every recap is marked scanned.
Resume continues with the next unread recap, synthesis, or review of proposed
connections. When a finding combines observations, Buddy checks the exact saved
lines in a separate step before showing the finding. An unsupported connection
can leave individually recorded leads visible, with the outcome uncertain.
An invalid evidence repair or account comparison leaves that finding unverified
while Buddy saves other findings whose evidence checks passed.
A new question can reuse observations for the same saved revision, included
text, and extraction configuration. Open a finding's evidence to see its exact
saved lines. Buddy lists later in-scope evidence separately and checks its
order before marking a finding fulfilled, partial, or cancelled. Compared
accounts show the claims, exact evidence for each account, and what supports
or leaves doubt about their connection. Where the accounts may describe
different people or moments, Buddy leaves the distinction open for the GM.

An analysis uses the reviewed revisions and cutoff. Buddy verifies the source
scope when processing and before reopening the result. Review an advanced
scope again if a recap changes or is withdrawn. Historical findings are saved
separately from the ledger. GM decisions use the ledger controls.

## Contextual opportunities

Open **Opportunities** in the Adventure ledger and describe what is coming
up, or choose **Find opportunities** on a saved card in Prep or Run. Buddy
uses the saved scene when selected, open tracking records and relevant
observations from the latest completed historical scan. A past award or
ordinary encounter can suggest a callback even if nobody tracked it.
Buddy derives related search terms from the question and scene before it
selects relevant private records for the suggestion.

Each suggestion gives a reason it fits the current context. **Recorded
evidence** opens exact saved recap lines. **Prep idea** is a proposal for play.
Pin an idea as a cue on the selected card or track it as a ledger record.
Both actions are explicit. Pinned ideas appear on the same card in Prep
and Run and can be removed from either surface.

Ask Buddy from the Adventure conversation for ways to bring back past
events, objects or loose ends. Buddy uses the admitted saved scene when
there is one. The reply labels recorded evidence and proposed preparation.
Choose **Pin to card** or **Track in ledger** from the reply to save that
one idea. Undo removes the independent cue or dismisses the new tracking
record if it still has its original version.

## Authority and verification

[Buddy application state](../../src/application_state/README.md) owns the
World-scoped ledger. The
[Adventure route](../../apps/live_control_server/routes/loose_ends.py)
requires a local GM or a signed-in hosted World owner. Each write stores the
change and its decision history in a single transaction. The last-seen version
prevents stale edits. The ledger reads and writes its own App-state tables.
World facts use the existing Graph authoring workflow. Permanent World
deletion counts loose ends in its preview. A later ledger change requires a
fresh review before deleting the World.

The [mounted HTTP checks](../../tests/application_state/test_loose_ends_http.py)
exercise PostgreSQL persistence, a fresh application client, two Worlds,
a player with World access, request-origin enforcement, stale writes, evidence,
and split/merge history. Use the
[disposable fixture website](../Runbooks/RUNBOOK-local-play-dogfood.md#disposable-fixture-website)
to verify Adventure entry, reload, and keyboard and narrow layouts.

## Saved recap review

Open **Adventure → Loose ends → Recap review** to enable automatic review
for the World. The switch authorizes the configured AI provider to read
newly saved recaps, relevant saved recap observations and private ledger
context. An enabled World queues a review when committed recap intake makes
the revision eligible. Existing recaps are available to historical discovery.
Pausing stops dispatch and retains the review queue and GM choices.

The worker can reuse a full, exact-revision read from historical discovery.
It compares the newly saved account with earlier available observations from
the same campaign and private World ledger cards. The review attributes each
change to saved lines. Historical discovery remains the ordered way to
review multiple campaigns and apply an explicit cutoff. Plans and skipped
activities alone cannot support an outcome. If evidence is partial or
accounts disagree, the review preserves the distinction and asks for a GM
decision. A conflicting account and an independently evidenced partial
delivery can appear together. Buddy separately checks proposed partial
outcomes against the exact saved lines. Proof that only samples were shown,
with no delivery, appears as a correction instead of partial fulfillment.

A GM can track an edited suggestion, link it to an existing card with a
review note, or dismiss it with a reason. Linking records the review in the
card's decision history and preserves its tracking status. The review
queue also retains the GM's earlier choices after a recap revision. A
suggestion with superseded supporting evidence asks for fresh review. Replays
reuse the saved work identity. A new revision can surface fresh evidence and
retains the prior decisions. The worker has no World Graph write path.

Use the [mounted recap checks](../../tests/application_state/test_loose_end_recap_review_http.py)
to verify the queue, pause, revisions, replay, exact evidence, private
review, correction and authorization. Use the disposable fixture website
to verify the automatic worker and the narrow Adventure workflow.

## Delivery

Manual tracking and private card cues establish Buddy's GM workflow.
The scan establishes the ordered, cutoff-bound source scope.
Historical discovery uses its revision-pinned evidence. Contextual opportunities use that evidence and the
scene in view. Saved recap reconciliation reuses the historical evidence
pipeline and presents changes for GM review.
