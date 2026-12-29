"""Author-selected identities and immutable context snapshots; never Graph facts."""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
from typing import Annotated, Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from .native_plan_assertions import NativePlanAssertionReadV1, NativePlanAssertionReadV2, compact_assertion_read
from .native_plan_statements import NativePlanStatementReadV1

POLICY = 'authored_graph_reference_context_v1'


def digest(value):
    return sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(',', ':'), allow_nan=False).encode()).hexdigest()


class Closed(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True, populate_by_name=True)


class AuthoredGraphReferenceV1(Closed):
    schema_: Literal['dmb_authored_graph_reference_v1'] = Field(default='dmb_authored_graph_reference_v1', alias='schema')
    managed_world_id: str
    native_world_id: str
    binding_version: int = Field(strict=True, ge=1)
    graph_revision: str
    node_id: str
    label: str  # Author-facing selection text, not a claim or an evidence source.

    @field_validator('managed_world_id', 'native_world_id', 'graph_revision', 'node_id', 'label')
    @classmethod
    def nonblank(cls, value):
        if not value.strip():
            raise ValueError('A Graph reference needs a nonblank identity and label')
        return value

    def identity(self):
        return self.managed_world_id, self.native_world_id, self.node_id

    def basis(self):
        return self.model_dump(mode='json', by_alias=True, exclude={'label'})


def effective_references(*groups):
    """Collapse identical scoped selections, refusing conflicting origin snapshots."""
    chosen = {}
    for group in groups:
        for ref in group:
            old = chosen.get(ref.identity())
            if old is not None and old.basis() != ref.basis():
                raise ValueError('The same reference has conflicting selection snapshots; choose it again')
            chosen.setdefault(ref.identity(), ref)
    return tuple(chosen.values())


class AuthoredGraphReferencesV1(Closed):
    schema_: Literal['dmb_authored_graph_references_v1'] = Field(default='dmb_authored_graph_references_v1', alias='schema')
    references: tuple[AuthoredGraphReferenceV1, ...]

    @model_validator(mode='after')
    def distinct(self):
        if effective_references(self.references) != self.references:
            raise ValueError('Reference inputs must contain distinct scoped objects')
        return self

    @property
    def sha256(self):
        return digest(self.model_dump(mode='json', by_alias=True))

    def require_world(self, world):
        if any(ref.managed_world_id != world for ref in self.references):
            raise ValueError('Reference belongs to a different managed World')


class AuthoredSourceReferenceV1(Closed):
    """An author-selected exact native body/section; never source admission."""
    schema_: Literal['dmb_authored_source_reference_v1'] = Field(default='dmb_authored_source_reference_v1', alias='schema')
    managed_world_id: str = Field(min_length=1)
    native_world_id: str = Field(min_length=1)
    binding_version: int = Field(strict=True, ge=1)
    knowledge_revision: str = Field(min_length=1)
    source_artifact_id: str = Field(min_length=1)
    source_revision_id: str = Field(min_length=1)
    evidence_ref_id: str = Field(min_length=1)
    content_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    selection_kind: Literal['section', 'full_document']
    section_id: str | None = Field(default=None, pattern=r'^[a-f0-9]{64}$')
    label: str = Field(min_length=1)

    @model_validator(mode='after')
    def exact_selection(self):
        if (self.selection_kind == 'section') != (self.section_id is not None):
            raise ValueError('A source reference requires an explicit section or full-document selector')
        if any(not value.strip() for value in (self.managed_world_id, self.native_world_id,
                self.knowledge_revision, self.source_artifact_id, self.source_revision_id,
                self.evidence_ref_id, self.label)):
            raise ValueError('Source reference identity and label must be nonblank')
        return self

    def identity(self):
        return (self.managed_world_id, self.native_world_id, 'source',
                self.source_artifact_id, self.source_revision_id, self.section_id)

    def basis(self):
        return self.model_dump(mode='json', by_alias=True, exclude={'label'})


AuthoredReference = Annotated[AuthoredGraphReferenceV1 | AuthoredSourceReferenceV1,
                              Field(discriminator='schema_')]


class AuthoredReferencesV2(AuthoredGraphReferencesV1):
    """One current selection bundle; object and source owners stay distinct."""
    schema_: Literal['dmb_authored_references_v2'] = Field(default='dmb_authored_references_v2', alias='schema')
    references: tuple[AuthoredReference, ...]


AuthoredReferenceInput = Annotated[AuthoredGraphReferencesV1 | AuthoredReferencesV2,
                                  Field(discriminator='schema_')]


def matches_binding(ref, binding):
    return (ref.managed_world_id, ref.native_world_id, ref.binding_version) == (
        binding.managed_world_id, binding.native_world_id, binding.binding_version)


def object_selections(references, *, binding=None):
    return tuple(ref for ref in (() if references is None else references.references)
                 if isinstance(ref, AuthoredGraphReferenceV1) and (binding is None or matches_binding(ref, binding)))


class BuildAuthoredReferenceAuthorizedV2(Closed):
    """Human input grants one native object read; no provider vote is borrowed."""
    kind: Literal['build_authored_reference_authorized_v2'] = 'build_authored_reference_authorized_v2'
    event_id: UUID
    sequence: int = Field(strict=True, ge=0)
    capture_event_id: UUID
    node_id: str = Field(min_length=1)
    context_receipt_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    execution_policy_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    query_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')


class BuildAuthoredReferenceReadV2(Closed):
    kind: Literal['build_authored_reference_read_v2'] = 'build_authored_reference_read_v2'
    event_id: UUID
    sequence: int = Field(strict=True, ge=0)
    capture_event_id: UUID
    authorization_event_id: UUID
    node_id: str = Field(min_length=1)
    statement_reads: tuple[NativePlanStatementReadV1, ...]
    assertion_reads: tuple[NativePlanAssertionReadV1, ...]
    unavailable_statement_ids: tuple[str, ...]
    unavailable_assertion_ids: tuple[str, ...]
    status: Literal['complete', 'partial']

    @model_validator(mode='after')
    def distinct_inventory(self):
        for reads, unavailable in (
            ([r.support.statement_id for r in self.statement_reads], self.unavailable_statement_ids),
            ([r.assertion.assertion_id for r in self.assertion_reads], self.unavailable_assertion_ids),
        ):
            if (len(reads) != len(set(reads)) or len(unavailable) != len(set(unavailable))
                    or set(reads) & set(unavailable)):
                raise ValueError('Authored native read repeats or contradicts its inventory')
        if self.status == 'complete' and (self.unavailable_statement_ids or self.unavailable_assertion_ids):
            raise ValueError('Authored native read cannot hide unavailable support')
        return self


