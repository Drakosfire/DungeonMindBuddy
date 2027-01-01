"""Select visible seeds and ranked hits before requesting display records."""

from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass

from dungeonmind.application.vnext import EntityReadService, SearchReadService
from dungeonmind.application.vnext.entity_reads import (
    CompleteEntityLookupResult,
    EntityLookupResult,
)
from dungeonmind.application.vnext.ports import KnowledgeSourceReader
from dungeonmind.application.vnext.search import SearchHit
from dungeonmind.application.vnext.search_normalize import normalize_search_query
from dungeonmind.infrastructure.postgres.record_search_display import (
    open_record_search_if_active,
    read_record_search_subjects_if_active,
)

from apps.live_control_server.integrations.dungeonmind import (
    native_registry_source as native,
)

from .native_graph_inspection import (
    InspectionUnavailable,
    _pinned,
    _shared_parsed_cache,
    _search_subjects,
)
from .native_graph_record_assertion import _check_entity, _options

_LIMIT = 20


@dataclass(frozen=True)
class Selection:
    ids: tuple[str, ...]
    missing: list[str]
    reasons: dict[str, list[str]]
    truncated: bool
    hits: tuple[SearchHit, ...]


@dataclass(frozen=True)
class SearchRows:
    selection: Selection
    complete: dict[str, CompleteEntityLookupResult]
    subjects: dict[str, EntityLookupResult]
    source_reader: KnowledgeSourceReader
    publication_revision: Callable[[str, str], str | None] | None = None

    @property
    def evidence_by_id(self):
        return {
            ref.evidence_ref_id: ref
            for row in self.complete.values()
            for ref in row.evidence
        }


def _selection(request, search, present, hits):
    reasons = {hit.entity.entity_id: list(hit.match_kinds) for hit in hits}
    for seed in present:
        reasons.setdefault(seed, []).append("exact_seed")
    others = [key for key in reasons if key not in present]
    remaining = max(request.bounds.max_nodes - len(present), 0)
    return Selection(
        (*present, *others[:remaining]),
        sorted(set(request.seed_node_ids) - set(present)),
        reasons,
        len(others) > remaining or search.completeness.status != "complete",
        hits,
    )


def _snapshot_rows(bound, pin, principal, request):
    current, read, _, _, _ = _pinned(pin, principal, parsed_cache=_shared_parsed_cache)
    if current != bound:
        raise InspectionUnavailable("native_inspection_binding_changed")
    search = SearchReadService().search_entities(read, request.query_text, limit=_LIMIT)
    reader = EntityReadService()

    def complete_batch(ids):
        if not ids:
            return {}
        return {
            entity.identity.entity_id: entity
            for entity in reader.get_complete_entities(read, ids)
        }

    seeds = request.seed_node_ids
    unproven = (
        hit.entity.entity_id for hit in search.hits if not hit.admitted_match_assertions
    )
    complete = complete_batch(tuple(dict.fromkeys((*seeds, *unproven))))
    present = sorted(seed for seed in set(seeds) if complete[seed].assertions)
    hits = tuple(
        hit
        for hit in search.hits
        if hit.admitted_match_assertions or complete[hit.entity.entity_id].assertions
    )
    selection = _selection(request, search, present, hits)
    complete.update(
        complete_batch([key for key in selection.ids if key not in complete])
    )
    return SearchRows(
        selection,
        {key: complete[key] for key in selection.ids},
        _search_subjects(read, selection.ids),
        read.source_reader,
    )


def _check_matches(matches, pin, query, seeds):
    identity = matches.identity
    keys = [hit.entity.entity_id for hit in matches.hits]
    if (
        (identity.space_id, identity.revision_id)
        != (pin.native_world_id, pin.revision_id)
        or matches.normalized_query != normalize_search_query(query)
        or matches.limit != _LIMIT
        or len(keys) > _LIMIT
        or len(keys) != len(set(keys))
        or matches.visible_seeds
        != tuple(sorted(set(seeds).intersection(matches.visible_seeds)))
    ):
        raise InspectionUnavailable("native_inspection_search_unavailable")


