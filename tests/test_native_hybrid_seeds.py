from dataclasses import replace

import pytest

from apps.live_control_server.services.native_hybrid_seeds import NativeHybridSeedIndex
from src.corpus.hybrid_retrieval import HybridRetriever
from tests.test_native_corpus_source_access import admit, capture, lane


def test_ranked_native_seeds_preserve_exact_utf8_ranges_and_deduplicate_sections(lane):
    body = "# Orchard\n\n" + "Éphanna heard the orchard guard.\n" * 80 + "\n## Return\n\nThe party returned.\n"
    admit(lane, body=body)
    captured = capture(lane)

    def build_ranker(passages, links):
        assert links == []
        return HybridRetriever(
            passages, links,
            lambda _query, _limit: [passage.id for passage in reversed(passages)],
            lambda _query, texts: [1 if "orchard" in text else 0 for text in texts],
        )

    index = NativeHybridSeedIndex(captured, build_ranker)
    result = index.rank("orchard", candidates=8, seeds=2)
    assert index.authority == captured.authority
    assert len(result.ranked_seeds) == 2
    assert result.ranked_seeds[0].section.label == "Orchard"
    assert len({window.section.section_id for window in result.ranked_seeds}) == 2
    assert all(hit.depth == 0 for hit in result.ranking.hits)
    for window in result.ranked_seeds:
        assert window.section.byte_start <= window.byte_start < window.byte_end <= window.section.byte_end
        assert body.encode()[window.byte_start:window.byte_end] == window.passage.text.encode()


def test_hybrid_index_rejects_body_outside_pinned_revision(lane):
    admit(lane)
    captured = capture(lane)
    changed = replace(captured, bodies={key: body + "altered" for key, body in captured.bodies.items()})
    with pytest.raises(ValueError, match="body differs"):
        NativeHybridSeedIndex(changed, lambda *_args: pytest.fail("must validate source before indexing"))
