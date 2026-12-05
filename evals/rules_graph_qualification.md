# SRD generated graph qualification

Use the saved Docling export on Projects, its normalized page packets, and the v30 physical citation manifest. The launch manifest fingerprints those inputs and the original six-page staging artifacts. Supply their current local paths explicitly. The tracked runner calls Buddy's ordinary graph, mechanics, and source-review entry points. Writer is disabled.

From the repository root, in Buddy's Python environment:

```sh
PYTHONPATH=src:. python -m evals.rules_graph_qualification \
  --docling-export "$srd_docling_export" \
  --packets "$srd_page_packets" \
  --citations "$srd_physical_citations" \
  --output "$srd_new_replay_directory" \
  --replay "$srd_saved_staging_directory"
```

Replay verifies the historical graph receipt bytes against the launch manifest and checks the configured provider route and active profile separately. It uses the pinned 0.4 receipts as inputs for offline staging. It regenerates the mechanics receipts from the saved raw mechanics responses, verifies their bytes, and prepares a fresh review queue. Both provider dispatch functions raise if called in replay. The original staging run saved graph receipts and usage logs. Raw object and edge responses would be required to regenerate graph receipts offline.

To run a reserved live panel, supply `--batch "$srd_reserved_batch"` in place of `--replay` after sealing the independent source inventory and expected rulings. The batch JSON lists all dispatched physical pages in `pages` and the scored subset in `focal_pages`. Both lists contain unique integer page numbers. A staging fixture may appear in the batch as context for a focal page. Set `OPENROUTER_API_KEY` using the configured credential and use an isolated Buddy database. The run binds the output directory to the batch and manifest. On a partial provider failure reconcile dispatched attempts against the receipt and usage ledger before retrying. Keep blind inventory, reviewed evidence, and evaluation judgments outside the live runner inputs. Review queue generation leaves judgments pending for scoring.
