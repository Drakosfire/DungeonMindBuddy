"""Bind exact printed grants to an existing actor and expenditure window."""

from functools import cache
from hashlib import sha256
import json
from application_state.combat_encounters.types import Expenditure
from application_state.errors import ApplicationStateConflictError as Conflict
from . import attack_worker

PIN = "b5441d65273e30feeb041b1d18cf755b8f5962f108f210188f7667082adcd74e"
SOURCE_PIN = "6f05a7ff32259b14cf938b09f31ba618b61605a1b236c51ac02b827184c03bdc"


@cache
def profiles():
    raw = (attack_worker.BUNDLE / "interventions.json").read_bytes()
    evidence = (attack_worker.BUNDLE.parent / "intervention_sources.json").read_bytes()
    if sha256(evidence).hexdigest() != SOURCE_PIN:
        raise Conflict("The printed roll adjustment profile changed.")
    rows = json.loads(evidence)
    if sha256(raw).hexdigest() != PIN:
        raise Conflict("The installed roll adjustments changed.")
    grants = json.loads(raw)["grants"]
    for k, r in rows.items():
        g = grants[k]
        i = g["program"]["ports"]["intervention"]
        if (
            r["resource"] != i["payment"]["key"]
            or r["digest"] != g["digest"]
            or r["feature"] != i["limit"]["group"]
        ):
            raise Conflict("Check the printed feature and installed rules.")
        r.update(payment=i["payment"], name=g["name"])
    return rows


def remaining(t, pool, cost):
    b = t.balances[pool]
    if not b["enabled"] or b["capacity"] != cost["capacity"]:
        raise Conflict("Check the ability’s resource limit.")
    if any(r.pool == pool and r.window == b["window"] for r in t.receipts):
        return b["left"]
    return None


def quote(t, key):
    row = profiles()[key]
    return dict(
        actor=t.actor,
        grant=key,
        pool=row["resource"],
        used=False,
        remaining=remaining(t, row["pool"], row["payment"]),
    )


def charge(t, fact, trace):
    row = profiles()[fact["grant"]]
    before = trace["before"]
    cost = row["payment"]
    if not (
        trace["proof"] == row["digest"]
        and trace["grant"] == fact["grant"]
        and trace["pool"] == fact["pool"]
        and 1 <= before <= cost["capacity"]
        and trace["remaining"] == before - cost["units"]
        and fact["remaining"] in (None, before)
    ):
        raise Conflict("Reopen the attack to check the remaining dice.")
    pool = row["pool"]

    def debit(units, operation):
        t.prior.append(
            Expenditure(
                actor=t.actor,
                event=t.event,
                own=t.windows["own"],
                turn=t.windows["turn"],
                window=t.balances[pool]["window"],
                pool=pool,
                units=units,
                operation=operation,
            )
        )

    if fact["remaining"] is None:
        debit(cost["capacity"] - before, "opening")
    debit(cost["units"], "adjust " + row["name"])
