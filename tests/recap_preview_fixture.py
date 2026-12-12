"""Disposable inputs for the local Graph preview routes."""
from pathlib import Path

import pytest

from apps.live_control_server.services import recap_artifacts
from evals.graph_memory_layer import live_recap_ingest_run_bundle as ingest


@pytest.fixture
def registry_path(tmp_path, monkeypatch) -> Path:
    root = Path(__file__).resolve().parents[1]
    runs = tmp_path / "runs"
    path = tmp_path / "recap_artifacts.json"
    monkeypatch.setenv("DMB_DEPLOYMENT_ENVIRONMENT", "local")
    monkeypatch.setenv("DMB_AUTH_MODE", "local_operator")
    monkeypatch.setenv(recap_artifacts.RECAP_ARTIFACTS_ENV, str(path))
    monkeypatch.setattr(recap_artifacts, "INGEST_RUNS_REL", runs)
    monkeypatch.setattr(ingest, "LIVE_RECAP_RUNS_DIR", runs)
    recaps = root / "corpus/eldyrwild-markdown/Longmont Campaign/Campaign 2/Session Recaps/_normalized"
    for number in (21, 22):
        source, = recaps.glob(f"Session {number} - *.md")
        bundle = ingest.build_bundle(
            campaign_id="longmont-c2", session_id=f"session-{number}", input_path=source,
            input_path_record=source.relative_to(root).as_posix(), allow_corpus_input=True,
            run_id=f"graph-memory:live-recap-ingest:session-{number}:category-study-v0",
        )
        ingest.write_run_bundle(bundle, runs / f"session_{number}_category_study")
    return path
