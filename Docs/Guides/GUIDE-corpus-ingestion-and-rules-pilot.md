# Buddy corpus ingestion and the rules pilot

Runner reference reviewed 2026-11-30 against Buddy main `ea7cd997f`. The retained SRD trials used `3586fe70d`. The shared extraction and ingestion services referenced here match across those revisions.

## Corpus ingestion

1. **Prepare a source snapshot.** The host adapts a recap or worldbuilding document into a normalized extraction source, selects a profile, and builds the source span index. The run retains the source and profile identity so candidate evidence can be checked against the exact input. See the [source adapter](../../src/graph_memory/extraction/source_adapter.py) and [production runner](../../src/graph_memory/extraction/graph_preview_runner.py).
2. **Extract and connect.** Profile-defined node passes propose typed entities and claims from spans. A profile can add a beat pass for recap events. The pipeline consolidates proposals before the edge pass, which receives the candidate inventory and source context. Profile settings control additional processing such as identity consolidation, relationship sweeps and evidence inheritance. See the [category extractor](../../src/graph_memory/extraction/category_candidate_graph_extractor.py) and [worldbuilding profile](../../src/graph_memory/extraction/worldbuilding_plumbing_profile.py).
3. **Validate the candidate.** The host resolves evidence handles, sanitizes the output, validates the result, and records the run and components. Incomplete runs cannot become reviewable. A reviewable result is still a candidate awaiting the applicable review and publication decision. See [run status and lineage](../../src/graph_memory/ingestion/extraction_run.py) and [run persistence](../../src/application_state/ingest/service.py).
4. **Review and publish through the owning surface.** Build’s worldbuilding flow calls the same production runner. Publication has a separate promotable-run and graph-write boundary. Recap ingestion has its own source and review requirements; check its owning handoff for those gates. See [worldbuilding execution](../../apps/live_control_server/services/worldbuilding_ge_execution.py) and [graph publication](../../apps/live_control_server/services/worldbuilding_graph_publication.py).

## What the SRD experiment exercised

### Rules representation decision · 2026-12-14

