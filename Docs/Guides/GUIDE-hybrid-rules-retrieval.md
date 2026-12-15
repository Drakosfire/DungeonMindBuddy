# Hybrid rules retrieval in Buddy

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
