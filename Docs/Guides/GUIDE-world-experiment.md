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

## Fresh synthetic templates

Run from the Buddy checkout root with the locked Python environment, the
local Docker image `pgvector/pgvector@sha256:ccc6e83d6e35e931dc7c5def2022729d5a6c370318d099181995567ff1fb4d6b`
(use docker pull with that exact reference if absent), and a clean
DungeonMind Git checkout at the revision in `evals.conversation_first.lab.CORE`.
Use its checkout root containing alembic.ini and migrations. No sign-in,
provider credentials, dumps or database URLs are required. To exercise
migration, rollback, both clone pairs and teardown without dispatching, run

```sh
export PYTHONPATH="$PWD/src:$PWD"
test "$(docker image inspect --format '{{.Id}}' pgvector/pgvector@sha256:ccc6e83d6e35e931dc7c5def2022729d5a6c370318d099181995567ff1fb4d6b)" = "$(.venv/bin/python -c 'from evals.conversation_first.lab import IMAGE; print(IMAGE)')" || exit 1
export TEST_CONVERSATION_CORE_CHECKOUT=/absolute/path/to/pinned/DungeonMind
.venv/bin/python -m pytest -q tests/test_conversation_lab.py
```

Inside a dedicated launcher process use
`with synthetic.templates(migrations, workspace, paired=True) as pins:`
from `evals.conversation_first`. Both arguments are Paths. Supply a new
workspace below a private directory. This context owns an ephemeral
loopback cluster and changes process environment until exit. Use the App
owner connection for disposable clones of each pinned template. Replace
only the database name in each worker's App owner and Core reader URLs.
Keep credentials out of reports. Finish workers and release all clones
before exiting the context.

Both arms must clone the **same** templates. Keep the physical database
pins, record (including world and sources), receipts and schemas privately.
The paired template includes the crossing and two searchable notes.
With paired=False both databases are migrated and empty. Provision the
supplemental World separately on each writable clone before switching to
the restricted Core reader. No record or receipts are returned in that mode.

The logical_sha256 identifies the recipe independently of generated record
IDs and timestamps. Hash compact sorted JSON in UTF-8 with ensure_ascii=False
over version world_seed_v1, schemas, core revision, image ID, principal
local_operator and paired boolean, plus plan Markdown and sources for the
paired family only. See synthetic.fingerprint for exact keys. Bind the
checkout and physical evidence independently. Keep historical dump-based
registrations on lab.templates.

## Local instruction sections

Three optional strings extend world_experiment_v1. Omit an unused key.
Empty, blank, null, NUL-containing and over 2,048 character values fail
validation. Omitting all three preserves existing voice-only digests.

| Key | Stage | Check on the authorized request |
| --- | --- | --- |
| synthesis | writer | The composed prompt ends with the supplied component after the required instructions. Applies to each ordinary writer, including one that may ask to read. |
| reasoning | review | The supplied section follows the fixed evidence and authority instructions. |
| review_read_description | review | Only the description on the existing read_source function changes. Its name, argument schema and permission checks stay fixed. |

A review override cannot cause a review. If that stage never runs, report
the override as unused and reject the comparison. Verify the change on the
actual ordered bodies and join to provider receipts before claiming use.
Keep the initial writer's optional lookup and the later review tool separate.

## Opening decision

Set `opening` on an ordinary local World discussion. The example below
uses the two latest complete exchanges. It retains the first 800 characters
from each speaker and presents their roles after the current request.

```json
{"version":"world_experiment_v1","opening":{"exchanges":2,"characters":800,"representation":"roles","order":"after"}}
```

Defaults are three exchanges, 1,200 characters per speaker, pairs and
before. Use zero exchanges to omit prior dialogue. The original admitted
dialogue stays in the private decision parent for replay. Compare it to
the authorized opening body to identify omitted pairs and truncated text.
The writer and other stages keep their original history. A first turn
has no history to transform and cannot prove a history override.

Optional discussion and evidence strings add up to 512 characters each
to discuss and read_source criteria. Setting optional_lookup to false
removes the optional first lookup question and offer. Explicit authorized
reads remain available. The profile cannot add work choices or alter
action authority. Attached references, pending revision objectives and
older opening versions do not support this presentation. An incompatible
opening fails before dispatch. Unchanged opening settings are rejected.

## Model settings and optional review limits

The opening and ballot contracts admit only jev-1.14.0. The experiment
manifest cannot replace a model, transport or endpoint. The shared World
and Play discussion writer inherits the server's [model policy](../../MODEL_POLICY.json)
through [request_budget](../../apps/live_control_server/services/plan_jev_dispatch.py).
The [resolver](../../apps/live_control_server/services/agent_graph_policy.py)
reads the role for `actions.hermes_graph_agent` and applies the process
override `DUNGEONMIND_HERMES_GRAPH_MODEL` when set. Use a separate process
for a comparison. Keep the original settings for historical replay.

The document creation and editing tools use the World writer role retained
in the Send budget. The SDK request, dispatch check, accounting and response
model must agree. A mismatched response cannot produce a document change.
Before this fix, an offline mounted check at 5cd2131dde3 selected Sol for
four discussion requests but still used Luna for both document actions.
Verify actual call identities separately for other paths, including evidence
review and the separate Build writer. A policy value alone cannot establish
which model served a request. Register changed models before live evaluation.

Use writer_effort for composed replies and review.effort for evidence
review. Supported levels are minimal, low and medium. Review defaults to
low. Without a writer override the existing task policy applies.

```json
{"version":"world_experiment_v1","writer_effort":"medium","review":{"calls":1,"reads":2,"output_tokens":512,"admission_ms":5000}}
```

