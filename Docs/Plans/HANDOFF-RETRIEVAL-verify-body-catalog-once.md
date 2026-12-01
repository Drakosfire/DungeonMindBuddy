# Verify each captured body catalog once per read batch

ACTIVE serial successor to #5288, at `52eda977e54764b43b080af861d581b9e75d72ea`.
The active shared retrieval goal authorizes deleting repeated catalog
reconstruction across sections from the same authorized body. Scope is the
native corpus selectors, the App grouped observation owner and its existing
fixture, and this handoff.

Reuse the validation result only within one observation command and only for
an identical catalog digest and exact text. Public standalone selectors still
verify the catalog on each call. Keep each granted extent, unavailable and
invalid-body outcomes, group ordering and rollback, and exact replay checks.

Qualify grouped exact, corrupt and rollback cases, plus ordinary Build's
checkpoint and exact passage reopening with one disposable App clone.
