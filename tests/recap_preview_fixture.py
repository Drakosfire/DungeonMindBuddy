"""Disposable inputs for the local Graph preview routes."""
import shutil
from pathlib import Path

import pytest

from apps.live_control_server.services import recap_artifacts
from evals.graph_memory_layer import live_recap_ingest_run_bundle as ingest


@pytest.fixture
def registry_path(tmp_path, monkeypatch) -> Path:
    root = Path(__file__).resolve().parents[1]
    from apps.live_control_server.routes import graph_preview

    def copy(relative):
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / relative, target)
        return target

    # Keep the registry independent of ignored operator runs and newer recaps.
    copy(recap_artifacts.LAST_COHORT_MIRROR_REL)
    study = Path(recap_artifacts.GRAPH_ARTIFACTS_REL) / "2026-06-26"
    for cohort in (study, study / "anchor_quote_n3"):
        copy(cohort / "cohort_summary.json")
        for source in (root / cohort).glob("session_22_*/*.json"):
            if source.name in {"candidate_output.json", "validation_report.json", "run_summary.json"}:
                copy(source.relative_to(root))
    copy("corpus/eldyrwild-markdown/Longmont Campaign/Campaign 1/Session Recaps/"
         "_normalized/Session 01 - Stonebridge and Glowkindle Rats.md")
    copy(Path(recap_artifacts.EVAL_GRAPH_INGEST_RUNS_REL) /
         "session_1_vocabulary_ablation_projection_dogfood/graph_ingest_run_manifest.json")
    runs = tmp_path / recap_artifacts.INGEST_RUNS_REL
    path = tmp_path / "recap_artifacts.json"
    monkeypatch.setenv("DMB_DEPLOYMENT_ENVIRONMENT", "local")
    monkeypatch.setenv("DMB_AUTH_MODE", "local_operator")
    monkeypatch.setenv(recap_artifacts.RECAP_ARTIFACTS_ENV, str(path))
    monkeypatch.setattr(graph_preview, "repo_root", lambda: tmp_path)
    monkeypatch.setattr(ingest, "repo_root", lambda: tmp_path)
    recaps = root / "corpus/eldyrwild-markdown/Longmont Campaign/Campaign 2/Session Recaps/_normalized"
    for number in (21, 22):
        source, = recaps.glob(f"Session {number} - *.md")
        source = copy(source.relative_to(root))
        if number == 22:
            copy(recaps.parent.relative_to(root) / "_breadcrumbed" / f"{source.stem}.frontmatter_seed.md")
        bundle = ingest.build_bundle(
            campaign_id="longmont-c2", session_id=f"session-{number}", input_path=source,
            input_path_record=source.relative_to(tmp_path).as_posix(), allow_corpus_input=True,
            run_id=f"graph-memory:live-recap-ingest:session-{number}:category-study-v0",
        )
        ingest.write_run_bundle(bundle, runs / f"session_{number}_category_study")
    return path
