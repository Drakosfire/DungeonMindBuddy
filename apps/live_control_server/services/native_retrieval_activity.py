"""Live announcements for reads issued by the native acquisition owner."""


def announce_source_search():
    from .build_construction_stream import observe_retrieval

    observe_retrieval({'stage': 'source', 'operation': 'search', 'label': None})


def observed_native_source_reads(group):
    """Announce each granted source immediately before it is read."""
    from .build_construction_stream import observe_retrieval

    for row in group:
        label = row[2]
        observe_retrieval({'stage': 'source', 'operation': 'read', 'label': label[:128] if label else None})
        yield row
