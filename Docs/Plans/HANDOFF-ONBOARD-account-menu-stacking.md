# ONBOARD: Keep the account menu above surface controls

Status: DELIVERED as a serial follow-up to [#5645](https://github.com/Drakosfire/DungeonMindBuddy/pull/5645), merged and deployed at `7d07524e2737485490b485fa45468a0dcb29ae69`. [#5646](https://github.com/Drakosfire/DungeonMindBuddy/pull/5646) merged as `e9ab29d85a41174d8b5c11d18ebf949165a5e2aa` and was [deployed](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47019060848).

The initial production smoke found Sign out behind the toolbar, whose stacking level is 30. The repair raises the navigation only while its account menu is open. A focused fixture and the deployed Play surface both showed Sign out as the pointer hit target at desktop and 320px. Live keyboard navigation reached Sign out with Tab and returned focus to the summary on Escape; no sign-out was performed. Independent review approved the exact fix head, and the deployment's staged/live receipts and readiness checks passed.
