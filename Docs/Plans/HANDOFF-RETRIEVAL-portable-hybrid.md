# Portable hybrid retrieval

ACTIVE. The user authorized bringing the retrieval architecture into Buddy
for agents to use and study. One serial PR from Buddy main be31932813db,
branch codex/buddy-hybrid-retrieval in the managed Buddy retrieval worktree.
Scope covers src/corpus, its focused test and CI classification, this brief and the documentation
index. No predecessor, shared runtime, database, provider or deployment.
Use local model snapshots and caller-supplied corpus data. Verify rank fusion,
reranking, bounded directed expansion and exact passage identity at the
public Python entry point. Independent review applies before merge.

## Verification

Real-model smoke on code revision `890bad9eb852` used existing local MPNet
and Ettin CPU snapshots, Python 3.13, PyTorch 2.6, Transformers 4.49 and ONNX
Runtime 1.32. Five synthetic lift-manual passages and two directed links
exercised the public model-backed constructor and query. Two identical
queries returned the outage rule (p. 2), inspection (p. 8) and maintenance
log (p. 9) at depths 0, 1 and 2 with the expected parent IDs. Model and index
initialization took 2.54 s. The two queries took approximately 36 and 30 ms
across all four stages on the workstation. These are smoke measurements.
The follow-up commit changes only test classification and this record.
