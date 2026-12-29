"""Read the same immutable standard program as the attack worker.

Projection is pure. The caller supplies server-verified observations and
must check eligibility and pay through Turn before saving a consequence.
"""

from functools import cache
from hashlib import sha256
import json
from application_state.errors import ApplicationStateConflictError as Conflict
from . import attack_worker, activations

PIN = "6502add587ce5f62fc8193e5a53a11b86b6b1b74d9a52020f2970d0f35e13ff4"


@cache
def program():
    raw = (attack_worker.BUNDLE / "standard.json").read_bytes()
    if sha256(raw).hexdigest() != PIN:
        raise Conflict("The standard action rules changed. Reopen Combat.")
    return json.loads(raw)["ports"]["standard"]


def alternatives(keys):
    installed = activations.profiles()
    return {
        k: roots
        for k, roots in program()["alternatives"].items()
        if k in keys and k in installed and not installed[k].get("payment")
    }


def project(form, facts, *, grant=None, verified=(), held=None):
    entry = program()["forms"].get(form)
    if not entry or (
        grant is not None and entry["root"] not in alternatives(verified).get(grant, [])
    ):
        raise Conflict("This sheet does not grant that action.")
    reply = attack_worker.ask(
        dict(standard=dict(form=form, grant=grant, facts=facts, held=held))
    )
    expected = "respond" if held is not None else grant or entry["operation"]
    if (
        reply.get("status") != "projected"
        or reply.get("proof") != PIN
        or reply.get("root") != entry["root"]
        or "operation" not in reply
        or not isinstance(reply.get("result"), dict)
        or reply.get("operation") != expected
    ):
        raise Conflict(
            f"Check the requirements and roll for {entry['label']}. No action was spent."
        )
    return reply["result"], expected
