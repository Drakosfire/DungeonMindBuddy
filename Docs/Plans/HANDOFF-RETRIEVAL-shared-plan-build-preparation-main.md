# Reconcile shared Plan and Build preparation to main

ACTIVE under the production shared retrieval goal. Serial successor to #5405
on `main` at `577fb629e8a268fcfda67b75660b73ecb9b0da24`. Isolated branch
`codex/shared-plan-build-preparation-main` owns the existing preparation helper,
the deferred Plan callback, pending Build source preparation, and the two
ordinary route fixtures in this PR. The equivalent composition landed on the
release branch in #5394 and #5396.

Share deferred source and optional Graph preparation for ordinary Plan and
pending Build. Preserve main's Build coverage and missing-target behavior,
both surfaces' settled authority and recovery, and existing trace boundaries.
Keep selective Plan and explicit already-bound requests on their existing
paths. Main's Play preparation is eager and needs a separate receipt and
runtime port before it can use this helper.

Compare the focused source-required Build and Plan routes and anchored Build
against the exact parent. Verify one shared preparation per fresh source
settlement, no preparation for the anchored Build control, and exact citation
reopening. Check Build reopening and stale claim or changed access refusal
through the existing preparation owner. Existing production acceptance gates
apply to the integrated candidate.
