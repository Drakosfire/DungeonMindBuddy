# B08 · Saved-page extraction baseline

Use the clean product at 674202bd304d548134841920d44e0b625ca7c412,
the locked interpreter with PYTHONDONTWRITEBYTECODE=1 and PYTHONPATH=src:.,
and the reviewed adapter by absolute path. Only the evaluation package
comes from the adapter checkout. Set DUNGEON_RESEARCH_ROOT to the
separately reviewed preflight checkout. The sibling
[control result](ingestion-control-2026-12-21.md) anchors the plan.

```sh
python "$adapter" prepare "$folder"
# Review the resulting entry and plan in the separate catalog first.
python "$adapter" check "$folder"
python "$adapter" run "$folder" --lab "$private_lab"
python "$adapter" replay "$folder" --inventory-sha256 "$digest"
```

Use an empty private lab per execution. Create two disposable clones
using evals.buddy_benchmark.disposable_database.disposable_benchmark_database
from a fresh loopback PostgreSQL template. Migrate App to 20261220_0293
and Core to 0029_deletion_decision. Keep both contexts open through run
and verify removal on exit. Store only the two clone identity dictionaries
as app and core in clones.json under the lab. Supply the corresponding
APP_DSN and CORE_DSN environment names from cohort_capture. Use LOCAL from
supplemental_run and set DMB_MANAGED_WORLD_DATA_ROOT to the lab. Give
DUNGEONMIND_LIVE_SESSION_DIR, DUNGEONMIND_WORLD_GRAPH_ROOT and
DMB_ARTIFACT_DATA_ROOT separate empty subdirectories. Use the configured
OpenAI key with the default endpoint. No web server, background readers,
overrides or other writers. Keep the lab, output and credentials private.

One original work item per manifest page in order. Score both pages
independently using [publication readback](ingestion-publication.md).
Require the [wire limits](ingestion-wire.md), first-attempt identities,
unchanged scopes, current job and per-pass usage. Capture a returned
failure or a candidate_document_scope_mismatch as a product outcome
before the other page. Unexpected exceptions, transport failures,
missing evidence or receipt drift stop the run. No retries.
Count finished pages out of two. Report published, rejected and held
candidates per page, and verified support out of newly published
candidates excluding identity reuse. An empty denominator gives no
support rate. Report timings and estimated costs by pass. This diagnostic
does not modify historical thresholds or establish semantic quality.

Run the managed test wrapper with
`python -m pytest tests/test_benchmark_families.py -k b08_`.