Review calls may be limited to 0–2, optional native read opportunities to
1–2 and review output to 128–1,024 tokens per call. Defaults are the upper
bounds. A first writer tool call spends one read. With one opportunity
its successful first batch can finish without another review. To suppress
the first offer entirely use opening.optional_lookup=false. Explicit reads,
ballots, the final answer and domain actions retain their own authority
and ceilings. A batch can contain several records.

The optional admission_ms limit (1–60,000) runs from reviewer construction
to each offer. It does not cancel an admitted request. Review eligibility
still requires the product checks. For eligible offers with review settings
the private review_budget event reports remaining allowances and the first
exhausted limit. Join first_read and review events to count actual work.
Keep earlier refusals and stages that never ran separate from exhausted
budgets. An unused setting is not evidence of a successful contrast.

When calls=0 or reads=1 the first accepted tool call records its budget
stop before source preparation. That event establishes the limit only.
Verify the selection, authorization, actual read outcome and final writer
input separately. A stop alone proves neither a successful read nor the
eligibility of another review.

### Local creative decisions

On a fresh isolated GM fixture, add `"creative_decisions": true` to the v1 manifest. Omission retains the original digest, instructions and wire. This local study uses the original World Send, Pi loop, writer and App completion transaction. No extra provider request. Inspect the private writer response for `creative_decision` on direct follow-ups with history. The initial turn can supply an offer but cannot adopt it. The original speaker pairs, actor and World must match. Only direct workspace and Build discussion with eligible World lore can contribute. Campaign recaps, unrelated authority and unavailable origins are excluded.

The typed proposal references a zero-based prior exchange. The App owner checks the actual range before writing. For revision and withdrawal, an exchange that identifies a single decision by its offer, adoption or correction resolves to the same current choice. If it both accepts one idea and introduces another adopted idea, neither changes. The host never guesses from wording. A missing selection, unknown offer, changed page or failed optional update must preserve the answer. Inspect the current App revision separately from the proposal. A withdrawal leaves no reusable choice. Records are private preparation, grant no tools and cannot establish facts. No hosted activation.

Begin a new conversation with the same local GM on Home or on an internal Build page. Only the first direct creative discussion can receive a choice. Build keeps its ordinary page orientation. The App rechecks the World, document, revision, content hash and internal visibility, locking the page and metadata through writer authorization. Player-safe pages, selections and drafts receive no private choice. An internal recap can be open when the GM recalls a World idea. A recap conversation still cannot contribute a World-wide choice. Only the new question supplies search terms.

Use Copy trace or inspect the writer in Trace Explorer to match the private choice to its source turns and revision. Check the actual input and saved answer separately. Grade continuity by correct use of the decision or appropriate silence. Keep blind creative preference as a separate regression measure. A more inventive answer earns no credit for a forgotten correction.

The initial writer may have the option to read a source. Offering that tool leaves recall available. If the writer actually calls it, Buddy does not inject the private choice into the evidence review or the later grounded reply. A writer can still mention an idea in its search detail. That detail remains a query and cannot establish a World fact. The App compares the new question with the original GM brief using PostgreSQL English terms. Two shared terms are the minimum in this experiment to avoid matching on a lone common word. Tied best scores abstain. This is a lexical hypothesis and may miss paraphrases or match generic phrasing. It never searches World content.

If the GM builds on a recalled choice, the new choice depends on the exact earlier revision supplied to that chat. This applies even when the selected suggestion came later in the dialogue. Correct, forget or delete the earlier source, then check GM choices and start a third conversation about the newer idea. Buddy must withhold the dependent choice. The saved chats remain intact unless explicitly deleted. The check conservatively covers all adoptions in a chat that opened with private recall, including unrelated later suggestions. No additional model call is required.

A grounded offer needs separate evidence of current access. The verifier in `creative_grounding` checks every actual World passage read, including uncited passages. A fresh host reader must resolve each exact Core member to an internal lore or unclassified page, or an exact registered recap in this World. App checks its current revision, digest and visibility. A prior resolution is valid only within its original authorization operation. Never cache it across requests or substitute a page with the same title. Mixed Page and recap reads require every member to pass. For a recap, verify the Core origin against its App source revision, campaign, session and content digest and require a matching active internal recap Page. Bind the exact producing Page and revision. Imports require one immutable Build publication identity for that campaign, session and digest before filtering current visibility. Missing or ambiguous lineage, stale passages and integrity errors exclude the entire choice. An unavailable read counts in the writer receipt but provides no text. Both direct and search-result passages must be reauthorized. The choice remains GM preparation and cannot establish an event in play. In this local experiment, the opening can use these passages. The following GM decision must still happen in direct discussion. Later offers also depend on that opening. Recheck it for capture, recall, authorization, recovery, the GM list and private trace reads. The passage itself is not copied into the recalled choice.

Inspect the first writer input for `creative_reference` and the authorization for `creative_recall`. The host verifies the selected revision, actor, source pairs and page freshness again before authorizing. Only the adopted, rejected and open ideas reach the writer. The two routing requests receive none of them. A changed or revoked decision cannot replace a pinned selection during recovery.

An explicit prohibition for this scene can replace an earlier choice with a typed exclusion. The writer receives only the scene and what to avoid, with the same authority checks as a positive choice. The new question must also match at least two English terms in the scene. This is a lexical test of relevance, not an identity guarantee. Simple withdrawal or forgetting still clears the choice from recall. A withdrawn or deleted record cannot supply the exclusion. This local study has no automatic conversion of previously withdrawn decisions.