Keep the existing Buddy graph and publication checks. The [representation study](https://github.com/Drakosfire/RulesIngestion/blob/918dd772e7c3826bc3155dd4ced39f2d9b716b2c/Docs/Research/Docling-SRD/REPRESENTATIONS.md) found that preserving evidence and recovering complete directed paths require separate tests. The [frozen identity comparison](https://github.com/Drakosfire/RulesIngestion/blob/449dd7e8b3078e46252d07f75e4d6c6982987673/Docs/Research/Docling-SRD/IDENTITY.md) recovered 12/27 independently inventoried targets versus Buddy’s 5/27, with 11 wrong destinations versus two. Keep normalized lookup and the source-local review gate. Treat document index matches as proposals only. A sole visible label can hide an unindexed local option, table cell or grant. Preserve physical alternatives and leave unsupported references pending. The [2G addressability experiment](https://github.com/Drakosfire/RulesIngestion/blob/10d709852fb3d5550a3275b9e550934167d533d6/Docs/Research/Docling-SRD/ADDRESSABILITY.md) exposed all 247 development targets. Independent review found 89 correct destinations out of 110, with 16 wrong bindings among 105 issued. Keep the index offline. A cell that mentions a definition must remain distinguishable from the definition itself, especially after withdrawal. Ask which entity, implementation or assertion is wanted and preserve its citation separately. See the [decision and next experiment](https://github.com/Drakosfire/DungeonOverMind/blob/1e43d5602ff1f440b9064e3484ddce5cb0d8b2ac/Docs/architecture/DECISION-rules-identity-addressability.md). No production schema, reader, predicate catalog or retrieval changes follow from this study.

The [2H role experiment](https://github.com/Drakosfire/RulesIngestion/blob/f68c81d099e292aa770fdedeaafda9dfd11bdd2f/Docs/Research/Docling-SRD/ROLES.md) found the required passage in 83/108 four-passage packets, yet only 33 primary choices also had both the requested role and exact support. The simpler term-coverage comparison found 93/108 in its packets. Both accepted all twelve ambiguous or withdrawn targets. Use the simpler reader as an offline search comparison only. Require independent support for a proposed binding. Preserve alternatives and missing context. Keep grants, casting state and summoner relationships outside the document identity until the governing passage and caller facts establish them. The [roadmap decision](https://github.com/Drakosfire/DungeonOverMind/blob/cdd18e237cacf390c64c1ab88706afcc5a8bed6e/Docs/roadmaps/ROADMAP-rules-source-and-retrieval.md#goal-2h--derive-rule-roles-from-saved-evidence) keeps automatic admission held.

A consumer should request an entity, an individual assertion with its governing scope, or a directed dependency with supporting evidence. Return physical occurrences and unresolved alternatives. Keep conflicting selections visible alongside missing fields. Allow a qualified field to satisfy a direct question. Count a traversal only when the necessary links actually exist.

Freeze ranking and measure delivered support separately from known-ID lookup. Require scoped identity, citable direction, no unsupported promotion and independent consumer review before considering changes. Preserve source retrieval when the graph is incomplete.

### SRD qualification direction · 2026-12-13

**Paused.** The [cross-repository roadmap proposal](https://github.com/Drakosfire/DungeonOverMind/blob/c581dd86889a77324ff332e30324a9833625fe25/Docs/roadmaps/ROADMAP-rules-source-and-retrieval.md) separates diagnostic scale, authoritative retrieval, execution and transfer. [RulesIngestion](https://github.com/Drakosfire/RulesIngestion/blob/main/Docs/Workflows/WORKFLOW-Ingestion-Best-Practices.md) owns physical source preparation. Buddy owns the consumer comparison. Existing Rules authority and publication controls remain in force.

The latest qualification used direct OpenAI Terra with low reasoning. Hold that comparison fixed and reuse saved receipts. The second blind panel gained 52 exact claims but delivered identical primary evidence on all 24 questions. Only 15 were complete.

Freeze questions, source version, initial ranking, scoring and host. Compare structured source retrieval including headings, tables and continuations against the same path plus semantic graph follow-up. Keep Writer off and evaluator material outside runtime inputs. Inspect delivered packets for complete support, wrong owners and misleading extra passages. Report graph-only gains separately from delivered gains, losses, evidence tokens, cold and warm latency, review time and provider costs. Preserve source access when graph evidence is absent. Hold unsupported assertions.

### Pilot runner reference

These settings describe the existing runner. They do not select a new qualification model or start a run.

The default **DeepSeek V4.1 Flash** route covers the rules-ingestion pilot's object, edge, mechanics, and continuation extraction passes. Use the provider's explicit model mapping and record the requested ID and returned model in each receipt. Buddy's existing OpenRouter integration pins `deepseek/deepseek-v4.1-flash-1017`. The direct DeepSeek API uses `deepseek-flash`. If the configured provider or model is unavailable, stop the run and record the failure. Writer remains outside the ingestion experiment.

Before a paid run, record the provider, model, expected call count, price assumptions, and applicable budget mode. Keep host-side usage receipts per arm and pass for uncached input, cached input, and output tokens, with costs and billed retries where available. Compare estimates with provider billing when available.

The historical results below used OpenAI. The DeepSeek successor uses
`python -m evals.rules_pilot_graph` for object and edge extraction and
`python -m evals.rules_pilot_mechanics --stage mechanics` or
`--stage continuation --continuation-report <staging-report.json>` for
staged continuation deltas. DeepSeek V4.1 Flash remains the default.
Use `--model z-ai/glm-5.3-flash` for the GLM experiment on its pinned
Relace route. Use a separate ledger and output directory for each model.
For a continuation delta, point `--graph-dir`
at its staged hint directory. Use a fresh output directory per arm. Use the same
SQLite ledger and budget mode across both arms, all four passes, and retries.
Use `--cap` in nanodollars or explicitly select `--no-cap` for an uncapped
development run. Use a new ledger when changing modes and preserve the prior
receipts. Token rates are in nanodollars per token. Verify the
route's billing assumptions and context size before live dispatch.
The context-sized token reservation accounts for cost on the host.
The runner leaves completion length to the provider.
Provider receipts are written alongside the existing benchmark artifacts.

Graph profile `rulebook_pilot@0.7` gives the model request-local source and candidate handles. Buddy resolves these to canonical evidence spans and graph endpoints before review. The two experimental edge prompts use versions 0.8 and 0.9. The host keeps the alias map alongside each raw pass response for later evidence review. Use a fresh output directory when changing profile, route, or source. The graph pilot resumes by skipping matching reviewable pages and retrying failed ones.

For citation qualification, pass `--physical-citations` to the mechanics pilot with a host-generated `buddy_rules_physical_citations_v1` manifest. Its `pages` map keys are physical page numbers. Each entry binds `source_artifact_id`, `source_sha256`, and numbered `lines` to the same packet bytes. Each line carries `pdf_pages` and `structural_path`. For a copied owner heading, the adapter supplies `owner_origin` with the actual `pdf_page` and `line`. Include the origin packet when running a page subset.

The mechanics receipt keeps local clause evidence in `bindings` and resolved copied headings in `owner_context`. A heading alone cannot substantiate a proposal. A copied owner must have a cited clause in its structural scope. Missing or inconsistent physical proof rejects the affected proposal while retaining valid siblings. The CLI records source and manifest identity and keeps the manifest and its resolved context on the host. A saved raw response can resume receipt binding without a new provider call when its input, pinned route, and manifest still match. Older runs without a physical manifest retain packet-local evidence only.

An adapter can also provide `review_bundles` on each page entry. Each bundle has an `id`, `kind`, owner path in `owner`, a `primary` span on that physical page, and an array of `context` spans. A span specifies `pdf_page`, `line`, `start_byte`, `end_byte`, `sha256`, and `role`. Offsets are UTF-8 byte positions relative to the cited page's source packet. Include all context pages in the supplied packets and manifest.

Preflight validates each referenced artifact and reopens each span against its physical line before starting workers. Valid bundles appear under `source_review` in the mechanics receipt, even when no model rule cites them. Bundle metadata and context citations stay out of the model payload. The spans establish what a reviewer can inspect. Ownership and mechanics still require semantic review. A changed bundle changes the manifest identity for resume.

The rulebook preview saves uncited relationship proposals as deferred review items. Cited nodes and edges remain eligible for review. Each relationship needs its own source evidence before admission. Unknown citation handles still fail alias validation. Offline staging replay uses the pinned historical graph receipts. Live batches use the active profile in a fresh output directory.

To review selected mechanics receipts, run `python -m evals.rules_pilot_review prepare` with `--packets`, `--physical-citations`, one `--receipt` per selected page, and `--output queue.json`. A decision file contains the queue file's SHA-256 as `queue_sha256` and an array of `decisions`. Each decision names its `task_id`, an `outcome` of `preserve`, `reject`, or `needs_context`, and a `reason`. Preserving a rule also requires a reviewer-written `claim`.

Run the same command with `apply`, `--queue queue.json`, `--decisions`, and a separate output file. It reconstructs the queue from the original source and exact receipt bytes, records reviewed claims alongside their citations, and keeps skipped tasks or explicit `needs_context` decisions unresolved. A malformed decision aborts validation. The output records human-reviewed source evidence for a later ingestion replay. It does not compile or activate a rule.

### Historical pilot

The pilot registered a lab-only `rulebook_pilot` profile derived from the worldbuilding profile. It supplied already prepared Mark III rulebook-page packets to the production runner with a rules-clause node pass and a source-constrained edge pass. It disabled session relationship sweeps, automatic identity consolidation and edge evidence inheritance. The pilot added downstream mechanics extraction, per-proposal evidence filtering and physical PDF citation checks. The matched arms used OpenAI `gpt-5.4-mini`.

The full control ran the pilot profile and supplied its candidate node hints to mechanics extraction. Frozen hints used previously extracted nodes. Source-only passed the same source without node hints. This comparison tests the incremental value of node hints against their cost, including the Buddy passes needed to generate them. It does not qualify a release through Build or Play, or the removal of Buddy's generic corpus pipeline.

The edge pass sees the consolidated node inventory and source context. Its proposed edges stay in the candidate graph. The mechanics pass receives node hints, so the matched trial cannot isolate the edge pass's contribution. A positive result for node hints would justify testing a node-only or source-derived hint generator before retaining the full pass sequence.

The `--explicit-branches` receipt includes `source_branch_evidence` for literal repeat-save termination clauses. Each match has a PDF page, line, UTF-8 byte range and digest. Use these spans to review proposals that omit a success outcome or mark it unresolved. Owner assignment and executable admission still require their own verification.

| Boundary | Evidence to keep for the rules pilot |
| --- | --- |
| Prepared source | Packet text, table structure, owner headings, span handles and original PDF pages. Check that the audited clause reaches this boundary before attributing a miss to extraction. |
| Model proposal | The candidate or hint that was available to mechanics extraction, and the raw mechanics proposal. Check omissions, incorrect owners and incomplete conditions here. |
| Host validation | Which proposals survived evidence resolution and citation checks. Track rejected proposals individually so one malformed proposal cannot hide valid neighbors. |
| Behavioral qualification | The rules actually used, expected ruling, required inputs and resulting state patch through the harness. Extraction coverage and valid citations alone leave these outcomes unverified. |

## Carry forward into the rules design

- Retain the source snapshot, stable span handles, run lineage and separate review/publication boundary. For rulebooks, map each retained span to its source version and original PDF page, including continuations.
- Carry owner and table structure from source intake into mechanics extraction. The Water Walk audit preserved movement ownership in all nine trials while casting metadata was absent from the packets. On the Silver Dragon page, some stat fields were absent and some available actions were assigned a group owner.
- Keep source recoverability, proposal correctness and executable behavior measurable at their respective stages. A valid citation can still support a proposal with the wrong subject or an incomplete branch.
- Require independent blind source review for retrieval qualification. Keep Mira, Sleep, invalid inputs and unseen behavioral cases as separate execution tests.