class BuildAuthoredReferenceReadV3(BuildAuthoredReferenceReadV2):
    """Current shared human read; source text remains with its Core owner."""
    kind: Literal['build_authored_reference_read_v3'] = 'build_authored_reference_read_v3'
    assertion_reads: tuple[NativePlanAssertionReadV2, ...]


class WorldSourceUnavailableV1(Closed):
    """An exact selection that could not be opened. Carries no evidence."""
    kind: Literal["world_source_unavailable_v1"] = "world_source_unavailable_v1"
    event_id: UUID
    sequence: int = Field(strict=True, ge=0)
    capture_event_id: UUID
    reference_index: int = Field(strict=True, ge=0)
    authorization_event_id: UUID | None = None


def world_preparation(execution):
    """The World intent owns the selection. Only settled discovery enables reads."""
    from .native_execution import NativeWorldActionV1
    from .native_play_source_settlement import NativePlaySourceSettledV1, world_page_only
    action = getattr(execution.policy, "action", None)
    if (type(action) is NativeWorldActionV1 and action.intent.authored_references is not None
            and not world_page_only(execution)):
        return next((row for row in execution.events if type(row) is NativePlaySourceSettledV1), None)
    return None


def native_references(execution):
    """Read actual native author intent; no classic policy is projected.

    Captured/read wire names retain their original Build spelling. Their exact
    intent, context and read bindings are shared; no second event ledger exists.
    """
    from .native_execution import NativeBuildActionV1, NativePlanActionV1, NativePlayActionV1, NATIVE_PLAN_ACTION_TYPES
    from . import types as t
    if isinstance(execution, t.PlayWorldGraphExecutionV1):
        ctx = execution.policy.authored_source_context
        return ctx.references if ctx is not None else None
    action = execution.policy.action
    if type(action) is NativePlayActionV1:
        return action.intent.authored_references
    if (prepared := world_preparation(execution)) is not None:
        from .native_corpus import NativeCorpusAuthorityV1
        return action.intent.authored_references if type(prepared.authority) is NativeCorpusAuthorityV1 else None
    if type(action) is NativeBuildActionV1 and type(action.intent) is t.BuildGraphIntentV2:
        return action.intent.authored_references
    if type(action) in NATIVE_PLAN_ACTION_TYPES and type(action.intent) in (t.SubmittedTurnIntentV3, t.SubmittedTurnIntentV4):
        return action.intent.authored_references
    return None


def validate_native_execution(execution):
    """The existing author-input owner binds native captures and read pairs."""
    from . import types as t
    references = native_references(execution)
    rows = [e for e in execution.events if isinstance(e, (
        t.BuildAuthoredReferencesCapturedV1, BuildAuthoredReferenceAuthorizedV2,
        BuildAuthoredReferenceReadV2, WorldSourceUnavailableV1))]
    if references is None:
        if rows:
            raise ValueError('Native authored events require the actual reference-aware intent')
        return
    captures = [e for e in rows if isinstance(e, t.BuildAuthoredReferencesCapturedV1)]
    prepared = world_preparation(execution)
    capture_sequence = prepared.sequence + 1 if prepared is not None else 0
    if not captures:
        if rows or references.references and len(execution.events) > capture_sequence:
            raise ValueError('Native author input must be captured before provider or work activity')
        return
    if len(captures) != 1:
        raise ValueError('Native author input can be captured once')
    captured = captures[0]
    if (captured.sequence != capture_sequence or captured.references != references
            or captured.submitted_intent_fingerprint != t.submitted_turn_intent_fingerprint_v2(execution.policy.action.intent)):
        raise ValueError('Native author input differs from its submitted intent')
    from .native_execution import NativeBuildQuerySettledV1

    settlement = next((event for event in execution.events if type(event) is NativeBuildQuerySettledV1), None)
    if prepared is not None and captured.read_graph_revision != prepared.authority.revision_id:
        raise ValueError("World selection requires the admitted source revision")
    query_sha256 = settlement.query.sha256 if settlement is not None else execution.policy.native_query_sha256
    if prepared is not None:
        query_sha256 = getattr(prepared.query, "sha256", None)
    grants, reads = {}, set()
    nodes = {ref.node_id for ref in object_selections(references, binding=prepared.authority if prepared else None)}
    for event in rows:
        if event is captured:
            continue
        if type(event) is WorldSourceUnavailableV1:
            if (prepared is None or event.sequence <= captured.sequence or event.capture_event_id != captured.event_id
                    or event.reference_index >= len(references.references)):
                raise ValueError("Unavailable reference requires its exact World selection")
            item = references.references[event.reference_index]
            if isinstance(item, AuthoredSourceReferenceV1):
                if event.authorization_event_id is not None:
                    raise ValueError("A selected source cannot borrow a Graph grant")
            else:
                grant = grants.get(item.node_id)
                if (not matches_binding(item, prepared.authority) or grant is None
                        or event.authorization_event_id != grant.event_id or item.node_id in reads):
                    raise ValueError("Unavailable object requires its original unresolved grant")
                reads.add(item.node_id)
            continue
        if event.capture_event_id != captured.event_id or event.node_id not in nodes:
            raise ValueError('Native authored read has no exact captured selection')
        if isinstance(event, BuildAuthoredReferenceAuthorizedV2):
            if (event.node_id in grants or event.sequence <= captured.sequence
                    or (settlement is not None and event.sequence <= settlement.sequence)
                    or event.query_sha256 != query_sha256
                    or event.context_receipt_sha256 != execution.context_receipt_sha256
                    or event.execution_policy_sha256 != execution.execution_policy_sha256):
                raise ValueError('Native human grant differs from its frozen context or is repeated')
            grants[event.node_id] = event
        else:
            grant = grants.get(event.node_id)
            if (grant is None or event.authorization_event_id != grant.event_id
                    or event.sequence <= grant.sequence or event.node_id in reads):
                raise ValueError('Native human result lacks its unique earlier grant')
            reads.add(event.node_id)


