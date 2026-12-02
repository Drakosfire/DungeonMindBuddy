# ONBOARD: Distinguish opening a World from failure

Status: ACTIVE under the user's navigation readiness goal. This serial slice starts at `origin/main` on `codex/world-selector-loading-state`. Its write set is the World selector, its existing focused test file, and this handoff. It does not change World admission, data, or error handling.

In production, selecting Sizzek briefly showed "Unavailable" while its World was still opening. Show an opening state instead, retain the selector's ability to choose a different World, and retain the unavailable state and retry path for an actual error. Verify the transition at the selector boundary, including failure, and independently review the exact head before merge.

Local evidence: two focused selector tests passed for opening-to-ready and failure-to-retry. A browser check with a delayed isolated lookup showed "Opening World…" followed by the resolved Test World; a missing lookup showed the unavailable state and retry. The local check used Node 24 rather than the declared Node 22 runtime. Production verification remains to be done after release.
