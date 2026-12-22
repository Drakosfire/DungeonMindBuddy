# World conversation release port

Serving parent e4da52152e10886d4c687bb0ed0f467f615d1a91.
[Reviewed source](https://github.com/Drakosfire/DungeonMindBuddy/commit/3572142b8e36d07b33661b1ac5e51df72534d1a0).
[Engineering handoff](https://github.com/Drakosfire/DungeonMindBuddy/blob/a562452215f/Docs/Reports/REPORT-conversation-slice-eight.md).

The port keeps the World entry, Pi protocol and persisted event readers
together. Review the worker with pi_world_loop, the provider request
checks with the GenerationEngine lock, the durable records with the
conversation services, and the browser history projection with the
citation components. Compare apps, src, pyproject.toml and uv.lock
against the reviewed source. Only the UI contributor instructions and
the unrelated skill_pipeline.py comments and docstrings stay on the
serving version. No migration or configuration change is required.
The local experiment profile is never installed on the hosted service.

Activation requires separate release clearance and the existing guest
settings. Use forward-only deployment. Once a new record exists,
recover with this reader or a reviewed compatible successor. Do not
automatically restore the predecessor image. Preserve the original turn
and operation IDs when reconciling incomplete effects. Verify the
actual serving identity and guest document digest again before staging.