def validate_native_context(query, execution):
    """Join human input to Core catalogs; Core alone admits source material."""
    from . import types as t
    from .native_plan_assertions import NativeGraphQueryV3, NativeGraphQueryV4
    from .native_plan_statements import validate_record_reads
    from .native_context import NativeBuildQueryPendingV1

    references = native_references(execution)
    if isinstance(query, NativeBuildQueryPendingV1):
        authority = query.authority
        if any((ref.managed_world_id, ref.native_world_id, ref.binding_version) !=
                (authority.managed_world_id, authority.native_world_id, authority.binding_version)
                for ref in object_selections(references)):
            raise ValueError('Pending authored references differ from their World binding')
        if any(isinstance(event, (BuildAuthoredReferenceAuthorizedV2, BuildAuthoredReferenceReadV2))
               for event in execution.events):
            raise ValueError('Pending authored references cannot read before query settlement')
        if any(isinstance(event, t.BuildAuthoredReferencesCapturedV1)
               and event.read_graph_revision != authority.revision_id for event in execution.events):
            raise ValueError('Pending author capture changed the current read revision')
        return
    prepared = world_preparation(execution)
    objects = object_selections(references, binding=prepared.authority if prepared else None)
    if not isinstance(query, NativeGraphQueryV3):
        if objects:
            from .native_plan_statements import NativePlanQueryUnavailableV1
            if prepared is None or type(query) is not NativePlanQueryUnavailableV1:
                raise ValueError('Native authored selections require their Core target catalog')
        return
    if references is None:
        if isinstance(query, NativeGraphQueryV4) and not query.authored_targets:
            return  # Current object navigation does not fabricate authored targets.
        raise ValueError('Native authored catalog requires its actual reference-aware author intent')
    authority = query.authority
    if authority.scope_mode != 'world' or authority.campaign_id is not None:
        raise ValueError('Authored targets require their exact World scope')
    if [(target.node_id, target.selection_revision_id) for target in query.authored_targets] != [
            (ref.node_id, ref.graph_revision) for ref in objects]:
        raise ValueError('Native authored catalog changed its original selection snapshots')
    if any(not matches_binding(ref, authority) for ref in objects):
        raise ValueError('Native authored catalog differs from its selected World binding')
    targets = {target.node_id: target for target in query.authored_targets}
    for event in execution.events:
        if event.kind == 'build_authored_references_captured_v1' and event.read_graph_revision != authority.revision_id:
            raise ValueError('Native author capture changed the current read revision')
        if not isinstance(event, BuildAuthoredReferenceReadV2):
            continue
        target = targets[event.node_id]
        for records, matches, unavailable, assertion in (
            (event.statement_reads, {m.statement_id: m for m in target.matches}, event.unavailable_statement_ids, False),
            (event.assertion_reads, {m.assertion_id: m for m in target.assertion_matches}, event.unavailable_assertion_ids, True),
        ):
            ids = {r.assertion.assertion_id if assertion else r.support.statement_id for r in records}
            if set(matches) != ids | set(unavailable):
                raise ValueError('Native human result changed its exact Core support inventory')
            validate_record_reads(authority, records, matches, assertion=assertion)
        partial = target.status != 'complete' or bool(event.unavailable_statement_ids or event.unavailable_assertion_ids)
        if (event.status == 'partial') != partial:
            raise ValueError('Native human result must preserve unavailable or partial support')


def validate_native_capture_identity(execution, *, turn_id, conversation_id, attempt, fingerprint, allow_prior_attempt=False):
    from . import types as t
    for event in execution.events:
        if isinstance(event, t.BuildAuthoredReferencesCapturedV1) and (
                event.turn_id != turn_id or event.conversation_id != conversation_id
                or (not 1 <= event.attempt <= attempt if allow_prior_attempt else event.attempt != attempt)
                or event.submitted_intent_fingerprint != fingerprint):
            raise ValueError('Native author capture belongs to another request or attempt')


def capture_native_input(turn, *, event_id):
    from . import types as t
    if isinstance(turn.graph_context_receipt, t.PlayWorldGraphContextReceiptV1):
        from .play_authored_sources import capture_input
        return capture_input(turn, event_id=event_id)
    from .native_reads import _owner, validate_execution_binding
    receipt, execution = _owner(turn)
    references = native_references(execution)
    if references is None or not references.references:
        raise ValueError('Native capture requires actual nonempty authored selections')
    from .native_plan_statements import NativePlanQueryV1
    # Object support belongs to the admitted Graph query even when corpus access
    # is unavailable. Source-only turns keep their admitted corpus revision.
    prepared = world_preparation(execution)
    query = receipt.native_query
    read_revision = (prepared.authority.revision_id if prepared is not None
                     else query.authority.revision_id if isinstance(query, NativePlanQueryV1)
                     else receipt.source_authority.revision_id)
    event = t.BuildAuthoredReferencesCapturedV1(kind='build_authored_references_captured_v1',
        event_id=event_id, sequence=len(execution.events), references=references,
        read_graph_revision=read_revision,
        turn_id=turn.turn_id, conversation_id=turn.conversation_id, attempt=turn.attempt,
        submitted_intent_fingerprint=turn.submitted_intent_fingerprint_v2)
    validate_execution_binding(receipt, execution.model_copy(update={'events': [*execution.events, event]}))
    return event


