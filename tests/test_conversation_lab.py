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


def test_logical_seed(monkeypatch):
    from evals.conversation_first import synthetic

    paired = synthetic.fingerprint(paired=True)
    empty = synthetic.fingerprint(paired=False)
    assert paired == "8011b49d7d0b25fb626a7165146ad08260397155718d6245b8212580cca76dab"
    assert empty == "280f0ff3040b564ba32dc55e3ef36d815ecc036012c6b143874445836c7c23a0"
    monkeypatch.setattr(synthetic.fixture, "MARKDOWN", "different")
    assert synthetic.fingerprint(paired=True) != paired
    assert synthetic.fingerprint(paired=False) == empty
    with pytest.raises(ValueError):
        synthetic.fingerprint(paired=1)


@pytest.mark.parametrize("paired", [True, False])
def test_clean_templates(tmp_path, monkeypatch, paired):
    import os
    from pathlib import Path
    from evals.conversation_first import synthetic as s
    from apps.live_control_server.services.agent_graph_auth import NativeGraphPrincipal

    root = os.environ.get("TEST_CONVERSATION_CORE_CHECKOUT")
    if not root:
        pytest.skip("requires pinned Core checkout and local Docker")
    monkeypatch.setenv(s.APP_DSN, "must-not-use")
    monkeypatch.setenv(s.CORE_DSN, "must-not-use")
    with s.templates(Path(root), tmp_path / "fresh", paired=paired) as pins:
        assert ("record" in pins) is paired
        assert ("receipts" in pins) is paired
        assert pins["app"]["oid"] != pins["core"]["oid"]
        owner = os.environ[s.APP_DSN].rsplit("/", 1)[0] + "/"
        reader = os.environ[s.CORE_DSN].rsplit("/", 1)[0] + "/"
        with (
            s.disposable_benchmark_database(owner + "postgres", pins["app"]) as a,
            s.disposable_benchmark_database(owner + "postgres", pins["app"]) as b,
            s.disposable_benchmark_database(owner + "postgres", pins["core"]) as c,
            s.disposable_benchmark_database(owner + "postgres", pins["core"]) as d,
        ):
            assert len({x["oid"] for x in (a, b, c, d)}) == 4
            for app, core in ((a, c), (b, d)):
                os.environ[s.APP_DSN] = owner + app["database"]
                os.environ[s.CORE_DSN] = reader + core["database"]
                lab.require_read_only_core(os.environ[s.CORE_DSN])
                s.check_schemas(dict(app=app, core=core))
                if paired:
                    s.native.verify(
                        app,
                        core,
                        pins["record"],
                        pins["receipts"],
                        NativeGraphPrincipal("operator", "gm", "local_operator"),
                    )
                else:
                    with s.psycopg.connect(owner + core["database"]) as conn:
                        assert conn.execute(
                            "SHOW transaction_read_only"
                        ).fetchone() == ("off",)
    assert os.environ[s.APP_DSN] == os.environ[s.CORE_DSN] == "must-not-use"


def test_failed_publication_releases_cluster(tmp_path, monkeypatch):
    import os
    from pathlib import Path
    from evals.conversation_first import synthetic as s

    root = os.environ.get("TEST_CONVERSATION_CORE_CHECKOUT")
    if not root:
        pytest.skip("requires pinned Core checkout and local Docker")
    docker = lab.docker
    lifecycle = []

    def observe(*args, **kwargs):
        result = docker(*args, **kwargs)
        if args[0] in ("run", "stop"):
            lifecycle.append((args[0], result.strip()))
        return result

    def fail(*args):
        raise RuntimeError("publication interrupted")

    monkeypatch.setenv(s.APP_DSN, "original-app")
    monkeypatch.setenv(s.CORE_DSN, "original-core")
    monkeypatch.setattr(lab, "docker", observe)
    monkeypatch.setattr(s.native, "publish", fail)
    with pytest.raises(RuntimeError, match="publication interrupted"):
        with s.templates(Path(root), tmp_path / "failure", paired=True):
            pytest.fail("Unverified template escaped")
    assert lifecycle == [("run", lifecycle[0][1]), ("stop", lifecycle[0][1])]
    assert os.environ[s.APP_DSN] == "original-app"
    assert os.environ[s.CORE_DSN] == "original-core"


@pytest.mark.parametrize("comparison", [False, True])
def test_recap_transfer_matched_clones(tmp_path, comparison):
    import os
    from pathlib import Path
    from evals.conversation_first import synthetic
    from evals.think_with_me import recap_lab as lab

    root = os.environ.get("TEST_CONVERSATION_CORE_CHECKOUT")
    if not root:
        pytest.skip("requires pinned Core checkout and local Docker")
    with synthetic.templates(Path(root), tmp_path / "empty", paired=False) as empty:
        for case in (lab.CASES if comparison else lab.transfer.CASES):
            with lab.matched(empty, case) as (template, record):
                for arm in ("control", "candidate"):
                    with lab.isolated_arm(
                        empty, template, record, case, arm, tmp_path / (case.key + arm)
                    ) as (app, core, pins, receipt):
                        assert receipt["world_id"] == record["world"]
                        assert len({app["oid"], core["oid"], template["oid"], empty["core"]["oid"]}) == 4
                        if comparison and case.roster:
                            from copy import deepcopy
                            altered = deepcopy(record)
                            altered["session"]["template"]["revision"] += 1
                            with pytest.raises(ValueError, match="Changed comparison sources"):
                                lab.verify(app, case, altered)
                            assert lab.session_fixture(case)["session"]["prepared_roster"] == "Prepared: Copper Fox, Thorn Drake."
                        operator = lab.RecapJourney(record, lab.steps(case))
                        assert operator.initial["name"] == case.origin
                        for doc in case.documents:
                            if doc.foreign:
                                assert doc.title not in pins["sources"]
                            else:
                                assert pins["source_text"][doc.title] == doc.text
                                binding = pins["expected_recap_by_title"][doc.title]
                                if (arm == "control" and not comparison) or doc.session is None:
                                    assert binding is None
                                else:
                                    assert binding == {
                                        "document_class": "recap",
                                        "campaign_id": doc.campaign,
                                        "session": doc.session,
                                    }



