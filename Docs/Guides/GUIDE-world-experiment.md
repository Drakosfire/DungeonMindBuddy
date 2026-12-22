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

Use the original provider body to verify that only the intended text changed. Reject missing evidence or an unused change. The fixture must check first display, save, reload and absence of effects separately. This initial contract does not establish the independent benchmark or support for other tuning parameters. Unknown settings fail validation.

## Private observation v1

Pass an optional synchronous `observe` callable to `install`. Each call receives
one immutable UTF-8 JSON byte string with no trailing newline. Persist it in a
private append-only journal and return its lowercase SHA-256 hex digest. A missing
acknowledgment invalidates the observation. Never resend a turn to repair evidence.
Use a synthetic World only. These bytes include conversation and provider content.
Never log or publish them. No request headers are exported.

Group by `id` (one authenticated route execution, including replay). Bind
`version=world_observation_v1`, `client`, `world`, `profile_sha256`, one-based
`sequence`, prior event hash `previous` (null first), and `invocation` (zero
before worker start). Durable `conversation_id`, `durable_turn_id` and `attempt`
appear as soon as the server trace binds them. Preserve absent fields. Each
`kind` carries a `data` object.

| Kind | Evidence |
| --- | --- |
| begin | Local profile and scope bound after authentication. No durable claim implied. |
| start | Phase, process ID, next worker sequence and scheduler file hash at construction. Check against independently pinned build bytes. |
| request, exchange | Original host wire before socket send and validated Pi reply wire. Parse the latter for event, digest, projected input and sequence. Keep originals for replay. |
| opening, ballot, writer, review | Authorized SDK body, hash, provider attempt and runtime request IDs, durable identity. Writer includes composed components, pi_direct and sdk_attempt_id. On resuming an unstarted authorization, provider_attempt_id keeps the durable identity even if sdk_attempt_id changes. Review includes basis and selection. Authorization alone cannot prove delivery. |
| selection | Jev work and selection joined by provider attempt. Use retained raw probabilities from context trace. |
| first_read | Native call including original arguments, authorization outcome and remaining continuation allowance. |
| review_response | Verified response bytes as text for the corresponding review attempt. |
| end | Event count, route return flag and any unacknowledged worker request as [pid, sequence]. HTTP completion, visible answer and durable outcome remain separate. |

Pin the last digest independently. Call
`apps.live_control_server.services.world_observation.verify(wires, client=..., world=..., profile_sha256=..., final_sha256=...)`
on the original per-execution bytes. This offline integrity check does not score
outcomes. A killed process leaves a prefix without end. A committed answer may
lack a worker acknowledgment. Retain both, join by the original identifiers and
verify SQL, browser, provider accounting, effects, citations and recovery separately.
The mounted controls in tests/test_plan_jev_harness.py cover direct and native
reads, revocation and terminal loss. tests/test_world_experiment.py exercises
replay corruption, acknowledgment loss and authority isolation.
