from types import SimpleNamespace as Row

from dungeonmind.application.vnext.records import ParsedEntityRefValue
from apps.live_control_server.services import retrieval_neighborhood_sample as sample


def test_sample_reuses_only_same_scope_admitted_entities_and_non_walked_links(monkeypatch):
    def edge(key, source, target):
        return Row(assertion_id=key, subject_entity_id=source, value=ParsedEntityRefValue(target))

    def entity(node, *edges, revision='rev', world='native'):
        return Row(found=True, completeness=Row(status='complete'), assertions=edges,
                   identity=Row(entity_id=node, revision_id=revision, space_id=world))

    entities = {
        'root': entity('root', edge('extra', 'root', 'neighbor'), edge('walked', 'root', 'neighbor'),
                       edge('other-revision', 'root', 'foreign'), edge('other-world', 'root', 'elsewhere'),
                       edge('unknown', 'root', 'unknown')),
        'neighbor': entity('neighbor'),
        'foreign': entity('foreign', revision='older'),
        'elsewhere': entity('elsewhere', world='elsewhere'),
    }
    monkeypatch.setattr(sample, 'map_entity_result', lambda _entity, identity, **_:
                        Row(label=identity, kind='location'))
    result = sample.sample_admitted_neighborhood(
        world_id='native', revision_id='rev', entities=entities, roots={'root'},
        hops=[Row(relationship_id='walked')],
    )
    assert result == {
        'revision_id': 'rev',
        'nodes': [{'node_id': node, 'label': node, 'kind': 'location'} for node in ('root', 'neighbor')],
        'links': [{'relationship_id': 'extra', 'source_node_id': 'root', 'target_node_id': 'neighbor'}],
    }


def test_sample_bounds_nodes_and_relationships(monkeypatch):
    root_edges = tuple(
        Row(assertion_id=f'edge-{n:03}', subject_entity_id='root',
            value=ParsedEntityRefValue(f'neighbor-{n // 2:03}')) for n in range(100)
    )

    def entity(node, edges=()):
        return Row(found=True, completeness=Row(status='complete'), assertions=edges,
                   identity=Row(entity_id=node, revision_id='rev', space_id='native'))

    entities = {'root': entity('root', root_edges)}
    entities.update({f'neighbor-{n:03}': entity(f'neighbor-{n:03}') for n in range(50)})
    monkeypatch.setattr(sample, 'map_entity_result', lambda _entity, identity, **_:
                        Row(label=identity, kind='location'))
    result = sample.sample_admitted_neighborhood(
        world_id='native', revision_id='rev', entities=entities, roots={'root'}, hops=(),
    )
    assert len(result['links']) == sample.MAX_SAMPLE_LINKS
    assert len(result['nodes']) <= sample.MAX_SAMPLE_NODES
