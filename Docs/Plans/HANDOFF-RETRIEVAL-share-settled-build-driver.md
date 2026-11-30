# Shared Build retrieval producer serving port

**Active assignment.** The user authorized delivery of the shared retrieval design on hosted Buddy. Work serially on `codex/shared-build-producer-serving` in the shared-build-serving-reader checkout from serving revision `8b3a00da2dfb` (#5228). The rollback reader must be live before a producer image activates. Source is the [shared retrieval decision](../Design/DECISION-action-and-retrieval.md) and the reviewed main implementation through #5227.

Port the ordinary Build producer to the shared retrieval loop and committed receipt. Keep the current exact source and saved-statblock readers, targeted choice guidance, authority gates and rollback readers. Move only the necessary Build runtime, application-state and focused test changes from the reviewed main implementation. Leave surface intent and source access with their owners. Do not add a new retrieval route.

Use provider-free focused checks for ordinary selected passages and saved statblocks, stale access, final-batch recovery, exact citation reopening, and shared writer packet readback. Use one owned disposable App clone with the existing read-only Core when needed, and retain its teardown receipt. Review the exact final head before merging. Activate through Actions with the current serving parent and verify the signed-in workflow in isolation.
