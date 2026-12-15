import html
import json
import re
from collections import defaultdict

from .hybrid import HybridRetriever
from .mpnet import load_encoder


class PassageIndex:
    def __init__(self, chunks, vectors):
        self.pages_and_chunks = chunks
        self.embeddings = vectors
        self.embedding_model = load_encoder()

        self.table_aliases = defaultdict(set)
        self.exact_links = {}
        retrieval_chunks = []
        for i, chunk in enumerate(self.pages_and_chunks):
            text = str(chunk.get("content", ""))
            if chunk.get("unit_type") == "table":
                for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", text, re.I | re.S):
                    cell = re.search(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", row, re.I | re.S)
                    if cell and re.search(r"<td\b", row, re.I):
                        label = html.unescape(re.sub(r"<[^>]+>", " ", cell[1])).strip()
                        for alias in (label, " ".join(reversed(label.split(", ", 1)))):
                            tokens = HybridRetriever._tokenize(alias)
                            if 2 <= len(tokens) <= 5:
                                self.table_aliases[tuple(tokens)].add(i)
                                self.table_aliases[("".join(tokens),)].add(i)
                text = html.unescape(re.sub(r"<[^>]+>", " ", text))
            related = chunk.get("related")
            if related:
                self.exact_links[i] = json.loads(related)
            retrieval_chunks.append({**chunk, "content": text, "_row": i})
        self.indices_by_id = {
            chunk.get("id"): i for i, chunk in enumerate(self.pages_and_chunks)
        }
        self.retriever = HybridRetriever(
            retrieval_chunks, self.embeddings, self.embedding_model.encode
        )

    def retrieve_relevant_resources(self, query: str, n_resources_to_return: int = 4):
        """Return top k resources using hybrid retrieval (lexical + semantic)."""

        results = self.retriever.retrieve(query, top_k=n_resources_to_return)
        for result in results:
            result["chunk"] = self.pages_and_chunks[result["chunk"]["_row"]]
        tokens = HybridRetriever._tokenize(query)
        seed = next(
            (
                next(iter(matches))
                for size in range(5, 0, -1)
                for i in range(len(tokens) - size + 1)
                if len(
                    matches := self.table_aliases.get(tuple(tokens[i : i + size]), ())
                )
                == 1
            ),
            None,
        )
        if seed is not None:
            rows = [seed]
            related = self.exact_links.get(seed, [])
            if related and related[0] in self.indices_by_id:
                rows.append(self.indices_by_id[related[0]])
            promoted = [self.pages_and_chunks[row] for row in rows]
            results = (
                [{"chunk": chunk, "score": 1.0} for chunk in promoted]
                + [result for result in results if result["chunk"] not in promoted]
            )[:n_resources_to_return]

        return results
