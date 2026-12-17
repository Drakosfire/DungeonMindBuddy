"""The events cohort owns and releases its per-run corpus copies."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import tempfile

import pytest

from evals.session_events_extraction_vertical_slice import (
    step2_timeline_from_events_run as pc,
    step3_npc_timeline_from_events_run as npc,
)
from evals.session_recap_timeline_pass_vertical_slice.step0_pre_state import (
    build_pre_state_corpus,
)


@pytest.mark.parametrize(
    ("module", "iteration", "stage_b"),
    [(pc, "_run_single_chained_cohort_iteration", "run_stage_b_events_driven_chain"),
     (npc, "_run_single_npc_chained_iteration", "run_stage_b_npc_events_driven_chain")],
)
@pytest.mark.parametrize("failure", [None, RuntimeError, KeyboardInterrupt])
def test_owned_corpus_is_removed_after_concurrent_iterations(tmp_path, monkeypatch, module, iteration, stage_b, failure):
    source = tmp_path / "repo" / "corpus" / "eldyrwild-markdown"
    source.mkdir(parents=True)
    (source / "source.md").write_text("fixture\n")
    temp_root = tmp_path / "scratch"
    temp_root.mkdir()
    original_temporary_directory = tempfile.TemporaryDirectory
    monkeypatch.setattr(module.tempfile, "TemporaryDirectory", lambda **kw: original_temporary_directory(dir=temp_root, **kw))
    monkeypatch.setattr(module, "run_session_events_extraction", lambda **kw: {"parsed_events": [], "cost_usd": 0})
    monkeypatch.setattr(module, "build_pre_state_corpus", lambda **kw: build_pre_state_corpus(repo_root=tmp_path / "repo", **kw))
    monkeypatch.setattr(module, "collect_timeline_pass_violations", lambda **kw: ({}, {}))
    monkeypatch.setattr(module, "tp_per_gate_verdict", lambda violations: {})
    barrier = Barrier(2, timeout=10)
    seen = []

    def run_stage(**kw):
        corpus = kw["corpus_dir"]
        assert (corpus / "source.md").read_text() == "fixture\n"
        seen.append(corpus)
        barrier.wait()
        assert corpus.is_dir()
        if failure:
            raise failure("stage B failed")
        return [], "result", 0, {}, {}

    monkeypatch.setattr(module, stage_b, run_stage)
    def invoke():
        return getattr(module, iteration)(client=None, model_id="offline", stage_a_scenario={},
                                          corpus_root=source, stage_b_gold={"grading": {}},
                                          pre_state_manifest={"delete": []})

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(invoke) for _ in range(2)]
        for future in futures:
            if failure:
                with pytest.raises(failure, match="stage B failed"):
                    future.result()
            else:
                assert future.result()["final_text"] == "result"
    assert len(set(seen)) == 2
    assert list(temp_root.iterdir()) == []
    assert (source / "source.md").read_text() == "fixture\n"
