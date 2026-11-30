"""Rank exact, already authorized Core source windows for the shared Jev path."""

from contextlib import nullcontext
from dataclasses import dataclass, field
from functools import partial
import os
from pathlib import Path
from threading import Lock
from hashlib import sha256
from time import perf_counter

from application_state.agent_conversation.native_corpus import (
    NativeCorpusCapture,
    NativeCorpusCatalogV1,
    NativeCorpusSectionV1,
    NativeRankedPassageV1,
    build_native_body_catalog,
)
from src.corpus.hybrid_retrieval import HybridRetriever, Passage, Retrieval


WINDOW_CHARS = 1200
WINDOW_OVERLAP = 300
RANKING_CANDIDATES = 40
RANKING_SEEDS = 8


@dataclass(frozen=True, slots=True)
class RankedSourceWindow:
    """Host provenance for a model-facing preview into an exact Core section."""

    catalog: NativeCorpusCatalogV1
    section: NativeCorpusSectionV1
    byte_start: int
    byte_end: int
    passage: Passage = field(repr=False)


@dataclass(frozen=True, slots=True)
class NativeSeedRanking:
    ranked_seeds: tuple[RankedSourceWindow, ...]
    ranking: Retrieval = field(repr=False)

    def passages(self) -> tuple[NativeRankedPassageV1, ...]:
        passages = []
        for window in self.ranked_seeds:
            revision = window.catalog.source.revision
            passages.append(NativeRankedPassageV1(
                source_artifact_id=revision.source_artifact_id,
                source_revision_id=revision.source_revision_id,
                content_sha256=revision.content_sha256,
                byte_start=window.byte_start,
                byte_end=window.byte_end,
                text=window.passage.text,
            ))
        return tuple(passages)


class NativeHybridSeedIndex:
    """Compile one authorized capture, then rank queries without Graph traversal."""

    def __init__(self, capture: NativeCorpusCapture, build_ranker):
        started = perf_counter()
        windows = {}
        for member in capture.members:
            revision = member.revision
            body = capture.bodies[(revision.source_artifact_id, revision.source_revision_id)]
            catalog = build_native_body_catalog(capture.authority, member, body)
            for section in catalog.sections:
                section_text = body[section.char_start:section.char_end]
                for start in range(0, len(section_text), WINDOW_CHARS - WINDOW_OVERLAP):
                    text = section_text[start:start + WINDOW_CHARS]
                    if text.strip():
                        byte_start = section.byte_start + len(section_text[:start].encode("utf-8"))
                        byte_end = byte_start + len(text.encode("utf-8"))
                        key = sha256(f"{section.section_id}:{byte_start}:{byte_end}".encode()).hexdigest()
                        passage = Passage(key, text, section.label)
                        windows[key] = RankedSourceWindow(catalog, section, byte_start, byte_end, passage)
                    if start + WINDOW_CHARS >= len(section_text):
                        break
        if not windows:
            raise ValueError("Hybrid ranking requires an eligible native source passage")
        self.authority = capture.authority
        self._windows = windows
        self._ranker: HybridRetriever = build_ranker([window.passage for window in windows.values()], [])
        self.initialization_ms = (perf_counter() - started) * 1000

    def rank(self, question: str, *, candidates: int, seeds: int) -> NativeSeedRanking:
        if not 0 < seeds <= candidates:
            raise ValueError("Require a positive seed count within the candidate budget")
        ranking = self._ranker.retrieve(
            question, candidates=candidates, seeds=seeds, hops=0, followups=0,
        )
        # Adjacent windows may both find the same exact selectable section.
        # Admit the highest ranked window once and keep rank order.
        selected = []
        seen_sections = set()
        seen_text = set()
        for identity in ranking.reranked:
            window = self._windows[identity]
            key = (window.catalog.catalog_sha256, window.section.section_id)
            if key in seen_sections or window.passage.text in seen_text:
                continue
            seen_sections.add(key)
            seen_text.add(window.passage.text)
            selected.append(window)
            if len(selected) == seeds:
                break
        return NativeSeedRanking(tuple(selected), ranking)


class NativeHybridRuntime:
    """Reuse one process-local index, after fresh source capture proves its membership."""

    def __init__(self):
        self._lock = Lock()
        self._index = self._key = None

    def rank(self, capture, question, *, model_paths, trace=None):
        from src.corpus.hybrid_models import local_hybrid_retriever

        measure = trace.phase if trace is not None else lambda *_args, **_kwargs: nullcontext()
        key = (model_paths, capture.authority, capture.members)
        with self._lock:
            if self._key != key:
                with measure("native_hybrid_index_startup"):
                    self._index = NativeHybridSeedIndex(capture,
                        partial(local_hybrid_retriever, mpnet=model_paths[0], ettin=model_paths[1]))
                    self._key = key
            if trace is None:
                return self._index.rank(question, candidates=RANKING_CANDIDATES, seeds=RANKING_SEEDS)
            span_id = trace.start_phase("native_hybrid_rank")
            try:
                selected = self._index.rank(question, candidates=RANKING_CANDIDATES, seeds=RANKING_SEEDS)
            except BaseException:
                trace.complete_phase(span_id, status="error")
                raise
            ranking = selected.ranking
            trace.complete_phase(span_id, attributes={
                "mpnet_ms": ranking.milliseconds["dense"],
                "bm25_ms": ranking.milliseconds["bm25"],
                "fusion_ms": ranking.milliseconds["fusion"],
                "ettin_ms": ranking.milliseconds["rerank"],
                "result_count": len(selected.ranked_seeds),
                "mpnet_order": list(ranking.dense),
                "bm25_order": list(ranking.lexical),
                "fusion_order": list(ranking.fused),
                "ettin_order": list(ranking.reranked),
                "seed_order": [window.passage.id for window in selected.ranked_seeds],
            })
            return selected


native_hybrid_runtime = NativeHybridRuntime()


def configured_hybrid_models():
    mpnet = os.environ.get("DMB_HYBRID_MPNET_PATH")
    ettin = os.environ.get("DMB_HYBRID_ETTIN_PATH")
    if mpnet is None and ettin is None:
        return None
    if not mpnet or not ettin:
        raise ValueError("Hybrid corpus retrieval requires both pinned local model paths")
    return Path(mpnet), Path(ettin)
