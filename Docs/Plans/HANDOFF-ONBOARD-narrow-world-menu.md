# ONBOARD: Keep the World menu anchored on narrow screens

Status: ACTIVE under the user's navigation readiness goal. This serial slice starts from `origin/main` after #5580, on branch `codex/world-menu-narrow-anchor`. The write set is this handoff and the compact navigation stylesheet. There is no API, persistence, or World data change.

At 320 pixels, the deployed World menu appears at a fixed position above and over its trigger and the primary navigation. Anchor it below the World controls and constrain it to their width so it stays on screen. Long names must wrap, the menu must remain scrollable, and keyboard dismissal must continue to work. Verify the rendered menu and keyboard behavior at narrow widths, including a long World name; independently review the exact head before merge. The separate signed-out Sizzek and empty-World graph gaps remain outside this slice.

Local browser evidence: Vite 6.4.2 on Node 24 with an isolated mock catalog, at 320 × 700 and 390 × 700, showed the menu below its trigger with a long name wrapped within the viewport. Escape closed it and returned focus to Choose World at 320 pixels. A 19-World catalog scrolled to its final entry at 320 pixels. This is not a screen-reader or production-release verification.
