"""Corpus-independent dense and lexical retrieval with graph follow-up."""

from collections import Counter, deque
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from math import isfinite, log
import re
from time import perf_counter


@dataclass(frozen=True)
class Passage:
    id: str
    text: str
    citation: str


@dataclass(frozen=True)
class Hit:
    passage: Passage
    depth: int
    via: str | None = None


@dataclass(frozen=True)
class Retrieval:
    hits: tuple[Hit, ...]
    dense: tuple[str, ...]
    lexical: tuple[str, ...]
    fused: tuple[str, ...]
    reranked: tuple[str, ...]
    milliseconds: dict[str, float]


def _terms(text: str) -> list[str]:
    return re.findall(r"\w+", text.casefold())


class HybridRetriever:
    """Index one authorized corpus snapshot. Links point to supporting passages."""

    def __init__(
        self,
        passages: Iterable[Passage],
        links: Iterable[tuple[str, str]],
        dense_search: Callable[[str, int], Sequence[str]],
        rerank: Callable[[str, Sequence[str]], Sequence[float]],
    ):
        self.passages: dict[str, Passage] = {}
        self.postings: dict[str, list[tuple[str, int]]] = {}
        self.lengths: dict[str, int] = {}
        for passage in passages:
            if not passage.id or passage.id in self.passages:
                raise ValueError("Passage IDs must be nonempty and unique")
            self.passages[passage.id] = passage
            terms = _terms(passage.text)
            self.lengths[passage.id] = len(terms)
            for term, count in Counter(terms).items():
                self.postings.setdefault(term, []).append((passage.id, count))
        self.average_length = sum(self.lengths.values()) / max(1, len(self.passages)) or 1
        adjacency: dict[str, set[str]] = {}
        for source, target in links:
            if source not in self.passages or target not in self.passages:
                raise ValueError("Graph endpoints must belong to the indexed corpus")
            adjacency.setdefault(source, set()).add(target)
        self.links = {source: tuple(sorted(targets)) for source, targets in adjacency.items()}
        self.dense_search = dense_search
        self.rerank = rerank

    def _bm25(self, query: str, limit: int) -> tuple[str, ...]:
        scores: Counter[str] = Counter()
        for term in dict.fromkeys(_terms(query)):
            postings = self.postings.get(term, ())
            frequency = len(postings)
            idf = log(1 + (len(self.passages) - frequency + 0.5) / (frequency + 0.5))
            for identity, count in postings:
                norm = 0.25 + 0.75 * self.lengths[identity] / self.average_length
                scores[identity] += idf * 2.2 * count / (count + 1.2 * norm)
        return tuple(sorted(scores, key=lambda key: (-scores[key], key))[:limit])

    def retrieve(
        self, query: str, *, candidates: int = 64, seeds: int = 8,
        hops: int = 2, followups: int = 24,
    ) -> Retrieval:
        if not query.strip() or not 0 < seeds <= candidates or min(hops, followups) < 0:
            raise ValueError("Require a query, 0 < seeds <= candidates and nonnegative graph limits")
        timings = {}
        started = perf_counter()
        dense = tuple(dict.fromkeys(self.dense_search(query, candidates)))[:candidates]
        if any(identity not in self.passages for identity in dense):
            raise ValueError("Dense index returned an ID outside the corpus")
        timings["dense"] = (perf_counter() - started) * 1000

        started = perf_counter()
        lexical = self._bm25(query, candidates)
        timings["bm25"] = (perf_counter() - started) * 1000
        fusion_started = perf_counter()
        fusion: Counter[str] = Counter()
        for ranking in (dense, lexical):
            for rank, identity in enumerate(ranking, 1):
                fusion[identity] += 1 / (32 + rank)
        fused = tuple(sorted(fusion, key=lambda key: (-fusion[key], key))[:candidates])
        timings["fusion"] = (perf_counter() - fusion_started) * 1000
        timings["bm25_fusion"] = (perf_counter() - started) * 1000

        started = perf_counter()
        scores = tuple(self.rerank(query, [self.passages[key].text for key in fused])) if fused else ()
        if len(scores) != len(fused) or not all(map(isfinite, scores)):
            raise ValueError("Reranker must return one finite score per fused candidate")
        score_by_id = dict(zip(fused, scores))
        reranked = tuple(sorted(fused, key=lambda key: -score_by_id[key]))
        timings["rerank"] = (perf_counter() - started) * 1000

        started = perf_counter()
        hits = [Hit(self.passages[key], 0) for key in reranked[:seeds]]
        seen = {hit.passage.id for hit in hits}
        queue = deque(hits)
        remaining = followups
        while queue and remaining:
            hit = queue.popleft()
            if hit.depth >= hops:
                continue
            for target in self.links.get(hit.passage.id, ()):
                if target in seen:
                    continue
                child = Hit(self.passages[target], hit.depth + 1, hit.passage.id)
                hits.append(child)
                queue.append(child)
                seen.add(target)
                remaining -= 1
                if remaining == 0:
                    break
        timings["graph"] = (perf_counter() - started) * 1000
        return Retrieval(tuple(hits), dense, lexical, fused, reranked, timings)
