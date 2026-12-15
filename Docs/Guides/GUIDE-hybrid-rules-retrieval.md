# Hybrid rules retrieval in Buddy

## 3B · 113-question full SRD retrieval regression

**Hold adoption.** The automatic projection completed 39 questions, but returned only 225 of 440 required groups. The reference projection also missed the 95% gate. No Writer ran.

| Workstation arm | Groups | Complete | Evidence tokens p50 / p95 | Warm ms p50 / p95 |
|---|---:|---:|---:|---:|
| Eight shared seeds | 164 | 20 | — | — |
| Gold | 234 | 36 | 1,891 / 3,406 | 306 / 500 |
| Automatic | 225 | 39 | 1,568 / 2,125 | 306 / 507 |

The 60 table questions contributed 127/205 gold and 122/205 automatic. The original 19 contributed 37/97 and 25/97. Regrading the archived integrated precision packets against these keys produced 436/440 and 110/113. That configuration had additional follow-ups and different source packaging. This run cannot isolate their effects.

### Replay contract

Use the frozen 3B-full-srd kit. The retrieval code at Buddy `db77ab5322bc867b9c1a836ad9d8f0b109282885` indexed 13,861 common passages from all 364 pages. Join same-page fragments by native item, keep headings local and reconstruct grids in row and column order. Share MPNet vectors and run query encoding, BM25, reciprocal rank fusion, Ettin and traversal independently. Use 64 candidates, eight seeds, two hops and 24 additions. No token cap.

Link co-cited passages in both directions. Project explicit reference edges in gold. In automatic retrieval, follow exact normalized object and reference matches to subjects. The arms isolate the resulting link indexes. Source search can bypass an incomplete graph. No semantic correctness inference follows from a packet hit.

Require the whole passage set of at least one alternative per group, including every mapped source item. All 378 keyed passage IDs aligned. Across the book, 23 single-page reference passages failed mapping and one multi-page entry was outside the adapter. Retain this limitation. Score physical pages, rows and headers separately from graph coverage. The row and header presence diagnostic found 53/99 automatic and 50/99 gold. This does not qualify exact cell selection or governing ownership.

Use one warm-up pass and four measured passes, alternating arms on two workstation cores. Count o200k_base tokens in page-labelled evidence. The isolated production test loaded saved vectors, ran one warm-up, three serial measured passes and one two-client pass on 1.5 CPUs and 3 GiB. Automatic warm p50/p95 was 1.78/3.89 seconds, versus 1.74/3.70 for gold. At two clients automatic reached 3.76/7.61 seconds. Shared process peak RSS was 1.68 GiB. Host results were stable across five passes but differed from the workstation. Automatic recovered 223/440 and 38/113, gold 233/440 and 37/113. Retain separate host records.

### First loss

179 groups failed in both arms, 36 in automatic alone and 27 in gold alone. Of 215 automatic misses, 110 first lacked a complete alternative in search, 20 lost it in fusion and 85 fell outside the seeds. Traversal failed to recover those same groups for three reasons. 175 lacked a two-hop path despite incoming links, 21 lacked an incoming link and 19 hit the follow-up limit.

Next, hold the graph fixed and measure source packaging and follow-up selection independently against the archived precision flow. Track group recall, complete cases, wrong owners, packet size and latency. Keep evaluation keys out of retrieval.

Use the Python entry point to run retrieval against a corpus you are authorized
to read. It returns source passages and a trace for inspection. It is currently
a callable Buddy component. Existing UI and Agent routes retain their current
retrievers.

1. MPNet ranks passages by cosine similarity. BM25 independently ranks by
   exact term matches. Reciprocal rank fusion combines the two rankings.
2. Ettin scores each fused candidate against the query. The top results seed
   graph traversal.
3. Follow outgoing links in breadth-first order, bounded by hop and passage
   limits. Recover the original passage and citation for every hit. Links are
   supplied by the caller and should come from the source or graph. A link
   from A to B makes B eligible as supporting evidence for A.

```python
from pathlib import Path

from src.corpus.hybrid_models import local_hybrid_retriever
from src.corpus.hybrid_retrieval import Passage

retrieve = local_hybrid_retriever(
    [
        Passage("lift", "For loss of power, follow brake inspection.", "Manual p. 2"),
        Passage("brake", "Check the emergency brake before a restart.", "Manual p. 8"),
    ],
    [("lift", "brake")],
    mpnet=Path("/path/on/Projects/to/all-mpnet-base-v2"),
    ettin=Path("/path/on/Projects/to/ettin-snapshot"),
)
result = retrieve.retrieve("What should I do after the lift loses power?", seeds=1)
for hit in result.hits:
    print(hit.passage.citation, hit.depth, hit.via, hit.passage.text)
print(result.dense, result.lexical, result.fused, result.reranked, result.milliseconds)
```

