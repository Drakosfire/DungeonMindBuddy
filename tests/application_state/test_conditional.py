"""Private cross-repository replay on the disposable App database only.

The fixture owns two ordinary test records, one for occurrence history and
one for the actor balances. Commit or roll back both with the same connection.
No browser, production endpoint or client-supplied decision is involved.
"""

import json
from hashlib import sha256
from pathlib import Path
import shutil
import subprocess

import pytest
from application_state.combat_encounters.types import PoolReceipt
from application_state.unit_of_work import checked_unit_of_work
from apps.live_control_server.services import live_pool, paid_slots
from tests.application_state.test_mechanical_changes import encounter, m

ROOT = Path(__file__).resolve().parents[2] / ".run/conditional-control"


def balances(conn, account):
    result = {}
    for p in account.draft.pools:
        assert live_pool.latest_balance(conn, account.world_id, *p.key()) == (
            p.sequence,
            p.remaining,
        )
        result[p.pool] = p.remaining
    return result


def replace(conn, account, receipts):
    draft = account.draft.model_copy(deep=True)
    for p in receipts:
        paid_slots.replace(draft, p)
    if receipts:
        m.save(conn, account, draft, lambda: None)
    return m.read(conn, account)


def seed(stocks, pin):
    account = encounter()
    with checked_unit_of_work() as conn:
        return replace(
            conn,
            account,
            [
                PoolReceipt(
                    native="test",
                    pc=str(account.encounter_id),
                    actor="a",
                    pool=k,
                    reading=pin,
                    sequence=1,
                    starting=n,
                    remaining=n,
                    operation="set",
                )
                for k, n in stocks.items()
            ],
        )


class Held(Exception):
    pass


def decision(saved, account, query, tick, pin, ask, abort=False):
    with checked_unit_of_work() as conn:
        projected = False

        def project(record, active):
            nonlocal projected
            projected = True
            m.check(m.read(conn, account) == account)
            facts = query["facts"].copy()
            stock = balances(conn, account)
            for k, ref in query.get("resume", {}).items():
                facts[k] = active[ref]
            for k, ref in query.get("read", {}).items():
                facts[k] = stock[ref]
            if not abort:
                for missing in facts:
                    assert ask(
                        query["key"], {k: v for k, v in facts.items() if k != missing}
                    ) == {"hold": True}
            answer = ask(query["key"], facts)
            if answer.get("hold"):
                raise Held()
            result = answer["decision"]
            fields = {k: result[v] for k, v in query.get("patch", {}).items()}
            if "effects" in query:
                fields["conditions"] = [
                    label for label, flag in query["effects"].items() if result[flag]
                ]
            return dict(fields=fields, proof=answer["proof"], result=result)

        after = m.settle(
            conn,
            saved,
            actor="a",
            subject="b",
            source=query.get("source", "first"),
            operation=query["key"],
            occurrence=tick,
            facts=query,
            pin=pin,
            resolve=project,
            authorize=lambda: None,
        )
        # A replay returns the head and never runs the projector again.
        if not projected:
            return after, m.read(conn, account)
        event = after.draft.mechanical_changes[-1]
        assert event.occurrence == tick and event.revision == saved.revision
        writes = query.get("write", {})
        assert set(writes) <= set(balances(conn, account))
        receipts = []
        for p in account.draft.pools:
            if p.pool in writes:
                amount = event.result[writes[p.pool]]
                assert type(amount) is int and 0 <= amount <= 999
                if amount != p.remaining:
                    receipts.append(
                        p.model_copy(
                            update=dict(
                                starting=p.remaining,
                                remaining=amount,
                                sequence=p.sequence + 1,
                                operation="cast" if amount < p.remaining else "rest",
                            )
                        )
                    )
        paid = replace(conn, account, receipts)
        if abort:
            raise RuntimeError("rollback control")
        return after, paid


