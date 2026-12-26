# Loose ends in Adventure

A GM can open **Loose ends** beside the Adventure Toolbox in Prep or Run. The
ledger opens over the current workspace. On a narrow screen, open a record and
use **Back to list** to return to the search and filters. Closing the ledger
returns focus to its launcher.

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

## Delivery

Manual tracking establishes the records and decisions. Private scene cues
follow in Prep and Run. Ordered, cutoff-bound historical discovery supplies
revision-pinned evidence. Contextual opportunities use that evidence and the
scene in view. Saved recap reconciliation reuses the historical evidence
pipeline and presents changes for GM review.
