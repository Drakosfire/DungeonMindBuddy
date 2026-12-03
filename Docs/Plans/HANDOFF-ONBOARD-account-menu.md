# ONBOARD: Make account navigation consistent

Status: DELIVERED under the navigation-readiness goal. [#5645](https://github.com/Drakosfire/DungeonMindBuddy/pull/5645) merged as `7d07524e2737485490b485fa45468a0dcb29ae69`. The live smoke exposed an account-menu stacking regression; serial follow-up [#5646](https://github.com/Drakosfire/DungeonMindBuddy/pull/5646) repaired it and was [deployed](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47019060848).

Previously, opening the unstyled account disclosure increased the height of the header and Escape left it open. The change styles the existing account control in the shared navigation, places its menu without reflowing the header, and closes it on Escape with focus returned to the summary. It preserves native disclosure behavior and the existing sign-out guard, request, failure alert and modal.

Focused tests passed for Escape, focus return, sign-out failure and the unsaved-PDF sign-out guard; both exact heads received independent review. On live Play after the repair, Sign out was the pointer hit target above the loaded toolbar at desktop and 320px. Tab reached Sign out and Escape returned focus to the account summary. Sign-out was not invoked during the production smoke. This does not implement the planned global keyboard-help mode.