def test_recap_order_and_two_arms():
    from evals.think_with_me import recap_identity as study

    pins = {arm: dict(product=sha, actual=dict(apps="same", src=arm, writer="same"),
                      frozen=dict(scheduler="same"), overlay=arm, bundle=study.BUNDLES[arm])
            for arm, sha in study.PRODUCTS.items()}
    _, frozen = study.pair(pins)
    assert frozen["arms"]["candidate"]["product"] == study.PRODUCTS["candidate"]
    assert [study.order(i)[0] for i in range(3)] == ["control", "candidate", "control"]
    with pytest.raises(ValueError, match="Different arms"):
        study.pair(dict(control=pins["candidate"], candidate=pins["control"]))
    for key, value in (("apps", "changed"), ("src", "control")):
        actual = dict(pins["candidate"]["actual"], **{key: value})
        with pytest.raises(ValueError, match="Unmatched"):
            study.pair(dict(pins, candidate=dict(pins["candidate"], actual=actual)))
    with pytest.raises(ValueError, match="Different arms"):
        study.pair(dict(pins, candidate=dict(pins["candidate"], bundle="drift")))
    pins["candidate"]["actual"]["writer"] = "changed"
    with pytest.raises(ValueError, match="Unmatched"):
        study.pair(pins)
    pins["candidate"]["frozen"]["scheduler"] = "changed"
    with pytest.raises(ValueError, match="drift"):
        study.pair(pins)


def test_recap_one_shot_receipt(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from evals.think_with_me import recap_run as runner

    monkeypatch.setattr(runner, "pair", lambda _: ({}, {}))
    monkeypatch.setattr(runner, "registration", lambda *_: ({}, {}))
    gate = SimpleNamespace(ROOT=tmp_path, fingerprint=lambda *_: "key",
                           load=lambda path: json.loads(path.read_bytes()),
                           requirements=lambda *_: {"ready"},
                           verify_measurements=lambda keys, observed: observed["ready"])
    parent = tmp_path / "receipts/key"
    (parent / "running").mkdir(parents=True)
    (tmp_path / "catalog.json").write_text(json.dumps({runner.FAMILY: {}}))
    receipt = parent / "original.json"
    fields = dict(actual={}, frozen={}, plan={}, family=runner.FAMILY, measurements={"ready":1})
    for status in ("started","completed","failed","blocked","verified"):
        receipt.write_text(json.dumps(dict(fields, status=status)))
        if status != "verified":
            with pytest.raises(ValueError, match="Unverified"):
                runner.claim(gate,receipt,"control",0,{})
    with pytest.raises(ValueError, match="Foreign"):
        runner.claim(gate,tmp_path/"original.json","control",0,{})
    with pytest.raises(ValueError, match="order"):
        runner.claim(gate,receipt,"candidate",0,{})
    assert len(runner.CASES) == 12
    with pytest.raises(ValueError, match="Unregistered"):
        runner.claim(gate,receipt,"control",12,{})
    for i in range(len(runner.CASES)):
        for arm in runner.order(i):
            mark = runner.claim(gate,receipt,arm,i,{})
            with pytest.raises(ValueError, match="Repeated"):
                runner.claim(gate,receipt,arm,i,{})
            mark.rename(mark.with_suffix(".closed"))
            with pytest.raises(ValueError, match="Repeated"):
                runner.claim(gate,receipt,arm,i,{})


def test_recap_source_admission_and_fixture_binding():
    from evals.think_with_me import recap_run as runner

    lab = runner.lab
    case = lab.transfer.CASES[4]
    neutral = lab.NEUTRAL
    pin = dict(document_id="doc", revision=2, sha256=sha256(neutral.text.encode()).hexdigest())
    seed = dict(world="world", variant=case.key, build=pin, documents=[])
    shared = dict(template=dict(oid=11), record=seed)
    record = lab.sources(case, dict(seed, sources={neutral.title: pin},
                                     source_text={neutral.title: neutral.text}), "control")
    receipt = dict(state="admitted", world_id="world", document_id="doc", loaded_revision=2,
                   body_sha256=pin["sha256"], evidence_ref_id="ref")
    data = dict(arm="control", record=record, steps=lab.steps(case), source=receipt)
    check = runner.fixture_digest
    digest = check(data, shared, "control", case)
    assert digest != check(dict(data, source=dict(receipt, evidence_ref_id="other")), shared, "control", case)
    for key in receipt:
        with pytest.raises(ValueError, match="source admission"):
            check(dict(data, source={**receipt, key: None}), shared, "control", case)
    with pytest.raises(ValueError, match="source admission"):
        check(dict(data, source={}), shared, "control", case)
    with pytest.raises(ValueError, match="shared fixture"):
        check(data, shared, "candidate", case)
    with pytest.raises(ValueError, match="shared fixture"):
        check(data, dict(shared, template=None), "control", case)