def authorize_native_reference(turn, *, event_id, node_id):
    from .native_execution import effective_native_query
    from .native_plan_assertions import NativeGraphQueryV3
    from .native_reads import _owner, validate_execution_binding
    receipt, execution = _owner(turn)
    query = effective_native_query(receipt, execution)
    if not isinstance(query, NativeGraphQueryV3):
        raise ValueError("Native human grant requires its settled target query")
    captured = capture(execution)
    event = BuildAuthoredReferenceAuthorizedV2(event_id=event_id, sequence=len(execution.events),
        capture_event_id=captured.event_id, node_id=node_id,
        context_receipt_sha256=execution.context_receipt_sha256,
        execution_policy_sha256=execution.execution_policy_sha256,
        query_sha256=query.sha256)
    validate_execution_binding(receipt, execution.model_copy(update={'events': [*execution.events, event]}))
    return event


def observe_native_reference(turn, *, event_id, authorization_event_id, materialize):
    from .native_reads import _owner, validate_execution_binding
    receipt, execution = _owner(turn)
    grants = [e for e in execution.events if isinstance(e, BuildAuthoredReferenceAuthorizedV2)
        and e.event_id == authorization_event_id]
    if len(grants) != 1:
        raise ValueError('Native human observation requires its retained grant')
    grant = grants[0]
    support = materialize(deepcopy(grant))
    if support is None and world_preparation(execution) is not None:
        refs = capture(execution).references.references
        authority = world_preparation(execution).authority
        index = next(i for i, ref in enumerate(refs)
                     if getattr(ref, "node_id", None) == grant.node_id and matches_binding(ref, authority))
        return WorldSourceUnavailableV1(event_id=event_id, sequence=len(execution.events),
            capture_event_id=grant.capture_event_id, reference_index=index, authorization_event_id=grant.event_id)
    if support.query_sha256 != grant.query_sha256 or support.node_id != grant.node_id:
        raise ValueError('Native human materialization changed its query or target')
    event = BuildAuthoredReferenceReadV3(event_id=event_id, sequence=len(execution.events),
        assertion_reads=tuple(compact_assertion_read(read) for read in support.assertion_reads),
        capture_event_id=grant.capture_event_id, authorization_event_id=grant.event_id,
        **{name: getattr(support, name) for name in ('node_id', 'statement_reads',
            'unavailable_statement_ids', 'unavailable_assertion_ids', 'status')})
    validate_execution_binding(receipt, execution.model_copy(update={'events': [*execution.events, event]}))
    return event


def validate_native_source_read(execution, event):
    captured = capture(execution)
    if event.capture_event_id != captured.event_id or event.sequence <= captured.sequence:
        raise ValueError('Human source read lacks its exact earlier input')
    if event.reference_index >= len(captured.references.references):
        raise ValueError('Human source read names an absent selection')
    ref = captured.references.references[event.reference_index]
    if not isinstance(ref, AuthoredSourceReferenceV1):
        raise ValueError('Human source read cannot borrow an object selection')
    from .types import canonical_sha256
    prepared = world_preparation(execution)
    validate_selected_source_read(ref, event.catalog, event.excerpt,
        authority_sha256=canonical_sha256(prepared.authority) if prepared else execution.policy.source_authority_sha256)


def validate_selected_source_read(ref, catalog, excerpt, *, authority_sha256):
    """Join an already admitted Core read to exact human intent, without a ledger layout.

    The caller owns source admission and the immutable authority commitment. This
    check neither obtains that authority nor creates a model-issued read grant.
    """
    from .native_corpus import NativePublishedPassage, full_document_section, verify_published_recap_excerpt
    if not isinstance(ref, AuthoredSourceReferenceV1):
        raise ValueError('Human source read requires its actual source selection')
    authority, member = catalog.authority, catalog.source
    if (digest(authority.model_dump(mode='json', by_alias=True)) != authority_sha256
            or (ref.managed_world_id, ref.native_world_id, ref.binding_version) != (
                authority.managed_world_id, authority.native_world_id, authority.binding_version)
            or (ref.source_artifact_id, ref.source_revision_id, ref.content_sha256, ref.evidence_ref_id) != (
                member.artifact.source_artifact_id, member.revision.source_revision_id,
                member.revision.content_sha256, member.evidence_ref_id)):
        raise ValueError('Human source acquisition changed its frozen scope or selected source')
    full = ref.selection_kind == 'full_document'
    if isinstance(catalog, NativePublishedPassage):
        if full or catalog.sections[0].section_id != ref.section_id:
            raise ValueError('Human recap acquisition requires its explicitly selected published passage')
        verify_published_recap_excerpt(catalog, excerpt)
        return
    section = full_document_section(catalog) if full else next(
        (row for row in catalog.sections if row.section_id == ref.section_id), None)
    if (section is None or excerpt.catalog_sha256 != catalog.catalog_sha256
            or excerpt.section != section
            or excerpt.selector_policy != ('native_full_document_v1' if full else 'markdown_sections_v1')
            or not full and section.byte_start == 0 and section.byte_end == catalog.body_bytes):
        raise ValueError('Human source acquisition changed its explicitly selected extent')


def observe_native_source_reference(turn, *, event_id, reference_index, materialize):
    from . import types as t
    if isinstance(turn.graph_context_receipt, t.PlayWorldGraphContextReceiptV1):
        from .play_authored_sources import observe_source
        return observe_source(turn, event_id=event_id, reference_index=reference_index, materialize=materialize)
    from .native_reads import _owner, validate_execution_binding
    from .native_corpus import NativeAuthoredSourceReadV1
    receipt, execution = _owner(turn, require_source=True)
    captured = capture(execution)
    if not 0 <= reference_index < len(captured.references.references):
        raise ValueError('Selected source index is outside its frozen input')
    reference = captured.references.references[reference_index]
    if not isinstance(reference, AuthoredSourceReferenceV1):
        raise ValueError('Selected source read requires its actual source input')
    result = materialize(deepcopy(reference))
    if result is None and world_preparation(execution) is not None:
        return WorldSourceUnavailableV1(event_id=event_id, sequence=len(execution.events),
            capture_event_id=captured.event_id, reference_index=reference_index)
    catalog, excerpt = result
    event = NativeAuthoredSourceReadV1(event_id=event_id, sequence=len(execution.events),
        capture_event_id=captured.event_id, reference_index=reference_index,
        catalog=catalog, excerpt=excerpt)
    validate_native_source_read(execution, event)
    validate_execution_binding(receipt, execution.model_copy(update={'events': [*execution.events, event]}))
    return event


