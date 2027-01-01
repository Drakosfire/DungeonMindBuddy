"""Resolve typed, admitted graph identities only. A location is never an event."""

from collections import defaultdict
from fastapi import HTTPException

from application_state.combat_encounters.placement import Placement
from .player_inventory import display, service
from .player_inventory.projection import AXIS, active, anchor, campaign_of, qualified

TIMELINE = "dungeonbuddy.custom:on_timeline"


def catalog(rows):
    kinds, names, links, timelines = (defaultdict(set) for _ in range(4))
    for row in rows:
        campaign = campaign_of(row)
        if campaign is None or not active(row) or not qualified(row):
            continue
        node, value = row.subject_entity_id, row.value
        key = (campaign, node)
        if row.predicate == "dnd5e:classification" and value.kind == "term_ref":
            kinds[key].add(value.term)
            if value.term == "dungeonbuddy:campaign" and campaign:
                timelines[campaign].add(node)
        elif row.predicate == "dnd5e:name" and value.kind == "literal":
            if isinstance(value.value, str) and value.value.strip():
                names[key].add(value.value.strip()[:256])
        elif row.predicate == TIMELINE and value.kind == "entity_ref":
            meta = row.metadata
            time = meta.temporal_scope
            session = anchor(meta)
            if not session or "start" not in time.payload:
                session = None
            links[key].add((value.entity_id, session, row.assertion_id))

    valid = {c: next(iter(ids)) for c, ids in timelines.items() if len(ids) == 1}
    events, places = [], []
    for (campaign, node), terms in sorted(kinds.items()):
        labels = names[campaign, node] or names["", node]
        if not labels:
            continue
        entry = dict(id=node, label=min(labels), campaign=campaign)
        if terms == {"dnd5e:location"} and (not campaign or campaign in valid):
            places.append(entry)
        elif terms == {"dnd5e:event"} and campaign in valid:
            edges = links[campaign, node]
            if len(edges) != 1:
                continue
            target, session, witness = next(iter(edges))
            if target == valid[campaign] and session and session <= 9999:
                events.append(dict(**entry, session=session, witness=witness))
    return dict(timelines=valid, events=events, locations=places)


def options(scope, version, principal):
    # Every classification that can introduce a placement candidate must be
    # a root. Include competing kinds, aliases and ALL timeline edges on each
    # subject, across scopes. catalog() alone decides which witnesses survive.
    query = display.RecordFactQuery(
        predicates=frozenset(),
        term_predicate="dnd5e:classification",
        terms=frozenset({"dungeonbuddy:campaign", "dnd5e:event", "dnd5e:location"}),
        details=frozenset({"dnd5e:name", "dnd5e:classification", TIMELINE}),
        subjects=frozenset(),
        scope_axis=AXIS,
    )
    facts = display.placement_facts(scope, version, principal, query)
    graph, rows, _ = facts if facts is not None else service.admitted(scope, version, principal)
    return dict(
        native_world_id=scope.native_world_id,
        binding_version=version,
        graph_revision=graph,
        **catalog(rows),
    )


def resolve(choice, current, *, reread=False):
    def require(ok):
        if not ok:
            raise HTTPException(409, "Timeline changed. Review encounter placement.")

    require(choice.native_world_id == current["native_world_id"])
    if choice.binding_version != current["binding_version"]:
        raise HTTPException(
            409,
            "World link changed. Open Event and fictional time in the Combat "
            "toolbar and review the saved placement before setting the time again.",
        )
    require(reread or choice.graph_revision == current["graph_revision"])
    timelines = current["timelines"]
    require(choice.campaign in timelines)
    prior = choice.prior
    require(not prior or prior.campaign in timelines)
    require(not prior or timelines[prior.campaign] != timelines[choice.campaign])
    event = next(
        (
            e
            for e in current["events"]
            if e["id"] == choice.event
            and e["campaign"] == choice.campaign
            and e["session"] == choice.session
        ),
        None,
    )
    require(not choice.event or event)
    place = next(
        (
            e
            for e in current["locations"]
            if e["id"] == choice.location and e["campaign"] in ("", choice.campaign)
        ),
        None,
    )
    require(not choice.location or place)
    extra = dict(
        timeline=timelines[choice.campaign],
        prior_timeline=prior and timelines[prior.campaign],
        witness=event and event["witness"],
    )
    if reread:
        require(all(getattr(choice, key) == value for key, value in extra.items()))
        return choice
    return Placement(
        **choice.model_dump(),
        **extra,
        label=event and event["label"],
        place=place and place["label"],
    )
