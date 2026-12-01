# Serve the merged opening-session source selection

ACTIVE under the user's recovery-through-production objective. Branch
`codex/serving-opening-sessions` starts from serving release
`b7f6eebb270d2be3f60f93d917eb5d03d4ce9185`. Port the already-merged main
change #5177 (`534d5c8137db150ea58197c920efd2f405b62a7c`) into the serving
line. The serving manual-retry draft #5293 has the same base and no overlapping
source-candidate files; this owner uses the existing checkout serially. Deliver
this serving slice first, then reconcile/rebase #5293 on its actual release
revision and requalify it before the remaining recovery stack is ported.

Outcome: a request for the first several sessions offers verified opening recaps
before known later recaps, while preserving the existing reversible expansion
and source/evidence authority. It must remain general to campaign/session
requests; the named dogfood question is a regression example, not a rule keyed
to that character or World. This is an initial source-offer hint, not evidence
that a real model actually reads or cites the right passages.

Write scope: this handoff, `apps/live_control_server/services/native_source_candidate_scope.py`,
only the opened-reference collection in `_scoped_offers` in
`apps/live_control_server/services/corpus_source_navigation.py`, and
`tests/test_native_source_candidate_scope.py` for the #5177 port and owning
regression tests. No ranker, shared native execution, provider prompts,
frontend, schema, live data or deployment config. The parked #5250 hybrid lane
does not change these files; it retains its separate retrieval integration.

Verify the exact cumulative serving diff, existing candidate tests including
positive/negative scope, stale/unknown metadata and reversible expansion, and an
ordinary source-navigation boundary where feasible. Obtain independent review of
the exact head and required checks. Before delivery, re-anchor the actual live
parent and prove compatibility with its source owner, preserve existing rollout
and rollback safeguards, and run the signed-in early-session workflow. A green
scope helper does not establish a complete answer or deployment.

## Review correction and main reconciliation

Independent review of `2574f7e0a7fd76ce50fcd0e961e95e1282c4dc79` found
that the merged main hint can hide a verified later recap explicitly named by
its source label or already opened by the user. This serving slice must preserve
those explicit sources in the initial offer, keep unknown/stale sources and
reversible expansion, and test the actual navigator for named and opened cases.
The correction belongs on main as well: follow this serving change with a serial
main correction based on current `origin/main`, then independently review and
reconcile the serving port against that final merged source. No model, character,
World, or invented source authority may determine the rule.

The actual navigator currently collects opened authored-source references only
when no search is present. For opening-session questions, collect those same
existing admitted references even when a search is present, solely so explicitly
opened later material remains visible. Leave other query behavior unchanged.

## Main correction reconciliation

Main correction #5322 merged as `def1b769a18ecfdbaf1f61db984e97d1ae7aa48a`
after exact-head review and passing GitHub inventory and frontend-discovery
checks. The serving candidate retains the same candidate-scope implementation;
its source test file has an additional serving-specific actual-offer witness.
The surrounding navigator differs between lineages, so reuse the main evidence
only for matching behavior and independently review the cumulative serving diff.
The current release branch is `b7f6eebb270d2be3f60f93d917eb5d03d4ce9185`;
verify the actual live receipt, rollback compatibility and current release parent
before publishing. Source-offer success does not establish the production answer.


## Joined blank-page source witness

The existing #5261 blank-page test is extended with one fictional source-backed
first-sessions request. It exercises the actual editor capture/apply bridge,
ordinary authenticated HTTP owner with scripted model decisions, retained exact
source citation and reopening, and page save/reopen. This adds only the focused
`tests/test_native_build_work_view.py` case to the serving slice's write scope;
#5261 is merged, and the adjacent #5260 harness remains read-only. It does not
prove real-model selection, multiple-session coverage, or signed-in production.
The separately tested #5321 source offer still owns ordering and expansion.
