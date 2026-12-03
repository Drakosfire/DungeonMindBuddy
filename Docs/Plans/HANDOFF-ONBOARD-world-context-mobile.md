# ONBOARD: Preserve World name space on narrow screens

Status: DELIVERED in [#5674](https://github.com/Drakosfire/DungeonMindBuddy/pull/5674), merged as `596f1c4139bd546cb8fb904f094bc84998025b80` and [deployed](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47036216237).

After the **World:** prefix initially left only one letter of a long name at 320px, the selector group was allowed to wrap. Independent review approved the exact head. A local fixture with Trash and the World controls showed approximately 75px for the name and no horizontal overflow; the same measurements were observed in the live trial World. The prefix, arrow and full accessible name remained present; the World menu opened and Escape returned focus. The initial live session check reported authentication unavailable and succeeded on retry. The live smoke did not switch Worlds or separately inspect a short name.
