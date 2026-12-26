"""Resolve only the authorized revision's descriptor references."""

from types import SimpleNamespace

import pytest
from dungeonmind.application.vnext.errors import KnowledgeReadContextIntegrityError
from graph_memory.vnext import domain_runtime as domain

from apps.live_control_server.integrations.dungeonmind import native_registry_source as native


@pytest.fixture
def revision():
    return SimpleNamespace(
        space_id="world:A",
        revision_id=" retained ",
        domain_contract_ref=SimpleNamespace(
            domain_id=domain.DUNGEONBUDDY_DOMAIN_ID,
            domain_revision=domain.DUNGEONBUDDY_DOMAIN_REVISION,
            descriptor_sha256=domain.DUNGEONBUDDY_DOMAIN_DIGEST,
        ),
        semantic_profile_ref=SimpleNamespace(
            profile_id=domain.DUNGEONBUDDY_PROFILE_ID,
            profile_revision=domain.DUNGEONBUDDY_MANUAL_PROFILE_REVISION,
            descriptor_sha256=domain.DUNGEONBUDDY_MANUAL_PROFILE_DIGEST,
        ),
    )


@pytest.fixture(params=[native.read_repository, native.repository])
def repo(monkeypatch, request):
    monkeypatch.setattr(native.config, "world_graph_authority_database_url", lambda: "dbname=test")
    repo = request.param()

    def forbidden(*args):
        pytest.fail("unexpected graph read")

    monkeypatch.setattr(repo, "get_head", forbidden)
    monkeypatch.setattr(repo, "get_revision", forbidden)
    return repo


@pytest.mark.parametrize("snapshot", [True, False])
def test_descriptors_keep_the_original_pin(monkeypatch, repo, revision, snapshot):
    calls = []

    def metadata(database, *, space_id, revision_id, authorize):
        assert database is repo.record_database
        calls.append(("select", space_id, revision_id))
        assert authorize(None, space_id, revision_id)
        assert not authorize(None, "other", revision_id)
        assert not authorize(None, space_id, "other")
        return None if snapshot else revision

    def read(space, pin):
        calls.append(("snapshot", space, pin))
        return SimpleNamespace(revision=revision)

    monkeypatch.setattr(native, "read_retained_record_metadata_if_active", metadata)
    monkeypatch.setattr(repo, "get_revision", read)
    assert native.descriptors(repo, "world:A", " retained ") == (
        domain.dungeonbuddy_world_domain_contract(),
        domain.dungeonbuddy_dnd5e_manual_profile(),
    )
    expected = ["select", "snapshot"] if snapshot else ["select"]
    assert calls == [(action, "world:A", " retained ") for action in expected]


@pytest.mark.parametrize("failure", ["space_id", "revision_id", "retired", "denied", "digest"])
def test_record_errors_never_open_a_snapshot(monkeypatch, repo, revision, failure):
    def metadata(*args, **kwargs):
        if failure == "retired":
            raise KnowledgeReadContextIntegrityError("missing retained graph revision")
        if failure == "denied":
            raise PermissionError
        if failure == "digest":
            revision.semantic_profile_ref.descriptor_sha256 = "changed"
        else:
            setattr(revision, failure, "other")
        return revision

    monkeypatch.setattr(native, "read_retained_record_metadata_if_active", metadata)
    expected = {"denied": PermissionError, "digest": domain.DungeonBuddyDescriptorError}
    with pytest.raises(expected.get(failure, ValueError)):
        native.descriptors(repo, "world:A", " retained ")


def test_custom_repository_keeps_its_access_check(monkeypatch):
    class Restricted(native.GraphReadRepository):
        def get_revision(self, space_id, revision_id):
            raise PermissionError("custom policy")

    monkeypatch.setattr(native, "read_retained_record_metadata_if_active", pytest.fail)
    with pytest.raises(PermissionError, match="custom policy"):
        native.descriptors(Restricted(object()), "world:A", "retained")
