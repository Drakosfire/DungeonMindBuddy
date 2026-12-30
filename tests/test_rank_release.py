"""The reviewed progression graph and worker are an inseparable release."""

import os
from hashlib import sha256

import pytest
from apps.live_control_server.services import attack_worker


def test_reviewed_progression():
    artifact = (attack_worker.BUNDLE / "progression.json").read_bytes()
    assert (
        sha256(artifact).hexdigest()
        == "31703a00ee6a583bc355907eaaf820756daa630f70428d9722ad49fffd069ef5"
    )


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed release")
def test_separate_class_and_total_ranks():
    row = attack_worker.ask(
        {"rank_lookup": {"ranks": [["bard", 4], ["fighter", 2]], "total": 6}}
    )
    assert row["bonus"] == 3 and row["threshold"] == 14000
    assert row["tracks"]["bard"]["Spell Slots Level 3"] is None
    assert row["tracks"]["fighter"]["Second Wind"] == "2"
    assert attack_worker.ask(
        {"rank_lookup": {"ranks": [["bard", 4], ["fighter", 2]], "total": 5}}
    ) == {"status": "invalid"}
