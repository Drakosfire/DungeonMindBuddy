"""Display lookup never supplies source authority or newer metadata as exact history."""
from types import SimpleNamespace as N
import pytest
from apps.live_control_server.services import native_source_display as display


def objects():
    artifact=N(source_artifact_id='source')
    revision=N(source_revision_id='revision',content_sha256='hash')
    return N(access=object(),authority=N(managed_world_id='world')),N(artifact=artifact,revision=revision),N(source_artifact=artifact,source_revision=revision)


@pytest.mark.parametrize('change',['exact','artifact','revision','hash','duplicate','unavailable','error'])
def test_opened_label_requires_exact_admitted_member_but_metadata_is_optional(monkeypatch,change):
    prepared,member,item=objects()
    if change in {'artifact','revision','hash'}:
        if change=='artifact':item.source_artifact=N(source_artifact_id='other')
        else:item.source_revision=N(source_revision_id='other' if change=='revision' else 'revision',content_sha256='other' if change=='hash' else 'hash')
    items=[item,item] if change=='duplicate' else [item]
    monkeypatch.setattr('dungeonmind.application.vnext.list_admitted_native_text_sources',lambda access:N(sources=items))
    calls=[]
    def metadata(items,world):
        calls.append((items,world))
        if change=='error':raise RuntimeError('metadata lookup unavailable')
        return [dict(status='unavailable' if change=='unavailable' else 'available',label='Recap',campaign_id='campaign',session_id='session',origin_matches_current_metadata=True)]
    monkeypatch.setattr(display,'source_display_metadata',metadata)
    label=display.opened_source_display_label(prepared,member)
    assert label==('Recap · campaign: campaign · session: session' if change=='exact' else None)
    assert len(calls)==(0 if change in {'artifact','revision','hash','duplicate'} else 1)


def test_old_page_label_stays_qualified_and_missing_names_stay_explicit():
    old=dict(status='available',label='Current page title',campaign_id=None,session_id=None,origin_matches_current_metadata=False)
    assert display.source_display_name(old,'Source')=='Current page title · current page label; selected source is an older revision'
    assert display.source_display_name(None,'Source')=='Source (source name unavailable)'



@pytest.mark.parametrize('change', ['exact', 'world', 'revision', 'hash', 'kind', 'opaque'])
def test_captured_session_requires_exact_registered_recap(monkeypatch, change):
    from application_state.source import service as sources

    _, _, item = objects()
    item.origin = N(namespace='dungeonbuddy.app-recap-source.v1',
                    object_id='app-artifact', revision_id='app-revision')
    item.source_artifact.source_classification = (
        'dungeonbuddy.source:worldbuilding' if change == 'kind' else 'dungeonbuddy.source:session_recap')
    metadata = dict(
        source_artifact_id='app-artifact',
        source_revision_id='other' if change == 'revision' else 'app-revision',
        content_sha256='other' if change == 'hash' else 'hash',
        world_id='world' if change == 'world' else 'world:test',
        campaign_id='private-campaign-id',
        session_id='opaque-session' if change == 'opaque' else 'session-9',
        source_domain='recap',
        lineage={'source_name': 'Named recap'},
    )

    def registered(*, bindings, world_id):
        assert bindings == [('app-artifact', 'hash')]
        assert world_id == 'world:test'
        return [N(**metadata, model_dump=lambda **_: metadata)]

    monkeypatch.setattr(sources, 'get_source_revision_metadata', registered)
    name = 'Source name unavailable' if change in {'world', 'revision', 'hash'} else 'Named recap'
    assert display.captured_source_presentation([item], display.GraphDisplayScope('world', 'world:test')) == {
        ('source', 'revision', 'hash'): (name, 9 if change == 'exact' else 'unestablished',
                                         metadata['campaign_id'] if change in {'exact', 'opaque'} else None)}


def test_page_display_selects_distinct_valid_origins_only(monkeypatch):
    from uuid import uuid4
    from application_state.content import pages

    ident = uuid4()
    calls = []

    def inventory(**filters):
        calls.append(filters)
        return [N(page=N(work_object_id=ident, world_id="world", title="Harbor",
                         campaign_id=None, object_revision=2))]

    monkeypatch.setattr(pages, "page_inventory", inventory)
    items = []
    for key in (str(ident), "opaque", str(ident)):
        _, _, item = objects()
        item.source_artifact.source_classification = "dungeonbuddy.source:worldbuilding"
        item.origin = N(namespace="dungeonbuddy.workspace-document-registry",
                        object_id=key, revision_id="registry-revision:2")
        items.append(item)
    rows = display.source_display_metadata(items, display.GraphDisplayScope("world", "world:test"))
    assert [row["label"] for row in rows] == ["Harbor", None, "Harbor"]
    assert calls == [dict(world_id="world", status=None, page_ids={ident})]
