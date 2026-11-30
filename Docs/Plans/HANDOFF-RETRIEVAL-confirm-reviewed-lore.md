# Confirm an exact reviewed lore page without reacquisition

ACTIVE under #5188. Port merged main #5195 to the serving branch after
[producer #5230 went live](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/46381699856)
at `420116c6e931`. The serving probe found the exact citation body reopened
inside confirmation. This slice changes the existing lore-page confirmation. Confirm the displayed revision, the
principal's review receipt and its existing citation selectors. Check current
access to those exact evidence IDs through Core's metadata owner and persist
the existing page/confirmation receipt. Clicking a saved citation independently
reopens and verifies source bytes. No schema or provider changes.

Write set: this brief, the lore confirmation route and App owner, the native
citation and source-access services, ordinary Build confirmation coverage, and
the affected action-catalog entry. Verify stale and unopened reviews, denied
source access, one save, no source-search or body-open invocation in
confirmation, exact reopen, and idempotent retry with local fixture data.
