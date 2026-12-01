# Preserve explicitly requested sources in opening-session offers

SETTLED on main by #5322 at `def1b769a18ecfdbaf1f61db984e97d1ae7aa48a`; this mainline lease is released. The serving port and production outcome remain separate. The original assignment was ACTIVE under the user's recovery-through-production objective. Branch
`codex/opening-session-explicit-sources` starts from `origin/main` at
`ea7cd997fa55cc9e7140b98dc73e318ad67308e5`. This is the main-owner correction
for review findings on serving port #5321 of merged #5177. This owner uses the
existing checkout serially; the separately based serving port must be reconciled
with the final main correction before delivery. Merge this main correction
before updating the serving PR; re-anchor both and obtain fresh exact-head review.

Outcome: initial opening-session offers prefer early verified recaps, while a
later source explicitly named by its exact label or already opened by the user
remains visible through subsequent selected-keyword filtering. Existing hard
cutoffs, admission, evidence, and broad expansion remain authoritative; no
character, World or model-specific rule is introduced. Unknown or stale source
metadata must not silently become evidence.

Write scope: this handoff; `apps/live_control_server/services/native_source_candidate_scope.py`,
the opened-reference and keyword filtering regions of
`apps/live_control_server/services/corpus_source_navigation.py`, and
`tests/test_native_source_candidate_scope.py`. The parked #5250 hybrid lane
has no changes in these files; no other source, provider, UI, schema or deployment
work is included. Test the real navigator for ordinary, named, opened, and
mismatching selected-keyword cases, hard cutoff and expansion; compare the
old behavior, inspect the exact cumulative diff, and obtain independent review.
This source offer is not proof of real-provider selection or a production answer.
