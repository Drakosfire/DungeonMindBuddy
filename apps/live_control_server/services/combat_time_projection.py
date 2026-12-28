"""GM-only derived graph over the selected encounter revision.

No writes to World heads. Rebuild from the current authoritative snapshot on
each explicit request. Bind endpoints only against the current World catalog.
"""
from application_state.errors import ApplicationStateConflictError
from dungeonmind.domain.canonical import canonical_sha256
from graph_memory.vnext.domain_runtime import MECHANICAL_SCHEMA, mechanical_domain
from . import world_creature_selection as creatures


def occurrence(record, placement, history):
    """GM projection of the recorded event, never a new World assertion."""
    key = canonical_sha256([record.world_id, str(record.encounter_id)])
    links = [dict(
        predicate="dungeonbuddy.custom:on_timeline", target=placement.timeline,
        temporal_scope=dict(kind="domain_ref", schema="dungeonbuddy.time:fictional_anchor_v1",
                            payload={"start": {"session": placement.session}}),
    )]
    if placement.location:
        links.append(dict(predicate="dnd5e:occurs_at", target=placement.location))
    return dict(
        id="combat:" + key, classification="dnd5e:event", title=record.draft.title,
        placement=placement.model_dump(), links=links,
        stream=history.stream if history else None,
    )


def project(record):
    domain = mechanical_domain()
    draft = record.draft
    h = draft.effects.history if draft.effects else None
    result = dict(world_id=record.world_id, encounter_id=str(record.encounter_id),
                  revision=record.revision, domain_revision=domain.domain_revision,
                  visibility="dungeonbuddy.visibility:gm", edges=[], local=0)
    placement = getattr(record, "placement", None)
    if placement:
        result["occurrence"] = occurrence(record, placement, h)
    if not h:
        return result
    actors = {a.id: a.world_identity for a in draft.entities if a.world_identity}
    catalog = None
    verified = {}

    def bind(key):
        nonlocal catalog
        identity = actors.get(key)
        if not identity or identity.managed_world_id != record.world_id:
            return None
        if placement and (
            identity.campaign_scope not in (None, placement.campaign)
            or identity.native_world_id != placement.native_world_id
            or identity.binding_version != placement.binding_version
        ):
            return None
        if key not in verified:
            if catalog is None:
                catalog = creatures.catalog(record.world_id)
            try:
                verified[key] = creatures.match_target(identity, catalog, head=True)
            except ApplicationStateConflictError:
                # A stale participant cannot grant a link or hide unrelated current edges.
                verified[key] = None
        return verified[key]

    def point(index):
        tick = h.ticks[index]
        return dict(tick_id=tick.id, position=index + 1, round=tick.number)

    for span in h.intervals:
        source = bind(span.source)
        for actor in span.targets or [span.source]:
            target = bind(actor)
            if not source or not target or source.campaign_scope != target.campaign_scope:
                result["local"] += 1
                continue
            payload = dict(stream_id=h.stream, kind="interval", start=point(span.began))
            if placement:
                payload["parent"] = result["occurrence"]["id"]
            if span.stop_after is not None:
                payload["stop"] = dict(point(span.stop_after), insertion=dict(id=span.effect, order=span.applied + 1))
            elif span.ended is not None:
                payload["stop"] = point(span.ended)
            identity = [str(record.encounter_id), h.stream, span.effect, actor]
            result["edges"].append(dict(
                id=canonical_sha256(identity), source=source.node_id, target=target.node_id,
                source_label=source.label, target_label=target.label,
                graph_revision_id=source.graph_revision_id, campaign=source.campaign_scope,
                name=span.name, recorded=point(span.applied),
                temporal_scope=dict(kind="domain_ref", schema=MECHANICAL_SCHEMA, payload=payload)))
    if catalog is not None:
        creatures.require_binding(catalog)
    return result
