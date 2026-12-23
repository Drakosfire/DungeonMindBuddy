# B08 · Mirathorn deterministic control · 2026-12-21

All nine original checks passed, including the temporal warning check.
**Two of six evidence units used fallback text and zero of six had an
exact stored line span.** The [original runner](../llm_ingestion_slice/run_slice.py)
checks both source file hashes and layer assignment. It does not require
the seed text to come from the file. The [component](../../src/ingestion/event_sourced_slice.py)
selects the first matching line, substitutes text on a miss and records
line 1 and legacy unanchored provenance. This result gives no live
extraction, import, publication, citation or answer credit.

| Unit | First matching line | Matching lines | Fallback |
|---|---:|---:|---|
| World approach | 20 | 1 | No |
| World governance | 166 | 1 | No |
| Campaign cult | 54 | 2 | No |
| Campaign Vane | 64 | 1 | No |
| Campaign arrival | — | 0 | Yes |
| Campaign guard | — | 0 | Yes |

The first incorrect line is the approach. Arrival is the first fallback.
The audit uses the component's literal anchor rule. An anchor miss does
not establish that the underlying event never occurred. Before treating
a result as grounded, verify the exact source revision, location and
reopened passage independently of the historical verdict.

The original A, V, T, TC, TW, B, C, D and G checks all passed.
Four entity IDs across six units gave density 0.6667. Six facts had
zero duplicate ratio and one conflict. Both projection transitions
produced two changes. Gold core recall 0.30 cleared the original 0.10
threshold. Catalog recall and temporal accuracy were both 1.0, with
zero negative violations. The [archived report](https://github.com/Drakosfire/DungeonMindBuddy/commit/c13257661883876a59e0389bb1957d48a7c4466c)
also passed A, V, B, C and D with zero duplicate ratio, one conflict and
two changes per transition. Its density was 0.3333. That earlier summary
does not establish matching entity inputs, so the difference cannot
support a quality gain.

## Reproduction

The [control procedure](ingestion-control.md) used product
674202bd304d548134841920d44e0b625ca7c412 with unchanged registered
components versus 928166bb99e. One execution took 14.44 ms including
writing its artifacts. Zero model calls, tokens or provider charges.
[OverMind #203](https://github.com/Drakosfire/DungeonOverMind/pull/203)
at 3c5c5616a9bcaa61616e9315b7fe13a582337ebb, completed receipt
ed51260b5fbb653d599df89c, spent. The following replay verified the
private inventory and reproduced the original artifacts byte for byte.

```sh
python "$adapter" replay "$folder" --inventory-sha256 7d2c98f2026abb6b0366e610d364df83010258ad0cf18ea1ba35b9e04e05a930
```
