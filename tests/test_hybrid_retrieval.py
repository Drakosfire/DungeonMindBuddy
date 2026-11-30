import unittest

from src.corpus.hybrid_retrieval import HybridRetriever, Passage


class HybridRetrievalTest(unittest.TestCase):
    def test_fuse_rerank_and_follow_directed_links(self):
        passages = [
            Passage("a", "Magnetic lift operation", "Manual p. 2"),
            Passage("b", "Hoist service", "Manual p. 3"),
            Passage("c", "Emergency brake inspection", "Manual p. 8"),
            Passage("d", "Inspection schedule", "Manual p. 9"),
            Passage("e", "Incoming reference", "Manual p. 10"),
        ]
        retriever = HybridRetriever(
            passages,
            [("a", "c"), ("c", "d"), ("d", "a"), ("e", "a")],
            lambda query, limit: ["b"],
            lambda query, texts: [int(text == passages[0].text) for text in texts],
        )
        result = retriever.retrieve("magnetic lift", seeds=1)
        self.assertEqual(result.dense, ("b",))
        self.assertEqual(result.lexical, ("a",))
        self.assertEqual(result.fused, ("a", "b"))
        self.assertEqual(result.reranked, ("a", "b"))
        self.assertEqual([hit.passage for hit in result.hits], [passages[i] for i in (0, 2, 3)])
        self.assertEqual([(hit.depth, hit.via) for hit in result.hits], [(0, None), (1, "a"), (2, "c")])
        self.assertEqual(len(retriever.retrieve("lift", seeds=1, followups=1).hits), 2)
        self.assertEqual(len(retriever.retrieve("lift", seeds=1, hops=0).hits), 1)

    def test_rejects_an_external_graph_or_dense_id(self):
        passages = [Passage("a", "lift", "Manual p. 2")]
        dense = lambda query, limit: ["outside"]
        rank = lambda query, texts: [1.0]
        with self.assertRaisesRegex(ValueError, "Graph endpoints"):
            HybridRetriever(passages, [("a", "outside")], dense, rank)
        with self.assertRaisesRegex(ValueError, "outside the corpus"):
            HybridRetriever(passages, [], dense, rank).retrieve("lift")
