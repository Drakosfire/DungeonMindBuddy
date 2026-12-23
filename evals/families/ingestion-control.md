# B08 · Locked Mirathorn control

The [historical gates](https://github.com/Drakosfire/DungeonMindBuddy/commit/c13257661883876a59e0389bb1957d48a7c4466c)
reported A, V, B, C and D passing, density 0.3333, duplicate ratio 0
and one conflict. Use 928166bb99e as the earlier code reference. Compare
the locked sources and all exercised components against 674202bd304d548134841920d44e0b625ca7c412.
This is one deterministic control. The six seeds are predefined and can
supply fallback text. Keep extraction quality, live import, publication
and retrieval out of this result.

Run the adapter by absolute path from a clean checkout of the product
with PYTHONDONTWRITEBYTECODE=1, PYTHONPATH=src:., locked Python 3.13.12,
a private output folder outside the checkout and DUNGEON_RESEARCH_ROOT
pointing at the trusted research checkout. Prepare emits the entry and
plan. Register and review separately before checking and running.

```sh
python "$adapter" prepare "$folder"
python "$adapter" check "$folder"
python "$adapter" run "$folder"
python "$adapter" replay "$folder" --inventory-sha256 "$inventory"
```

One original execution, zero provider requests. Keep every original
gate, its order, threshold, warning and early exit. A failing gate
is a measured result. Missing sources, changed dependencies, unexpected
output, a dirty checkout or a spent receipt stop new execution. Preserve
the output inventory, timing and receipt privately. Replay regrades
retained rows with the original scorer. The extra audit counts matching
lines in each designated source, checks first match versus fallback,
and tests the recorded line span separately from the gate verdict.
A text match does not prove the stored source link is usable.
