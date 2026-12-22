# B06 · Reproducing the World and campaign reducer

The [earlier result](../pre-pi-inventory.md) at 928166bb99e passed all
seven scenarios with five rates of 1.0. The same reducer code, schema,
inputs, gold, thresholds and runner are required. The independent study
needs a fresh receipt for 674202b and replayable projections for every
comparison. Flag any drift. No inference, database, browser or graph
retrieval is involved. This component cannot establish chat recall.

Use the locked Python 3.13.12 environment from the [plan](current-674202b.md),
a clean disposable clone at 674202bd304d548134841920d44e0b625ca7c412 with
the historical commit available, an absolute path to this checkout's
adapter, and a new private study directory outside the clone.

```sh
adapter="$PWD/evals/families/canon_run.py"
cd "$PINNED_BUDDY"
export TMPDIR="$PRIVATE_TMP" PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:.
python "$adapter" prepare "$STUDY"
```

Review entry.json in OverMind as buddy-canon-674202b. Set
DUNGEON_RESEARCH_ROOT to the trusted reviewed checkout. Check separately
before the single registered run. Never repeat a spent registration.

```sh
python "$adapter" check "$STUDY"
python "$adapter" run "$STUDY"
python "$adapter" replay "$STUDY" --inventory-sha256 "$RETAINED_SHA256"
```

The original runner computes seven primary results then five complete
determinism passes. Each row is saved as it returns. Errors stop, with
the receipt and any previous rows retained. Completed measurement allows
a failing product score. Replay verifies receipt, inventory, projections
against gold, primary rates and all five hashes without rerunning the
reducer. Preserve the inventory digest outside the study with the report.
