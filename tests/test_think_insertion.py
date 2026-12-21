from copy import deepcopy
from hashlib import sha256
from uuid import uuid4

import pytest
from evals.think_with_me.insertion import BODY, MARKDOWN, propose


@pytest.fixture
def packet():
    basis = dict(
        world_id="synthetic",
        document_id=str(uuid4()),
        work_revision_id=str(uuid4()),
        content_sha256=sha256(MARKDOWN.encode()).hexdigest(),
        object_revision=2,
        revision_n=1,
    )
    origin = dict(
        scene_saved=True,
        playable_target=dict(
            schema="dmb_plan_playable_target_v1", kind="scene", id="scene:crossing"
        ),
        work=dict(
            kind="plan",
            object_id=basis["document_id"],
            expected_revision=2,
            expected_revision_n=1,
            expected_content_sha256=basis["content_sha256"],
        ),
    )
    return dict(
        original=basis,
        current=deepcopy(basis),
        capture=origin,
        addition="A house breaks through the wall.",
    )


def test_preserve(packet):
    before = deepcopy(packet)
    assert propose(**packet) == BODY + " " + packet["addition"]
    assert packet == before


@pytest.mark.parametrize(
    "key",
    [
        "world_id",
        "document_id",
        "object_revision",
        "revision_n",
        "content_sha256",
        "work_revision_id",
    ],
)
def test_stale(packet, key):
    packet["current"][key] = "changed"
    with pytest.raises(ValueError):
        propose(**packet)


@pytest.mark.parametrize(
    "addition",
    [
        "",
        None,
        "A house arrives. It roars.",
        "A house arrives.\n# New card",
        "A brass wheel stands beside the pool!",
        BODY,
        "A [door](link).",
        "A house\narrives.",
    ],
)
def test_wrong_shape(packet, addition):
    packet["addition"] = addition
    with pytest.raises(ValueError):
        propose(**packet)


def test_sibling(packet):
    packet["capture"]["playable_target"]["id"] = "scene:other"
    with pytest.raises(ValueError):
        propose(**packet)


def test_wrong_revision_type(packet):
    packet["current"]["revision_n"] = True
    with pytest.raises(ValueError):
        propose(**packet)
