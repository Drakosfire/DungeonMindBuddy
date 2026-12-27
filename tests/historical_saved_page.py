"""Seed pre-conversion saved-page receipts in disposable test repositories."""

from apps.live_control_server.integrations.dungeonmind import native_world_source_admission as native


def install_historical_page_writer(monkeypatch):
    descriptors = native._descriptors
    publish_records = native.records.publish

    def select(repository, space_id, revision_id, *, allow_snapshot=False):
        return descriptors(repository, space_id, revision_id, allow_snapshot=True)

    def publish(repository, request, domain, profile, check, fence):
        if (request.source_classification == native.SOURCE_CLASSIFICATION
                and native.records.metadata(repository, request.space_id, request.expected_parent_revision_id) is None):
            return native.publish_native_text_source_evidence(
                repository=native.AuthorizedTextAdmissionRepository(repository, check, fence),
                request=request,
                domain_contract=domain,
                semantic_profile=profile,
            )
        return publish_records(repository, request, domain, profile, check, fence)

    monkeypatch.setattr(native, "_descriptors", select)
    monkeypatch.setattr(native.records, "publish", publish)
