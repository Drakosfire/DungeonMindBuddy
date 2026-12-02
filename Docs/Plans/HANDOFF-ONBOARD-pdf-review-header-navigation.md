# ONBOARD: Protect PDF review from header navigation

Status: ACTIVE under the navigation-readiness goal. Serial successor to #5577, based on fetched `origin/main`; branch `codex/pdf-review-header-guard`. Own compact-header primary link handling, the shared primary-navigation target calculation, the existing mounted PDF/World test file, the guard's explanatory comment, and this handoff. Open #3664 changes `BuildSurfacePage.tsx`, outside this write set. No API, auth, schema, or World data changes.

When a PDF statblock review has unsaved edits, a same-tab primary header link that would leave the review must use the review's existing discard confirmation. Cancel keeps the review and URL; confirming permits navigation; saving removes the prompt. A no-op link and modified/new-tab gesture must not prompt. Extract the existing navigation target decision without changing its semantics so the guard only runs when navigation would occur. Verify the mounted review and actual header together, existing navigation behavior and the already-shipped World chooser guard, then obtain independent exact-head review.

This slice covers primary header links only. World chooser changes are covered by #5577. Browser history, reload, sign-out, other controls, and pending or failed persistence of ordinary Build drafts remain separate boundaries and are not claimed protected here.
