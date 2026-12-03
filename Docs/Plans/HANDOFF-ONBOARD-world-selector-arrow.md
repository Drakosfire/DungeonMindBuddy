# ONBOARD: Keep the World switcher recognizable

Status: DELIVERED under the navigation-readiness goal. [#5667](https://github.com/Drakosfire/DungeonMindBuddy/pull/5667) merged as `0ccce57dba070f6abe8a30a9009d476b1a55bd86` and was [deployed](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47033154126).

The World switcher now truncates long names without hiding its dropdown arrow and keeps the complete accessible name. Four focused chooser checks passed for no selection, loading, unavailable/retry and selected World; independent review approved the exact head. On the live trial World, the arrow was visible at desktop and 320px, and the menu opened and closed with Escape. No World was changed. The long-name layout was also checked in a local fixture; a short name was not separately checked in the live smoke.
