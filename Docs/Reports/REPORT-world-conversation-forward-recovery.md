# World conversation release and forward recovery

This serving change carries the application and server trees from [#8174](https://github.com/Drakosfire/DungeonMindBuddy/pull/8174) and [#8179](https://github.com/Drakosfire/DungeonMindBuddy/pull/8179) at `e90762616019`. The normal World opening asks for the requested result in the existing Jev call and conveys the public page name captured when the GM sent the message. This hint grants no authority and reads no page contents.

## Release boundary

Hold for the reviewed qualification decision and both source merges in order. If the serving parent moves, check the new release range before publication. Compare the release's `apps` and `src` trees to the assessed revision. Preserve App 0293, the current authorized guest mode and the document digest. No migration, database rewrite or permission change is included.

Follow [forward-only activation on the current App schema](../Runbooks/RUNBOOK-buddy-actions-cutover.md#forward-only-activation-on-the-current-app-schema) and the [production recovery procedure](../Runbooks/RUNBOOK-buddy-production-deployment.md). Check the current serving receipt, protected backup, reviewed host helpers and image pins. Publish the reviewed serving image with activation disabled. Use the separate image deployment workflow with `forward_only=true`. Combined activation would enable automatic rollback.

After any new write, keep the new readers. On failure preserve the attempt and either retry the exact staged image or qualify a forward repair against the attempted source and image. The comparison control is test evidence only. Check the serving receipt, public readiness and signed-in workflow.

## Data evidence

Using disposable App 0293 databases and controlled provider responses, the serving code at `0954445e252` wrote five histories with eight turns. They included ordinary discussion, saved-page citation, Build and Adventure proposals and a failed attempt with its retry. The new reader reproduced the ordered messages, visible transcript, saved outcomes and opening context for each history.

The reverse check found that the previous image could display the three test transcripts but rejected the full turns and opening context containing `page_key`, `creative_response` or both. That would break continuation. The candidate and its inactive comparison reader each reopened all three. Isolated staging, dispatch and activation checks exercised failed activation, changed slots and forward repair.

## Signed-in checks after activation

Repeat the [shared journey](https://github.com/Drakosfire/DungeonMindBuddy/blob/main/Docs/Roadmaps/ROADMAP-conversation-first.md) at desktop and phone width. Verify the correction stays in chat, the follow-up offers useful creative help, and no unintended action or read occurs. Include the hosted passage offer, which local operator tests cannot exercise. Verify page orientation through Graph, Players, Combat Tracker and Home, including a switch during a reply. Check an actual campaign lookup and reopen the cited passage. Verify the same conversation after reload.
