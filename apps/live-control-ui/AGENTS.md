# Buddy frontend instructions

Use the [repository policy](../../AGENTS.md) and follow the owning surface contract.

## Buddy design patterns

For UI work, start with the [Buddy design patterns](../../Docs/Guides/GUIDE-buddy-design-patterns.md). Reuse its shared components and follow the linked surface contracts. Update the guide when a change establishes a shared pattern.

Before implementing a shared control, agree on its placement across surfaces,
default state, and narrow layout. Bring unclear decisions to design discussion
before implementation and record the outcome. Follow
[shared control placement](../../Docs/Guides/GUIDE-buddy-design-patterns.md#shared-control-placement).

Review every implemented UI change in the rendered interface. Verify that it works, follows Buddy’s design patterns, and feels usable and delightful in the actual workflow. Look for clear next actions, consistent placement, timely feedback, and unnecessary friction. Check that text is easy to read against its actual background in the affected themes and states, including secondary labels and status messages. Controls and keyboard focus indicators must be easy to distinguish. Record what you observed alongside the functional checks.

Use screen space deliberately. Keep controls sized to their purpose and easy to activate. Review desktop and narrow layouts for oversized buttons, excess gaps, and control groups that wrap awkwardly or push meaningful content down. Keep primary content and actions easy to find, with enough spacing for readable text and comfortable interaction.

Use a simple, recognizable symbol for every button whose action it can convey clearly. Follow the [button guidance](../../Docs/Guides/GUIDE-buddy-design-patterns.md#button-symbols).