def native_writer_context(execution):
    references = native_references(execution)
    if references is None or not references.references:
        return None
    original = capture(execution)
    return dict(selected_references=provider_references(references),
        read_graph_revision=original.read_graph_revision,
        reads=[dict(event_id=str(e.event_id), node_id=e.node_id, status=e.status)
            for e in execution.events if isinstance(e, BuildAuthoredReferenceReadV2)])


def reference_input(turn):
    """Read-only projection of the existing captured author input, never evidence."""
    from .native_execution import NativeWorldActionV1
    from .rules_authority_reads import MixedCompletedTurnV1
    actual = getattr(turn.base_projection, 'turn', None) if isinstance(turn, MixedCompletedTurnV1) else turn
    execution = getattr(actual, 'graph_context_execution', None)
    action = getattr(getattr(execution, 'policy', None), 'action', None)
    if type(action) is NativeWorldActionV1:
        return action.intent.authored_references
    if execution is None:
        return getattr(actual, '_transferred_references', None)
    rows = [event for event in getattr(execution, 'events', ())
            if getattr(event, 'kind', None) == 'build_authored_references_captured_v1']
    if len(rows) > 1:
        raise ValueError('Ambiguous authored reference capture')
    return rows[0].references if rows else None


def source_references(turn):
    """Captured author input only; generated prose cannot create identity."""
    references = reference_input(turn)
    return references.references if references is not None else ()


def policy_enabled(policy):
    return getattr(policy, 'authored_graph_reference_policy', None) == POLICY


def capture(execution):
    rows = [e for e in execution.events if getattr(e, 'kind', None) == 'build_authored_references_captured_v1']
    if len(rows) != 1:
        raise ValueError('Authored references require one immutable input capture')
    return rows[0]


def source_event_ids(execution):
    """Actual mandatory author-requested reads, separate from relevance votes."""
    if not policy_enabled(getattr(execution, 'policy', None)):
        return set()
    return {eid for e in execution.events if getattr(e, 'kind', None) == 'build_authored_reference_read_v1'
            and e.outcome in {'read', 'read_partial'} for eid in e.source_read_event_ids}


def provider_references(references):
    # Client labels are presentation only, including in semantic routing input.
    return {'schema': references.schema_, 'references': [ref.basis() for ref in references.references]}


def writer_context(execution):
    if not policy_enabled(execution.policy):
        return None
    original = capture(execution)
    reads = [e for e in execution.events if getattr(e, 'kind', None) == 'build_authored_reference_read_v1']
    if {e.node_id for e in reads if e.outcome == 'read'} != {r.node_id for r in original.references.references}:
        raise ValueError('A requested Graph reference has not been read successfully')
    return {'policy': POLICY, 'capture_event_id': str(original.event_id),
        'selected_references': provider_references(original.references),
        'read_graph_revision': original.read_graph_revision,
        'reads': [{'event_id': str(e.event_id), 'node_id': e.node_id, 'outcome': e.outcome} for e in reads]}


