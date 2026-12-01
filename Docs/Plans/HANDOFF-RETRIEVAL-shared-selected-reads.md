# Shared application of selected corpus reads

ACTIVE serial successor to #5260, based on serving source
`47c110cbbd713a05746da1b192e8766d52d72bba`. Authority is the active unified
retrieval goal. The lane is `codex/shared-retrieval-selected-reads` in
the existing isolated unified-retrieval-offers checkout.

Build, Plan and Play send the controller's ordered corpus work to the same
executor. This deletes the two driver loops, the Plan/Play batch-head map
and consumed-handle set, and the old batching-only helper. The executor
passes consecutive reads to the existing navigator, keeps metadata and
surface-owned reads in their former order, and forwards recoverable source
errors under the caller's existing policy. Claim and checkpoint owners,
explicit and saved sources, Rules lookup, and provider wire formats remain
with their existing boundary owners.

Write set: this handoff, `native_retrieval_runtime.py`, `plan_jev_driver.py`,
and focused coverage of ordered selection and recovery if needed. Draft
#4580 touches the driver on main in its distinct expansion scope, and
serving-source #5253 does not touch these files. #5250 and #5258 stay parked.

Qualify selected source and citation reopening through ordinary routes,
including mixed Graph and corpus selection and Stafl final-observation
recovery. Reuse existing provider-free tests and one disposable App clone
with verified teardown. Final cross-surface loop qualification, renderer
adoption and the 15-question acceptance cohort are subsequent work.

A provider-free comparison against the predecessor executor used 61
acknowledged selections from the retained Plan and Build Q13 and Build Q14
captures. Corpus batches and the order of intervening non-corpus selections
matched for every recorded selection.
