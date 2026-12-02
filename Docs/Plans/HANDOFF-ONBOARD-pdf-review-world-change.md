# ONBOARD: Protect PDF review during World changes

Status: ACTIVE under the navigation-readiness goal. Serial successor to #5574, based on fetched `origin/main`; branch `codex/guard-world-switch-pdf-review`. Own the World chooser's change guard, PDF statblock review registration, focused mounted tests, their CI classification, and this handoff. Existing #3664 changes `BuildSurfacePage.tsx` and does not own these files. No API, auth, schema, or World data changes.

An unsaved PDF statblock review is held in memory and can be unmounted by changing or creating a World from the shared chooser. The chooser must stop before changing Worlds or starting creation while that review is dirty, tell the user to save the draft, and proceed once it is saved. If the review becomes dirty while creation is in flight, retain the review, report that the World was created, and do not navigate away. Preserve account-change, retry, request and selection guards; registration must clean up on unmount. Verify the real mounted review and chooser together, including the in-flight race and save-then-switch; independently review the exact head.

This slice protects the chooser boundary only. Other surface navigation, browser history, closing or reloading, and pending or failed persistence for ordinary Build document drafts are separate boundaries and are not claimed as protected here.
