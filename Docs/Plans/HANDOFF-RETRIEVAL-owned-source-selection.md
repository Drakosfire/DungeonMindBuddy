# Reuse the owned source selection

ACTIVE serial successor to #5264 at serving base
`ef0eb025ddefdd039abc5b3cdc7187650fa5ce4e`. The active unified retrieval
goal authorizes this slice. Branch `codex/owned-source-selection` uses
the existing isolated unified-retrieval-offers checkout. Open #4550 and
#5253 do not touch this session owner.

Write set: this handoff and `native_plan_session.py`. Remove both session
getter calls through the external running-turn owner. The session already
owns a validated committed execution and holds its lock. Resolve the current
controller from that execution using the same request, outcome and surface
checks. Both getters still fail on stale or unsettled selections and return
only detached coordinates or an exact coverage decision. External entry,
claim guards, source access checks, read appends and recovery keep their
existing boundaries.

The retained Build Q04 last ballot had 51 passage handles. On its exact
retained prefix, repeating the previous coverage and catalog lookups took
9.85 seconds. Reusing the guarded owner returned equal results in 4.2 ms.
Across 13 retained cases and all sampled section-bearing ballots, the median
coverage-lookup subtotal was 1.42 seconds before and 0.6 ms after guarded
reuse. These are provider-free component measurements drawn from the
`merged-build-15.6cpaIs` capture, not end-to-end speed claims.

Run focused exact section readback, checkpoint interruption and Stafl
recovery through ordinary routes. Reuse one disposable App clone and verify
teardown. The full baseline on the predecessor returned 15/15 writer-ready,
67/72 Gold, and 3,075 reopened citations at a 34.29-second median. Coverage,
candidate volume and additional controller calls remain separate from this
change. The unified retrieval goal remains open.

The patched session getters were also compared directly with the
predecessor getters on the validated Q04 prefix. The 51 coverage results
and 15 detached catalogs matched exactly. The same component workload
fell from 9.75 seconds to 4.29 ms. Both patched getters rejected a sealed
session.

Four focused provider-free ordinary cases passed. They cover Build's
exact source checkpoint, interruption after an observation, Stafl recovery
after the last observation, and Plan's prospective final-read frontier.
The disposable App clone was removed.