def validate_execution(execution):
    from . import types as t
    authored = [e for e in execution.events if isinstance(e, (t.BuildAuthoredReferencesCapturedV1, t.BuildAuthoredReferenceAuthorizedV1, t.BuildAuthoredReferenceReadV1))]
    inclusions = [e for e in execution.events if isinstance(e, t.BuildAuthoredProviderInclusionV1)]
    if not policy_enabled(execution.policy):
        if authored or inclusions:
            raise ValueError('Historical policy cannot acquire authored Graph context')
        return
    captures = [e for e in authored if e.kind == 'build_authored_references_captured_v1']
    if len(captures) > 1:
        raise ValueError('Authored Graph references can be captured once')
    if not captures:
        # Initial execution is frozen before its capture is appended at admission.
        if execution.events:
            raise ValueError('Authored Graph references must precede provider authorization')
        return
    c = captures[0]
    if c.references.sha256 != execution.policy.authored_graph_references_sha256 or c.sequence != 0:
        raise ValueError('Authored Graph input differs from its frozen capability')
    scope = execution.policy.source_read_scope
    c.references.require_world(scope.world_id)
    if c.read_graph_revision != scope.graph_revision:
        raise ValueError('Authored Graph read revision differs from current frozen scope')
    references = {r.node_id: r for r in c.references.references}
    if len(references) != len(c.references.references):
        raise ValueError('One frozen World cannot resolve ambiguous node identities')
    events = {e.event_id: e for e in execution.events}
    seen = set()
    completed = set()
    for event in authored:
        if event.kind == 'build_authored_references_captured_v1':
            continue
        if event.capture_event_id != c.event_id or event.node_id not in references:
            raise ValueError('Authored Graph read has no selected identity')
        if event.kind == 'build_authored_reference_authorized_v1':
            if event.node_id in seen:
                raise ValueError('An authored object read cannot be authorized twice')
            seen.add(event.node_id)
            expected = {'retrievalSessionId': scope.retrieval_session_id, 'operation': 'object',
                        'targets': [{'kind': 'node', 'id': event.node_id}]}
            if event.arguments_sha256 != digest(expected):
                raise ValueError('Authored Graph object arguments changed')
        elif event.kind == 'build_authored_reference_read_v1':
            if event.node_id in completed:
                raise ValueError('An authored object result cannot be recorded twice')
            completed.add(event.node_id)
            if event.returned_node_ids != sorted(set(event.returned_node_ids)) or event.node_id not in event.returned_node_ids:
                raise ValueError('Authored object result does not contain its exact selected identity')
            if len(set(event.operation_event_ids)) != len(event.operation_event_ids) or len(set(event.source_read_event_ids)) != len(event.source_read_event_ids):
                raise ValueError('Authored read receipts must have distinct event identities')
            authorized = events.get(event.authorization_event_id)
            if (not isinstance(authorized, t.BuildAuthoredReferenceAuthorizedV1)
                or authorized.node_id != event.node_id or authorized.sequence >= event.sequence):
                raise ValueError('Authored Graph result lacks its exact authorization')
            operations = [events.get(eid) for eid in event.operation_event_ids]
            if not operations or any(not isinstance(e, t.ValidatedGraphOperationEventV3)
                or e.sequence != authorized.sequence + 1 or e.sequence >= event.sequence
                or e.request_arguments_sha256 != authorized.arguments_sha256
                or e.graph_revision != scope.graph_revision for e in operations):
                raise ValueError('Authored Graph result differs from its actual object read')
            pins = {p.anchor_id: p for e in operations for p in e.returned_source_pins}
            supplied = set()
            for eid in event.source_read_event_ids:
                read = events.get(eid)
                if not isinstance(read, t.ValidatedSourceReadEventV2) or read.sequence >= event.sequence:
                    raise ValueError('Authored Graph context requires actual source reads')
                for receipt in read.receipts:
                    pin = pins.get(receipt.anchor_id)
                    if pin is None:
                        continue
                    complete = (receipt.outcome == 'enough' and not receipt.truncated
                        and receipt.evidence_sufficiency_status == 'sufficient')
                    unavailable_revision = (event.outcome == 'source_gap'
                        and receipt.outcome == 'unavailable' and receipt.source_revision_id is None)
                    if (receipt.evidence_ref_id != pin.evidence_ref_id
                        or receipt.source_artifact_id != pin.source_artifact_id
                        or (receipt.source_revision_id != pin.source_revision_id and not unavailable_revision)
                        or (not complete and event.outcome != 'source_gap')):
                        raise ValueError('Authored Graph passage lacks complete exact source support')
                    if complete:
                        supplied.add(receipt.anchor_id)
            partial = any(e.truncated or e.coverage_status != 'complete' or e.evidence_sufficiency_status != 'sufficient' for e in operations)
            if event.outcome in {'read', 'read_partial'} and (event.outcome == 'read_partial') != partial:
                raise ValueError('Authored Graph context must preserve partial object coverage')
            if event.outcome in {'read', 'read_partial'} and (not pins or set(pins) != supplied):
                raise ValueError('Authored Graph reference was marked read without all source support')
    writers = [e for e in execution.events if isinstance(e, t.ProviderAttemptAuthorizedEventV1)
               and (e.provider, e.model, e.api_mode) == execution.policy.provider_roles.writer.identity()]
    seen_providers = set()
    for inclusion in inclusions:
        if (inclusion.provider_attempt_id in seen_providers or inclusion.capture_event_id != c.event_id
            or inclusion.references_sha256 != c.references.sha256
            or inclusion.source_read_event_ids != sorted(source_event_ids(execution), key=str)):
            raise ValueError('Authored provider inclusion differs from frozen acquired references')
        seen_providers.add(inclusion.provider_attempt_id)
        if any(e.sequence >= inclusion.sequence for e in authored):
            raise ValueError('Authored provider inclusion must follow acquisition')
    if writers:
        writer_context(execution)
        for writer in writers:
            require_writer_inclusion(execution, writer)
        for event in authored:
            if event.sequence >= writers[0].sequence:
                raise ValueError('Authored Graph acquisition must settle before writing')


def authorize_operation(turn, arguments):
    """Author input grants only one exact object read, never a search or write."""
    from . import types as t
    execution = turn.graph_context_execution
    if not policy_enabled(execution.policy) or turn.status != 'running':
        return False
    digest_args = digest(arguments)
    for event in execution.events[-1:]:
        if isinstance(event, t.BuildAuthoredReferenceAuthorizedV1) and event.arguments_sha256 == digest_args:
            if any(isinstance(e, t.ValidatedGraphOperationEventV3)
                   and e.sequence > event.sequence and e.request_arguments_sha256 == digest_args for e in execution.events):
                return False
            return True
    return False



def source_authorization_error(turn, anchor_ids):
    """Permit only fresh exact pins of the pending author-owned object read."""
    from . import types as t
    execution = turn.graph_context_execution
    if turn.status != 'running' or not policy_enabled(execution.policy):
        return 'source_read_before_authorization'
    if not anchor_ids or len(set(anchor_ids)) != len(anchor_ids):
        return 'invalid_authored_source_anchors'
    if any(isinstance(e, t.ProviderAttemptAuthorizedEventV1)
           and (e.provider,e.model,e.api_mode) == execution.policy.provider_roles.writer.identity()
           for e in execution.events):
        return 'authored_source_acquisition_closed'
    authorizations = [e for e in execution.events if isinstance(e,t.BuildAuthoredReferenceAuthorizedV1)]
    if not authorizations:
        return 'source_read_before_authorization'
    authorization = authorizations[-1]
    if any(isinstance(e,t.BuildAuthoredReferenceReadV1) and e.authorization_event_id == authorization.event_id for e in execution.events):
        return 'authored_source_acquisition_closed'
    operations = [e for e in execution.events if isinstance(e,t.ValidatedGraphOperationEventV3)
        and e.sequence == authorization.sequence+1 and e.request_arguments_sha256 == authorization.arguments_sha256]
    if len(operations) != 1:
        return 'authored_source_object_unsettled'
    pins = {p.anchor_id for p in operations[0].returned_source_pins}
    if not set(anchor_ids).issubset(pins):
        return 'authored_source_anchor_unselected'
    for prior in execution.events:
        if isinstance(prior,t.SourceReadAuthorizationEventV2) and set(anchor_ids).intersection(p.anchor_id for p in prior.anchors):
            settled = any(isinstance(e,t.ValidatedSourceReadEventV2) and e.read_call_id == prior.read_call_id for e in execution.events)
            return 'authored_source_receipt_requires_recovery' if settled else 'authored_source_read_indeterminate'
    return None


def validate_packet(packet, execution):
    expected = writer_context(execution)
    if packet.get('authored_reference_context') != expected:
        raise ValueError('Writer authored reference context differs from its actual acquired input')


