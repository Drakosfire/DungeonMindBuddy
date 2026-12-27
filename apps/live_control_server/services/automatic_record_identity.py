"""Select admitted name matches, endpoints and chronology for a saved document."""

from dataclasses import dataclass
from functools import partial
import re
import sys

from dungeonmind.infrastructure.postgres.record_entity import open_record_object_if_active
from dungeonmind.infrastructure.postgres.record_matches import RecordMatchQuery, read_visible_record_matches
from dungeonmind.infrastructure.postgres.record_search import read_record_search_if_active

from graph_memory.anchor_quotes import normalize_for_match
from graph_memory.predicate_catalog import SOURCE_PRECEDENCE_PREDICATE
from graph_memory.vnext.domain_runtime import CAMPAIGN_SCOPE_AXIS

from ..integrations.dungeonmind import native_registry_source as native
from . import automatic_record_document as document
from .automatic_markdown_commit import AutomaticPublicationPinChanged


@dataclass(frozen=True)
class CandidateReader:
    repo: object
    binding: dict
    campaign: str | None
    head: object

    def check(self):
        if document.current(self.repo, self.binding) != self.head:
            raise AutomaticPublicationPinChanged("Candidate selection is no longer current")

    def _options(self):
        return dict(
            space_id=self.head.space_id, revision_id=self.head.revision_id,
            project=partial(document.projection, campaign=self.campaign),
            source_projection=native.project_current_document_sources,
        )

    def _authorized(self, space, revision):
        return (space, revision) == (self.head.space_id, self.head.revision_id) and document._allowed(self.binding)

    def _names(self, label):
        normalized = normalize_for_match(label)
        if not normalized:
            return set()
        # A normalized word survives Buddy's quote and dash folding. For a
        # punctuation-only name also nominate the alternate source spellings.
        message = label
        if not re.search(r"\w", normalized):
            from graph_memory.anchor_quotes import _DASH_FOLDS, _QUOTE_FOLDS
            message += " " + normalized + " " + "".join((*_DASH_FOLDS, *_QUOTE_FOLDS))
        query = RecordMatchQuery(message, "dnd5e:name", "dnd5e:classification", "dnd5e:summary")
        policy = document.projection(self.head, self.campaign)
        result = read_visible_record_matches(
            self.repo.record_database, query=query, request=policy.request,
            domain_contract=policy.domain_contract, semantic_profile=policy.semantic_profile,
            domain_policy=policy.domain_policy, source_projection=native.project_current_document_sources,
            authorize=lambda _, chosen, request: chosen == query and request == policy.request
            and document._allowed(self.binding), detail_subjects=lambda _: frozenset(),
        )
        if result.head != self.head:
            raise AutomaticPublicationPinChanged("Graph changed during candidate lookup")
        return {key for key, name in result.names if normalize_for_match(name) == normalized}

    def _subject(self, key, *, occurrence=None, include_campaigns=False):
        from .automatic_markdown_publication import _identity_rows, _occurrence_rows, _occurrence_witnesses

        with open_record_object_if_active(
            self.repo.record_database, **self._options(), entity_id=key, expand_related=False,
            authorize=lambda _, space, revision, selected: selected == key and self._authorized(space, revision),
        ) as item:
            if item is None or item.subject is None or item.subject.completeness.status != "complete":
                raise ValueError("Incomplete candidate lookup")
            assertions = item.subject.assertions if item.subject.found else ()
            identities, scoped = _identity_rows(
                {a.assertion_id: a for a in assertions}, self.campaign, include_campaigns,
            )
            matched = frozenset()
            if occurrence:
                admission, spans, session, label = occurrence
                eligible = _occurrence_rows(identities, self.campaign, session, label)
                matched = _occurrence_witnesses(item.support, admission, spans, eligible)
            return identities, tuple(scoped.values()), matched

    def map_candidates(self, label):
        """A namesake even in another campaign makes a World map label ambiguous."""
        candidates = []
        for key in sorted(self._names(label)):
            rows, _, _ = self._subject(key, include_campaigns=True)
            candidates.extend(rows)
        self.check()
        return tuple(candidates)

    def identity(self, record, quotes, blocks, session, admission, spans):
        from .automatic_markdown_publication import _candidate_identity, _linked_ids

        linked = _linked_ids(record, blocks)
        keys = linked if linked else self._names(record.label)
        identities = []
        matched = set()
        for key in sorted(keys):
            rows, _, supported = self._subject(
                key, occurrence=(admission, spans, session, record.label) if session is not None and not linked else None,
            )
            identities.extend(rows)
            matched.update(supported)
        self.check()
        return _candidate_identity(
            record, identities, self.campaign, quotes, blocks, observed_session=session,
            occurrence_ids=matched,
        )

    def edge(self, source, target, *, precedence):
        identities, assertions = [], []
        seen = set()
        pending = [source, target]
        while pending:
            key = pending.pop()
            if key in seen:
                continue
            seen.add(key)
            rows, facts, _ = self._subject(key)
            if key in (source, target):
                identities.extend(rows)
            assertions.extend(facts)
            if precedence:
                pending.extend(
                    claim.value.entity_id for claim in facts
                    if claim.predicate == f"dungeonbuddy.custom:{SOURCE_PRECEDENCE_PREDICATE}"
                    and claim.value.kind == "entity_ref"
                )
        self.check()
        return identities, assertions

    def timeline(self, entity_id, predicate):
        from .automatic_markdown_relationships import relationship_predicate_is_declared

        # Placement is optional. A legacy World can admit an observed event
        # without declaring the custom timeline relationship.
        profile = document.projection(self.head, self.campaign).semantic_profile
        if not relationship_predicate_is_declared(profile, predicate):
            return None
        term = "dungeonbuddy:campaign"
        result = read_record_search_if_active(
            self.repo.record_database, **self._options(), query=term, limit=sys.maxsize,
            authorize=lambda _, space, revision, q, limit: q == term and limit == sys.maxsize
            and self._authorized(space, revision),
        )
        if result is None or result.completeness.status != "complete":
            raise ValueError("Incomplete campaign timeline lookup")
        timelines = {
            claim.subject_entity_id for hit in result.hits for claim in hit.admitted_match_assertions
            if claim.predicate == "dnd5e:classification" and claim.value.kind == "term_ref"
            and claim.value.term == term and [(s.axis, s.value) for s in claim.metadata.scope]
            == [(CAMPAIGN_SCOPE_AXIS, self.campaign)]
        }
        timeline = next(iter(timelines)) if len(timelines) == 1 else None
        if timeline and entity_id:
            _, facts, _ = self._subject(entity_id)
            if any(a.predicate == predicate and a.value.kind == "entity_ref"
                   and a.value.entity_id == timeline for a in facts):
                timeline = None
        self.check()
        return timeline


def select(repo, binding, campaign):
    head = document.current(repo, binding)
    return CandidateReader(repo, binding, campaign, head) if head is not None else None
