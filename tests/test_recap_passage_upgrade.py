"""A checkpointed recap gains smaller Core passages without replacing old evidence."""

from alembic import command
from dungeonmind.application.vnext.native_source_access import open_admitted_native_span, search_admitted_native_spans

from application_state import cli
from application_state.config import APPLICATION_STATE_DSN_ENV
from application_state.content import pages
from apps.live_control_server import config
from apps.live_control_server.integrations.dungeonmind import native_recap_source_admission as geometry
from apps.live_control_server.integrations.dungeonmind.native_corpus_source import (
    _direct_recap_refs, prepare_native_source_context,
)
from apps.live_control_server.services.agent_graph_auth import NativeGraphPrincipal
from apps.live_control_server.services.page_search_backfill import reconcile_page_search
from tests.application_state.database_fixture import empty_app_state
from tests.test_demo_j1_native_world_source_admission import _committed_source
from tests.test_native_recap_source_admission import record_core_dsn as record_core_dsn


def test_acknowledged_recap_gains_passages_after_upgrade(
    tmp_path, monkeypatch, application_state_dsn, application_state_database, record_core_dsn,
):
    monkeypatch.setattr(config, "world_graph_authority_database_url", lambda: record_core_dsn)
    principal = NativeGraphPrincipal(role="gm", subject="local_operator", auth_method="local_operator")

    def sweep():
        return reconcile_page_search(tmp_path, world_id=world.world_id, authorize_world=lambda _: None)

    def passages():
        context = prepare_native_source_context(managed_world_id=world.world_id, principal=principal)
        item, = context.admitted_source_metadata
        refs, _, _ = _direct_recap_refs(context, item)
        return {ref: open_admitted_native_span(context.access, hit.pin).text for ref in refs
                for hit in search_admitted_native_spans(context.access, [ref], ("ferryman",)).matches}

    with empty_app_state(application_state_database) as dsn:
        monkeypatch.setenv(APPLICATION_STATE_DSN_ENV, dsn)
        command.upgrade(cli.alembic_config(), "20261228_0304")
        with monkeypatch.context() as old:
            old.setattr(cli, "_alembic_head", lambda: "20261228_0304")
            old.setattr(geometry, "_sentence_groups", lambda body, span, allowance: (span,))
            world, page = _committed_source(tmp_path, provisioned=True, markdown=(
                "# River\n" + "x" * 1800 + "\n\n# Gate\nThe ferryman arrived. " + "The tide rose. " * 200
            ))
            pages.update_page(page.document_id, world_id=world.world_id, expected_revision=page.revision,
                              recap_session=8, recap_campaign_id="winter-campaign")
            assert sweep().acknowledged == 1
            assert not sweep().pending
            before = passages()
            assert len(before) == 1

        cli.upgrade_to_head(dsn=dsn)
        refreshed = sweep()
        assert refreshed.acknowledged == 1 and not refreshed.pending
        after = passages()
        assert before.items() < after.items()
        assert min(map(len, after.values())) < len(next(iter(before.values())))
        assert sweep().acknowledged == 0
        assert passages() == after
