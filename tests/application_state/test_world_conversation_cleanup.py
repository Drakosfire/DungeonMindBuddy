"""World claims and the existing conversation lifecycle must serialize."""

from uuid import uuid4

import psycopg
import pytest

from application_state.agent_conversation import AgentConversationService
from apps.live_control_server.services.conversation_erasure import register_private_evidence
from tests.application_state.test_conversation_library import archive, new
from tests.application_state.test_purge_journal import _insert


def test_world_claim_blocks_conversation_and_late_evidence(application_state_dsn):
    service = AgentConversationService()
    cid = archive(service, count=1, keep_active=True)
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        _insert(conn, "world-one", target_kind="world")
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
            conn.execute("UPDATE agent.conversation SET updated_at=now() WHERE conversation_id=%s", (cid,))
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
            with register_private_evidence(("world-one", cid), kind="prompt", evidence_id=uuid4()):
                pytest.fail("late file creation")
        assert not conn.execute("SELECT FROM agent.conversation_evidence_file").fetchone()
    assert new(service, "other")


def test_file_creation_excludes_world_claim(application_state_dsn):
    cid = new(AgentConversationService())
    with psycopg.connect(application_state_dsn, autocommit=True) as peer:
        peer.execute("SET lock_timeout='1s'")
        with register_private_evidence(("world-one", cid), kind="prompt", evidence_id=uuid4()):
            with pytest.raises(psycopg.errors.LockNotAvailable, match="concurrent writer"):
                _insert(peer, "world-one", target_kind="world")
        _insert(peer, "world-one", target_kind="world")


def test_private_recovery_attempt_respects_world_claim(application_state_dsn):
    from tests.application_state.test_recovery_episode_reader import insert_episode

    service = AgentConversationService()
    cid = archive(service, count=1, keep_active=True)
    turn, = service.list_turns("world-one", cid)
    episode = insert_episode(application_state_dsn, ("world-one", cid, turn.turn_id))
    with psycopg.connect(application_state_dsn, autocommit=True) as conn:
        _insert(conn, "world-one", target_kind="world")
        with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState):
            conn.execute("INSERT INTO agent.recovery_attempt VALUES (%s,%s,1,now())", (uuid4(), episode))