def validate_object_result_proof(event, execution, proof):
    """Admission joins native result bytes to the existing validated operation digest."""
    from .types import ValidatedGraphOperationEventV3
    if not isinstance(proof, dict) or set(proof) != {str(eid) for eid in event.operation_event_ids}:
        raise ValueError('Authored object result requires exact validated operation bytes')
    records = {e.event_id: e for e in execution.events if isinstance(e, ValidatedGraphOperationEventV3)}
    nodes = set()
    for eid in event.operation_event_ids:
        packet = dict(proof[str(eid)])
        for key in ('retrievalSessionId', 'addedClaimIds', 'claimLedger'):
            packet.pop(key, None)
        operation = records.get(eid)
        if operation is None or digest(packet) != operation.result_packet_sha256:
            raise ValueError('Authored object result differs from its validated native result')
        if packet.get('operation') != 'object' or packet.get('requestedNodeId') != event.node_id:
            raise ValueError('Authored result belongs to another requested object')
        nodes.update(node['nodeId'] for node in packet.get('nodes', []))
    if event.node_id not in nodes or event.returned_node_ids != sorted(nodes):
        raise ValueError('Authored object result does not contain its selected identity')


def require_writer_inclusion(execution, writer):
    from .types import BuildAuthoredProviderInclusionV1
    if not policy_enabled(execution.policy):
        return
    matches = [e for e in execution.events if isinstance(e, BuildAuthoredProviderInclusionV1)
        and e.provider_attempt_id == writer.provider_attempt_id]
    if len(matches) != 1 or matches[0].sequence >= writer.sequence or matches[0].envelope_sha256 != writer.envelope_sha256:
        raise ValueError('Writer lacks its exact admitted authored-reference input proof')



def protected_source_material(turn, traces):
    """Exact prior-attempt bytes joined to immutable same-turn read receipts."""
    from . import types as t
    from .context_trace import TraceSourcePassage, TurnContextTraceV1
    execution = turn.graph_context_execution
    events = {e.event_id:e for e in execution.events}
    required = source_event_ids(execution)
    inventory, references = {}, []
    traces = [TurnContextTraceV1.model_validate(trace) for trace in traces]
    for trace in traces:
        if (trace.world_id != turn.world_id or trace.conversation_id != turn.conversation_id
            or trace.turn_id != turn.turn_id or trace.attempt > turn.attempt):
            raise ValueError('Protected source trace belongs to another turn or attempt')
        for passage in trace.observations:
            if not isinstance(passage,TraceSourcePassage) or passage.source_read_event_id not in required:
                continue
            key=(str(passage.source_read_event_id),passage.source_read_id)
            event=events[passage.source_read_event_id]
            receipts=[r for r in event.receipts if r.source_read_id == passage.source_read_id]
            auths=[e for e in execution.events if isinstance(e,t.SourceReadAuthorizationEventV2) and e.read_call_id == event.read_call_id]
            later_starts=[other.execution_start_sequence for other in traces if other.attempt > trace.attempt]
            if (key in inventory or len(receipts)!=1 or len(auths)!=1
                or event.sequence < trace.execution_start_sequence
                or later_starts and event.sequence >= min(later_starts)):
                raise ValueError('Protected source capture has ambiguous read or physical-attempt ownership')
            receipt=receipts[0]
            if (passage.read_call_id != event.read_call_id
                or passage.world_id != execution.policy.source_read_scope.world_id
                or passage.graph_revision != execution.policy.source_read_scope.graph_revision
                or receipt.outcome != 'enough' or receipt.truncated or receipt.evidence_sufficiency_status != 'sufficient'
                or passage.outcome != receipt.outcome or not passage.source_name or not passage.source_name.strip()
                or any(getattr(passage,k) != getattr(receipt,k) for k in ('anchor_id','evidence_ref_id',
                    'source_artifact_id','source_revision_id','line_start','line_end','returned_chars','content_sha256'))
                or len(passage.text) != receipt.returned_chars or sha256(passage.text.encode()).hexdigest() != receipt.content_sha256
                or not any(pin.anchor_id == receipt.anchor_id and pin.evidence_ref_id == receipt.evidence_ref_id
                    and pin.source_artifact_id == receipt.source_artifact_id and pin.source_revision_id == receipt.source_revision_id
                    for pin in auths[0].anchors)):
                raise ValueError('Protected source body differs from its exact authorization and receipt')
            inventory[key]=passage.model_dump(mode='json')
            references.append({'schema':'dmb_trace_historical_source_ref_v1','world_id':trace.world_id,
                'conversation_id':str(trace.conversation_id),'turn_id':str(trace.turn_id),'attempt':trace.attempt,
                'trace_id':str(trace.trace_id),'source_read_event_id':str(passage.source_read_event_id),
                'source_read_id':passage.source_read_id,'content_sha256':passage.content_sha256})
    return {'observations':list(inventory.values()),'historical_source_reads':references}


def load_protected_source_material(conn, turn):
    from .context_trace import TurnContextTraceV1
    from .context_trace_store import validate_authored_reference_observation, validate_prompt_authorization
    from .context_trace import TraceAuthoredGraphReferenceV1, TracePromptReference
    rows=conn.execute('SELECT payload,attempt FROM agent.turn_context_trace WHERE turn_id=%s ORDER BY attempt',(turn.turn_id,)).fetchall()
    traces=[]
    for payload,attempt in rows:
        trace=TurnContextTraceV1.model_validate(payload)
        if trace.attempt != attempt:
            raise ValueError('Protected trace attempt differs from its stored row')
        for observation in trace.observations:
            if isinstance(observation,TraceAuthoredGraphReferenceV1):
                validate_authored_reference_observation(observation,turn.graph_context_execution.model_dump(mode='json',by_alias=True),trace)
            if isinstance(observation,TracePromptReference):
                validate_prompt_authorization(observation,turn.graph_context_execution.model_dump(mode='json',by_alias=True),trace.execution_start_sequence)
        traces.append(trace)
    return protected_source_material(turn,traces)


