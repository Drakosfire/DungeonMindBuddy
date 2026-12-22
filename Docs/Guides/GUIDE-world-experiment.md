# Local World experiment contract

First supported change for [Slice 8](../Roadmaps/ROADMAP-conversation-first.md). The runtime owner supplies the interface. THINK WITH ME owns isolated admission, fixtures, dispatch, grading and replay. A manifest does not authorize a provider call.

## Bootstrap

Use a fresh disposable World and separate local application per arm. Set DMB_DEPLOYMENT_ENVIRONMENT to local and DMB_AUTH_MODE to local_operator in the fixture process. Construct the application as usual. Before serving or entering its lifespan, use the public bootstrap function.

```python
from apps.live_control_server.services.world_experiment import Profile, install

manifest = {"version": "world_experiment_v1"}
if variant:
    manifest["writer_voice"] = "Give a concise answer."
schema = Profile.model_json_schema()
resolved = Profile.model_validate(manifest).model_dump()
profile_sha256 = install(app, world_id=fixture_world_id, manifest=manifest)
```

Retain the original manifest, resolved values, digest and product pins privately. The digest covers canonical JSON of the resolved values in UTF-8 with ensure_ascii=False, sorted keys and compact separators. Do not resubmit resolved defaults as overrides. Both arms use the same executable. No browser request field, header or production setting enables an experiment. Authentication and World authorization still apply on every Send.

## Writer voice

The optional writer_voice string replaces the single voice component in a composed World response. Other components, input messages, model, tool grants, schema and budget checks stay in force. Use direct discussion for this contrast. If no such component exists, a requested replacement fails before writer dispatch, including revision and authoring paths. A retained response or non-writer operation is not evidence of a changed writer. Never reuse a conversation or a pending attempt across configurations.

Use the original provider body to verify that only the intended text changed. Reject missing evidence or an unused change. The fixture must check first display, save, reload and absence of effects separately. This initial contract does not establish the independent benchmark, event export or support for other tuning parameters. Unknown settings fail validation.