The optional local model environment needs NumPy, PyTorch, Transformers,
ONNX Runtime, Tokenizers and Safetensors. Provide a local MPNet snapshot and the
Ettin AVX2 CPU export with its tokenizer, config and projection weights
(`2_Dense`, `3_LayerNorm`, `4_Dense`). The model adapter builds passage vectors
once per instance. To reuse a prebuilt index or substitute stages in an
experiment, construct `HybridRetriever` with your own dense search and
reranking callables. Keep the same passage IDs across the index and graph.
The hit list has count limits. Stage timings cover each query and exclude
index and model initialization. This implementation ports the stage order.
Corpus-specific coverage and production performance require separate evidence.

## Evaluating rule evidence

For a rules experiment, record whether the required passage reaches the final
packet, whether the citation points to the right owner and page, and whether
the relationship is independently addressable. A bundled passage may answer a
question while leaving a character validator unable to select the relevant fact.

The [2Q source audit](https://github.com/Drakosfire/RulesIngestion/blob/6d5d2d35b287d32a9a7e3f61966fcf3c3112b574/Docs/Research/Docling-SRD/FAILURE-PATTERNS.md)
found that the earlier inventory assumed basic retrieval sufficiency. Its counts
do not measure live retrieval recall. When testing a lookup supported by both a
descriptor and a table, retain both citations and check for repeated names and
ambiguous headings. Table membership alone does not establish a character grant.
These are evaluation guidelines. The offline lookup is not enabled in Buddy.

## 3C · Lantern 1024 retrieval decision

**Hold adoption.** The saved SRD 5.2.1 evidence supports fast retrieval and strong fresh recall. Lantern missed both frozen quality gates and delivered 7.5 times as many tokens as historical precision. Preserve the 3B extraction. No Docling, Terra or Writer ran in this investigation.

| Frozen 113 | Citation groups / 440 | Complete / 113 | Median evidence tokens |
|---|---:|---:|---:|
| Buddy direct | 164 | 20 | 549 |
| Buddy with automatic links | 225 | 39 | 1,568 |
| Buddy with reference links | 234 | 36 | 1,891 |
| Historical precision | 436 | 110 | 16,839 |
| Lantern 1024 | 429 | 103 | 125,640 |

The historical rerun reproduced all 113 final ID sets. The original system protected a broad curated claim and passage base before adding dependencies. That intermediate packet already scored 372. Holding other recorded contributions fixed, removing its two residual Ettin selections lost two groups and removing named lookups lost six. These losses can overlap. The full pipeline used curated knowledge, so its score is a diagnostic reference.

Lantern uses MPNet and BM25 with reciprocal rank fusion at depth 1,024. It returns section context, follows automatic links in both directions by best-first search for up to four hops and 96 additions, then adds table, clause-query and source-topic results. It groups repeated page and heading labels while retaining source references. No manual domain routes are enabled. Keep Ettin out of mandatory seed selection. At 128 of 256 candidates fusion reached 382 groups and Ettin reached 377. Three live Jev decision rounds added zero to the 428-group pre-menu path. On regression, 277 decisions reported 358,447 input and 45,467 output tokens. Cache and cost were unavailable.

On 30 independently authored and separately verified questions Lantern recovered 53/54 premises and completed 29/30. The missed rule limits stacking of resistance. The historic crosswalk represented only 27/54 groups, including gaps in 25 heading references. Strict historical coverage was 26/54. A separate same-page normalized-text sensitivity reached 50/54. Coverage does not establish correct ownership, answer sufficiency or abstention.

The isolated production benchmark used 1.5 CPUs, 3 GiB, no GPU and no container network. One thread yielded warm p50/p95 of 440/992 ms and 388/769 ms on repeat. Startup took 25.34 s. Peak process RSS was 1.57 GiB. Two concurrent requests sustained 2.17 requests/s. Both menu passes reproduced the local grades. Host load varied. These measurements exclude answer generation.

**Next experiment** — test source-derived links to governing constraints and definitions on the saved evidence. All eleven missing witnesses have automatic bindings. Eight have no direct neighbor in the returned packet. Even adding all three adjacent misses would yield only 432/440 against a target of 436. Test discovery separately from neighbor priority and compare at matched packet sizes. The evidence rules out a neighbor reorder alone on the fixed final frontier. It cannot rule out every other retrieval algorithm. Defer new extraction until a required fact or binding is shown to be absent.

## Preflight for SRD retrieval research

Use [the shared contract](https://github.com/Drakosfire/DungeonOverMind/blob/main/Research/preflight/README.md).
Historical Precision remains the reference. The archived 3B benchmark is a
diagnostic ablation. The committed example intentionally lacks repeat_reason.
First reuse saved results. For an independent reproduction, copy the plan and
record the new reason, decision and success criteria.

```sh
export DUNGEON_RESEARCH_ROOT=/absolute/path/to/DungeonOverMind
python -m unittest evals.test_srd_research
python -m evals.srd_research PLAN.json 3B-full-srd server-bundle precision-integrated-candidate-local.json --check
```

Replace --check with --output NEW_DIRECTORY to run the pinned 3B capture in
the original CPU environment with its dependencies installed. It verifies
the archived script, Buddy retrieval code, indexes, snapshots and evaluator
inputs before launch. Grading remains offline and separate. Retain the
preflight receipt with the result. Never edit the frozen archive in place.
Register any different runner with its own observed facts before measuring it.
The callable product retriever remains independent of research policy.
