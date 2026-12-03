# ONBOARD: Place World controls before secondary actions

Status: DELIVERED in [#5676](https://github.com/Drakosfire/DungeonMindBuddy/pull/5676), merged as `43472c882d7cd538516a452be12e561108a6820a` and [deployed](https://github.com/Drakosfire/DungeonMindBuddy/actions/runs/47037425714).

The World selector now precedes Trash in the DOM and keyboard order. Four focused navigation checks passed and independent review approved the exact head. At 320px on the live trial World, Create World and the switcher shared a row, while Trash and Browse graph shared the next row; the document had no horizontal overflow. The World menu opened, Escape returned focus to its switcher, and Tab reached Trash. No World was created or switched. The live smoke covered a selected long World name, not a fresh no-World or short-name session.
