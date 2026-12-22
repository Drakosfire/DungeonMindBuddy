from hashlib import sha256
import json

import pytest

from evals.conversation_first import lab


def test_verify_fixture_before_use(tmp_path, monkeypatch):
    dumps = {"app": b"app fixture", "core": b"core fixture"}
    for k, data in dumps.items():
        (tmp_path / f"{k}.dump").write_bytes(data)
    seed = {"dumps": {k: sha256(v).hexdigest() for k, v in dumps.items()}}
    data = json.dumps(seed).encode()
    manifest = tmp_path / "seed.json"
    manifest.write_bytes(data)
    monkeypatch.setattr(lab, "SEED", sha256(data).hexdigest())
    assert lab.verified_seed(tmp_path) == (seed, dumps)
    (tmp_path / "core.dump").write_bytes(b"drift")
    with pytest.raises(ValueError, match="dump"):
        lab.verified_seed(tmp_path)
    manifest.write_bytes(b"{}")
    with pytest.raises(ValueError, match="Unreviewed"):
        lab.verified_seed(tmp_path)


@pytest.mark.parametrize(
    "address", ["0.0.0.0:5432", "127.0.0.1:6789", "localhost:5544"]
)
def test_container_cleanup(monkeypatch, address):
    calls = []
    cid = "b" * 64

    def docker(*args, **kwargs):
        calls.append(args)
        return {"run": cid, "port": address, "stop": cid}[args[0]]

    monkeypatch.setattr(lab, "docker", docker)

    def connect(*args, **kwargs):
        raise RuntimeError("startup failed")

    monkeypatch.setattr(lab.psycopg, "connect", connect)
    with pytest.raises(RuntimeError if address.startswith("127.") else ValueError):
        with lab.cluster():
            pytest.fail("Unexpected database")
    assert calls[-1] == ("stop", cid)
    assert "127.0.0.1::5432" in calls[0]
    assert "--pull=never" in calls[0]


def test_dirty_migrations(tmp_path, monkeypatch):
    def output(command, **kwargs):
        return lab.CORE if "rev-parse" in command else "?? migrations/untracked"

    monkeypatch.setattr(lab.subprocess, "check_output", output)
    with pytest.raises(ValueError, match="migrations"):
        lab.verify_migrations(tmp_path)


@lab.patch.dict(lab.os.environ)
def test_process_overrides(monkeypatch):
    for key in ("ALEMBIC_CONFIG", "PYTEST_ADDOPTS", "GIT_DIR", "PGHOSTADDR"):
        monkeypatch.setenv(key, "--collect-only")
        lab._settings()
        assert key not in lab.os.environ


@pytest.mark.parametrize("row", ["", "<skipped/>", "<error/>", "<failure/>", None])
def test_rollback_proof(tmp_path, row):
    f = tmp_path / "report.xml"
    case = (
        f'<testcase name="test_effect_counters_across_rollback">{row or ""}</testcase>'
    )
    f.write_text("<testsuite>" + (case if row is not None else "") + "</testsuite>")
    if row == "":
        lab._confirm(f)
    else:
        with pytest.raises(ValueError, match="rollback"):
            lab._confirm(f)
