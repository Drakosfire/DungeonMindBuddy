# Reuse the locked retrieval append input

ACTIVE serial successor to #5284 at `ceff4c04516ee5d325b7e2b7aaa68d755818479b`.
The active shared retrieval goal authorizes deleting the second execution
reconstruction at the shared event and pending Build checked append
boundaries. Scope is the App append methods, existing Plan session override,
its existing test transport, and this handoff. #5241 remains parked.

These callers already hold the turn lock and retain the reconstruction used
for prospective validation. Reuse that transaction-local input for checkpoint
persistence. Keep the prefix comparison, locked image guard, live SQL claim,
attempt and revision checks plus existing access rechecks. No state is reused
across transactions. Other callers retain their established read.

Qualify the existing ordinary Build source checkpoint, terminal Stafl
recovery, and automatic Play source selection cases on a single disposable
App clone. Retain checkout, teardown, and readback evidence. No new provider
calls are needed for this deletion.