def validate_writer_input(packet, execution, trace):
    """Compare actual input with protected source bytes; retain only the proof digest."""
    validate_packet(packet, execution)
    if not policy_enabled(execution.policy):
        if 'authored_reference_passages' in packet:
            raise ValueError('Historical writer cannot gain authored source material')
        return None
    from . import types as t
    rows = [row for row in trace.get('observations', []) if row.get('kind') == 'source_passage']
    captured = {(str(row.get('source_read_event_id')), str(row.get('source_read_id'))): row for row in rows}
    if len(captured) != len(rows):
        raise ValueError('Protected source captures must have unique event and read identities')
    events = {e.event_id: e for e in execution.events}
    reads = [read for read in execution.events
        if isinstance(read, t.BuildAuthoredReferenceReadV1) and read.outcome == 'read']
    # Match writer_material's sorted union and opened_world_passages' donor rule.
    # Every object keeps its read receipt; shared physical source bytes appear once.
    operation_ids = sorted({eid for read in reads for eid in read.operation_event_ids}, key=str)
    donors = {pin.anchor_id: eid for eid in operation_ids for pin in events[eid].returned_source_pins}
    required_by_read = {}
    for read in reads:
        pins = {pin.anchor_id: (operation.event_id, pin) for eid in read.operation_event_ids
            for operation in [events[eid]] for pin in operation.returned_source_pins}
        for eid in read.source_read_event_ids:
            for receipt in events[eid].receipts:
                if receipt.anchor_id not in pins:
                    continue
                origin, pin = pins[receipt.anchor_id]
                row = captured.get((str(eid), str(receipt.source_read_id)))
                if (row is None or row.get('anchor_id') != receipt.anchor_id
                    or row.get('evidence_ref_id') != receipt.evidence_ref_id
                    or row.get('source_artifact_id') != receipt.source_artifact_id
                    or row.get('source_revision_id') != receipt.source_revision_id
                    or row.get('line_start') != receipt.line_start or row.get('line_end') != receipt.line_end
                    or not isinstance(row.get('text'), str)
                    or sha256(row['text'].encode()).hexdigest() != receipt.content_sha256
                    or not isinstance(row.get('source_name'), str) or not row['source_name'].strip()):
                    raise ValueError('Authored writer source differs from protected complete read bytes')
                from .build_world_context import WorldPassageOrigin
                proof = WorldPassageOrigin(operation_event_id=donors[receipt.anchor_id], source_read_event_id=eid,
                    source_read_id=receipt.source_read_id, anchor_id=receipt.anchor_id,
                    evidence_ref_id=receipt.evidence_ref_id, source_artifact_id=receipt.source_artifact_id,
                    source_revision_id=receipt.source_revision_id, content_sha256=receipt.content_sha256,
                    line_start=receipt.line_start, line_end=receipt.line_end)
                material = {'origin': proof.model_dump(mode='json'), 'text': row['text'], 'source_name': row['source_name'].strip()}
                identity = (str(eid), str(receipt.source_read_id))
                if identity in required_by_read and required_by_read[identity] != material:
                    raise ValueError('Shared authored source receipts disagree')
                required_by_read[identity] = material
    required = list(required_by_read.values())
    if packet.get('schema') in {'dmb_build_compose_input_v1', 'dmb_build_image_direction_input_v1'}:
        actual = packet.get('authored_reference_passages')
        key = lambda row: digest(row)
        if not isinstance(actual, list) or sorted(map(key, actual)) != sorted(map(key, required)):
            raise ValueError('Authored writer material differs from exact object/source reads')
    else:
        actual = packet.get('opened_passages', [])
        for row in required:
            origin = row['origin']
            if not any(p.get('text') == row['text'] and p.get('source_name') == row['source_name']
                and all(p.get(k) == origin[k] for k in ('source_artifact_id','source_revision_id','line_start','line_end')) for p in actual):
                raise ValueError('Discussion writer omitted an authored source passage')
    return digest({'context': writer_context(execution), 'passages': required})


def validate_provider_inclusion(event, execution, prepared_request_json, trace):
    from .source_writer_output import strict_json
    if not isinstance(prepared_request_json, str) or sha256(prepared_request_json.encode()).hexdigest() != event.envelope_sha256:
        raise ValueError('Authored writer proof differs from actual prepared request')
    body = strict_json(prepared_request_json)
    packet = strict_json(body['input'])
    if validate_writer_input(packet, execution, trace) != event.material_sha256:
        raise ValueError('Authored writer proof differs from its acquired material')


def validate_stored_writer(conn, turn, writer, request_json=None):
    """Final proposal/recovery uses admitted proof; images also reopen retained bytes."""
    execution = turn.graph_context_execution
    if not policy_enabled(execution.policy):
        return
    require_writer_inclusion(execution, writer)
    if request_json is not None:
        from .types import BuildAuthoredProviderInclusionV1
        inclusion = next(e for e in execution.events if isinstance(e, BuildAuthoredProviderInclusionV1)
            and e.provider_attempt_id == writer.provider_attempt_id)
        validate_provider_inclusion(inclusion, execution, request_json, load_protected_source_material(conn, turn))


def model_reference_choices(execution):
    """Shared provider-only labels/status; identity stays with captured references."""
    from .native_corpus import NativeAuthoredSourceReadV1
    prepared = world_preparation(execution)
    references = execution.policy.action.intent.authored_references if prepared else native_references(execution)
    if references is not None and references.references:
        selected = []
        for i, reference in enumerate(references.references):
            source = isinstance(reference, AuthoredSourceReferenceV1)
            reads = [event for event in execution.events if (
                isinstance(event, NativeAuthoredSourceReadV1) and source and event.reference_index == i
                or isinstance(event, BuildAuthoredReferenceReadV2) and not source
                    and event.node_id == reference.node_id
                    and (not prepared or matches_binding(reference, prepared.authority)))]
            if len(reads) > 1:
                raise ValueError('Ambiguous selected Plan reference read')
            status = ('complete' if source else reads[0].status) if reads else 'unread'
            if prepared and (not reads or not source and any(
                    target.node_id == reference.node_id and target.status == "unavailable"
                    for target in getattr(prepared.query, 'authored_targets', ()))):
                status = 'unavailable'
            selected.append(dict(reference=f'reference{i}', label=reference.label,
                kind='source' if source else 'object', read_status=status,
                **({'extent': reference.selection_kind} if source else {})))
        return selected
    return None