@contextmanager
def open_search(bound, pin, principal, request):
    repo = native.read_repository()
    if type(repo) is native.GraphReadRepository:
        query = request.query_text
        seeds = tuple(request.seed_node_ids)
        options = _options(bound, pin, principal, (query, _LIMIT, seeds))
        check = options.pop("authorize")

        def authorize(conn, space, revision, text, limit, keys):
            return check(conn, space, revision, (text, limit, keys))

        def select(matches):
            _check_matches(matches, pin, query, seeds)
            return _selection(request, matches, matches.visible_seeds, matches.hits)

        with open_record_search_if_active(
            repo.record_database,
            query=query,
            limit=_LIMIT,
            seed_ids=seeds,
            authorize=authorize,
            select_display=lambda matches: select(matches).ids,
            **options,
        ) as rows:
            if rows is not None:
                selection = select(rows.matches)
                ids = selection.ids
                if (
                    len(rows.complete) != len(ids)
                    or len(rows.subjects) != len(ids)
                    or not callable(rows.publication_revision)
                ):
                    raise InspectionUnavailable("native_inspection_search_unavailable")
                for key, complete, subject in zip(
                    ids, rows.complete, rows.subjects, strict=True
                ):
                    _check_entity(pin, key, complete)
                    _check_entity(pin, key, subject)
                    if (
                        not complete.found
                        or not complete.assertions
                        or not subject.found
                    ):
                        raise InspectionUnavailable(
                            "native_inspection_search_unavailable"
                        )
                yield SearchRows(
                    selection,
                    dict(zip(ids, rows.complete, strict=True)),
                    dict(zip(ids, rows.subjects, strict=True)),
                    rows.source_reader,
                    rows.publication_revision,
                )
                return
    yield _snapshot_rows(bound, pin, principal, request)


def navigation_subjects(bound, pin, principal, request):
    rows = record_navigation_subjects(
        bound, pin, principal, request.query_text, request.bounds.max_nodes,
    )
    if rows is not None:
        return rows

    current, read, _, _, _ = _pinned(pin, principal, parsed_cache=_shared_parsed_cache)
    if current != bound:
        raise InspectionUnavailable("native_inspection_binding_changed")
    search = SearchReadService().search_entities(read, request.query_text, limit=_LIMIT)
    hits = tuple(hit for hit in search.hits if hit.admitted_match_assertions)
    ids = tuple(hit.entity.entity_id for hit in hits[:request.bounds.max_nodes])
    return hits, search.completeness, _search_subjects(read, ids)


def record_navigation_subjects(bound, pin, principal, query, cap):
    """Only matched subject claims from active records contribute navigation labels."""
    repo = native.read_repository()
    if type(repo) is not native.GraphReadRepository:
        return None
    options = _options(bound, pin, principal, (query, _LIMIT, cap))
    check = options.pop("authorize")

    def authorize(conn, space, revision, text, limit, subject_limit):
        return check(conn, space, revision, (text, limit, subject_limit))

    result = read_record_search_subjects_if_active(
        repo.record_database,
        query=query,
        limit=_LIMIT,
        subject_limit=cap,
        authorize=authorize,
        **options,
    )
    if result is not None:
        matches = result.matches
        _check_matches(matches, pin, query, ())
        if len(result.subjects) != min(cap, len(matches.hits)) or any(
            not hit.admitted_match_assertions for hit in matches.hits
        ):
            raise InspectionUnavailable("native_inspection_search_unavailable")
        subjects = {}
        for hit, row in zip(matches.hits[:cap], result.subjects, strict=True):
            key = hit.entity.entity_id
            _check_entity(pin, key, row)
            if not row.found or not row.assertions:
                raise InspectionUnavailable("native_inspection_search_unavailable")
            subjects[key] = row
        return matches.hits, matches.completeness, subjects
    return None