def replay(test, pin, ask):
    saved = encounter()
    account = seed(test.get("stocks", {}), pin)
    trace = []
    for index, q in enumerate(test["steps"]):
        tick = str(index)
        before = saved, account

        def run(key):
            return decision(*before, q, key, pin, ask)

        try:
            after, paid = run(tick)
        except Held:
            with checked_unit_of_work() as conn:
                assert m.read(conn, saved) == saved and m.read(conn, account) == account
            trace.append({"hold": True})
            continue
        assert run(tick) == (after, paid)
        with pytest.raises(m.Conflict):
            run(tick + "-stale")
        with checked_unit_of_work() as conn:
            loaded = m.read(conn, after)
            current = m.read(conn, paid)
            assert (loaded, current) == (after, paid)
            event = loaded.draft.mechanical_changes[-1]
            assert event.occurrence == tick
            expected = {k: event.result[v] for k, v in q.get("patch", {}).items()}
            if "effects" in q:
                expected["conditions"] = [
                    k for k, v in q["effects"].items() if event.result[v]
                ]
            if expected.get("temp_hp") == 0:
                expected["temp_expires"] = None
            row = loaded.draft.entities[1]
            assert row.id == "b"
            assert (
                json.dumps(expected, sort_keys=True)
                == json.dumps(event.after, sort_keys=True)
                == json.dumps({k: getattr(row, k) for k in expected}, sort_keys=True)
            )
            wanted = {p.pool: p.remaining for p in account.draft.pools}
            wanted.update({k: event.result[v] for k, v in q.get("write", {}).items()})
            assert json.dumps(balances(conn, current), sort_keys=True) == json.dumps(
                wanted, sort_keys=True
            )
            trace.append(
                dict(
                    result=event.result,
                    proof=event.proof,
                    fields=event.after,
                    balances=balances(conn, current),
                )
            )
        with checked_unit_of_work() as conn:
            restored = m.undo(conn, loaded, tick, lambda: None)
            refunds = [
                paid_slots.refund(conn, current, p)
                for p in current.draft.pools
                if p not in account.draft.pools
            ]
            reset = replace(conn, current, refunds)
        with checked_unit_of_work() as conn:
            assert (
                m.read(conn, restored) == restored
                and restored.draft.entities == saved.draft.entities
            )
            assert m.active(restored.draft, "b", event.source) == m.active(
                saved.draft, "b", event.source
            )
            assert balances(conn, reset) == {
                p.pool: p.remaining for p in account.draft.pools
            }
        if refunds:
            with pytest.raises(RuntimeError, match="rollback control"):
                decision(restored, reset, q, tick + "-rollback", pin, ask, True)
            with checked_unit_of_work() as conn:
                assert (
                    m.read(conn, restored) == restored and m.read(conn, reset) == reset
                )
        saved, account = decision(restored, reset, q, tick + "-redo", pin, ask)
        with checked_unit_of_work() as conn:
            saved = m.read(conn, saved)
            account = m.read(conn, account)
            assert saved.draft.mechanical_changes[-1].result == event.result
            assert (
                saved.draft.entities == loaded.draft.entities
                and balances(conn, account) == trace[-1]["balances"]
            )
    return trace


@pytest.mark.skipif(
    not (ROOT / "cases.json").exists(), reason="registered private inputs required"
)
def test_conditional(application_state_dsn):
    path = ROOT / "program.json"
    pin = sha256(path.read_bytes()).hexdigest()
    with subprocess.Popen(
        [shutil.which("consequence-probe"), str(path), pin],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    ) as worker:

        def ask(key, facts):
            worker.stdin.write(json.dumps(dict(key=key, facts=facts)) + "\n")
            worker.stdin.flush()
            return json.loads(worker.stdout.readline())

        result = [
            replay(test, pin, ask)
            for test in json.loads((ROOT / "cases.json").read_bytes())
        ]
        worker.stdin.close()
        assert worker.wait(timeout=5) == 0
    (ROOT / "results.json").write_text(json.dumps(result, sort_keys=True))
