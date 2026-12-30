"""Offline H4/H5 fixture. Inputs provided only by the registered research runner."""

import json
import shutil
from pathlib import Path
from subprocess import Popen, PIPE
from hashlib import sha256

import pytest
from application_state.unit_of_work import checked_unit_of_work
from tests.application_state.test_mechanical_changes import encounter, m

ROOT = Path(__file__).resolve().parents[2] / ".run" / "shared-control"


@pytest.mark.skipif(
    not (ROOT / "cases.json").exists(), reason="private shared proof inputs not staged"
)
def test_shared_controls(application_state_dsn, monkeypatch):
    from tests.application_state import shared_recovery

    binary = shutil.which("consequence-probe")
    assert binary
    artifact = ROOT / "program.json"
    pin = sha256(artifact.read_bytes()).hexdigest()
    queries = json.loads((ROOT / "cases.json").read_bytes())
    history = []
    with Popen(
        [binary, str(artifact), pin], stdin=PIPE, stdout=PIPE, text=True
    ) as worker:

        def ask(key, facts):
            worker.stdin.write(json.dumps(dict(key=key, facts=facts)) + "\n")
            worker.stdin.flush()
            return json.loads(worker.stdout.readline())

        def reopen(record):
            with checked_unit_of_work() as conn:
                return m.read(conn, record)

        def patch(query, decision):
            fields = {k: decision[v] for k, v in query.get("patch", {}).items()}
            if "effects" in query:
                fields["conditions"] = [
                    label for label, flag in query["effects"].items() if decision[flag]
                ]
            return fields

        def verify(record, query, decision):
            event = record.draft.mechanical_changes[-1]
            row = next(v for v in record.draft.entities if v.id == subject)
            expected = {k: decision[v] for k, v in query.get("patch", {}).items()}
            if "effects" in query:
                expected["conditions"] = [
                    k for k, v in query["effects"].items() if decision[v]
                ]
            if expected.get("temp_hp") == 0:
                expected["temp_expires"] = None
            for k, v in expected.items():
                assert (
                    json.dumps(event.after[k])
                    == json.dumps(v)
                    == json.dumps(getattr(row, k))
                )
            assert expected == event.after
            return {k: getattr(row, k) for k in expected}

        def run(before, tick, query, prior=None):
            def project(current, active):
                facts = query["facts"].copy()
                if prior is not None:
                    assert active == prior
                    for k, source in query.get("resume", {}).items():
                        facts[k] = active[source]
                result = ask(query["key"], facts)
                if result.get("hold"):
                    return result
                decision = result["decision"]
                fields = patch(query, decision)
                return dict(fields=fields, proof=result["proof"], result=decision)

            with checked_unit_of_work() as conn:
                return m.settle(
                    conn,
                    before,
                    actor="a",
                    subject=subject,
                    source=query.get("source", "first"),
                    operation=query["key"],
                    occurrence=tick,
                    facts=query,
                    pin=pin,
                    resolve=project,
                    authorize=lambda: None,
                )

        try:
            for i, query in enumerate(queries):
                ledger = query.get("ledger", False)
                subject = "a" if ledger else "b"
                if ledger:
                    installed = shutil.which("attacks")
                    assert installed
                    monkeypatch.setenv("BUDDY_ATTACK_WORKER", installed)
                    saved, stats, state, initial = shared_recovery.start(query["facts"])
                else:
                    saved = encounter()
                key = query["key"]
                facts = query["facts"]
                reply = ask(key, facts)
                # Every mandatory observation is checked independently.
                for omitted in facts:
                    assert ask(
                        key, {k: v for k, v in facts.items() if k != omitted}
                    ) == {"hold": True}
                if reply.get("hold"):
                    with pytest.raises(m.Conflict):
                        run(saved, "t", query)
                    assert reopen(saved) == saved
                    history.append(reply)
                    continue
                after = run(saved, "t", query)
                assert run(saved, "t", query) == after
                with pytest.raises(m.Conflict):
                    run(saved, "other", query)
                loaded = reopen(saved)
                event = loaded.draft.mechanical_changes[-1]
                assert (
                    loaded == after
                    and event.result == reply["decision"]
                    and event.proof == reply["proof"]
                )
                saved_fields = verify(loaded, query, reply["decision"])
                with checked_unit_of_work() as conn:
                    restored = m.undo(conn, loaded, "t", lambda: None)
                assert (
                    reopen(restored) == restored
                    and restored.draft.entities == saved.draft.entities
                )
                assert not m.active(restored.draft, subject, event.source)
                with pytest.raises(m.Conflict):
                    run(saved, "t", query)
                again = reopen(run(restored, "repeat", query))
                assert m.active(again.draft, subject, event.source) == reply["decision"]
                steps = []
                for pos, follow in enumerate(query.get("then", [])):
                    again = reopen(
                        run(
                            again,
                            "next" + str(pos),
                            follow,
                            m.active(
                                again.draft, subject, follow.get("source", "first")
                            ),
                        )
                    )
                    steps.append(again.draft.mechanical_changes[-1].result)
                    verify(again, follow, steps[-1])
                recovered = (
                    shared_recovery.recover(again, stats, state, initial)
                    if ledger
                    else None
                )
                history.append(
                    dict(
                        recovered=recovered,
                        **reply,
                        fields=saved_fields,
                        steps=steps,
                        revision=again.revision,
                    )
                )
        finally:
            worker.stdin.close()
            assert worker.wait(timeout=5) == 0
    (ROOT / "results.json").write_text(json.dumps(history, sort_keys=True))
