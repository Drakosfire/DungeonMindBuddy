# ONBOARD: Name the first World choice

Status: ACTIVE under the navigation-readiness goal. Serial successor to the shipped navigation and chooser work, based on fetched `origin/main`; branch `codex/world-chooser-label`. Write lease: World selector label, affected focused tests, and this handoff. No API, auth, selected World, or navigation behavior changes.

On the deployed header with no World selected, the visual label is only “Choose” and the accessible label says “Switch World: Choose”. Show “Choose World” and expose “Choose a World” for that initial state. Preserve the selected World name and its switch label, error state, list request, focus, and creation behavior. Verify the no-World and selected-World states, chooser interactions and keyboard order, and narrow layout; review the exact head independently.
