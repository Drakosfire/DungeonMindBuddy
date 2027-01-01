"""Owner reads and reviewed observations on an admitted, pinned graph."""

from uuid import UUID
from fastapi import HTTPException
from pydantic import Field
from application_state import player_inventory as db, player_sheets as sheets
from apps.live_control_server.models.native_graph_inspection import InspectionScope
from apps.live_control_server.services import native_graph_inspection as inspection
from .capabilities import options
from . import active_items, bond_history, references
from .projection import Observation, LINKS, SAME_CHARACTER, campaign_of, active, facts, project_facts


class Correction(sheets.Record):
    pc_id: sheets.Name
    native_world_id: sheets.Name
    binding_version: int = Field(strict=True, gt=0)
    revision: int = Field(strict=True, gt=0)
    campaign: str = Field(max_length=256)
    graph_revision: str = Field(min_length=1)
    expected: int = Field(ge=0, strict=True)
    operation_id: UUID
    key: str | None = Field(default=None, min_length=1)
    name: sheets.Name | None = None
    observation: Observation
    reference: references.Reference | None = None


def admitted(scope, version, principal):
    try:
        bound, pin, listing, records, _ = inspection.presentation_records(
            InspectionScope(managed_world_id=scope.world_id),
            principal,
            reuse_graph_proof=True,
        )
        if (
            bound != inspection.native.binding(scope.world_id)
            or (pin.managed_world_id, pin.native_world_id, pin.binding_version)
            != (*scope.params(), version)
            or listing.completeness.status != "complete"
            or (listing.identity.space_id, listing.identity.revision_id)
            != (pin.native_world_id, pin.revision_id)
        ):
            raise ValueError("Graph changed or incomplete")
        rows = [
            inspection.native.assertion_contract(r)
            for r in records
            if r.predicate in LINKS
            or r.predicate in (SAME_CHARACTER, "dnd5e:name", "dnd5e:classification", "dungeonbuddy.custom:on_timeline")
        ]
        campaigns = sorted(
            {campaign_of(a) for a in rows if active(a) and campaign_of(a)}
        )
        return pin.revision_id, rows, campaigns
    except Exception:
        raise HTTPException(
            503, "World evidence unavailable. Your sheet is unchanged."
        ) from None


def read(
    scope,
    version,
    principal,
    pc,
    native,
    binding,
    revision,
    campaign,
    through=None,
    *,
    correction=None,
    observation=None,
):
    if correction is not None and observation is not None:
        raise HTTPException(422, "An item check cannot save an observation.")
    if (native, binding) != (scope.native_world_id, version):
        raise HTTPException(409, "World changed. Reopen Players.")
    snapshots = sheets.history(scope, pc)
    if not snapshots or snapshots[0].revision != revision:
        raise HTTPException(409, "Sheet changed. Reopen Players.")
    sheet = snapshots[0]
    from .display import sheet_facts

    reader = admitted if correction else sheet_facts
    graph, rows, campaigns = reader(scope, version, principal)
    campaigns = sorted(set(campaigns) | db.campaigns(scope, version, pc))
    if campaign is None:
        campaign = campaigns[0] if len(campaigns) == 1 else ""
    if campaign and campaign not in campaigns:
        raise HTTPException(409, "Campaign changed. Reload inventory.")
    args = (scope, version, pc, campaign)
    reviews = db.history(*args)
    expected = reviews[-1]["version"] if reviews else 0
    evidence = facts(rows, pc, campaign, through)
    valid, _, _ = evidence
    items = project_facts(evidence, pc, campaign, through, sheet, reviews)
    if not correction and through is None:
        from .recognition import recognize
        recognize(items, sheet, reviews, scope=scope, valid=valid)
        if valid:
            from .. import equipment_selection
            equipment_selection.read(scope, principal, sheet, items, display_only=True)
    if correction:
        if (
            not valid
            or through is not None
            or (graph, expected) != (correction.graph_revision, correction.expected)
        ):
            raise HTTPException(409, "Inventory changed. Reload before saving.")
        key = correction.key
        if key is None:
            if not correction.name:
                raise HTTPException(422, "Name this item.")
            key = "gm:" + str(correction.operation_id)
            seed = dict(
                key=key,
                name=correction.name,
                version=expected + 1,
                basis="",
                observation=correction.observation.model_dump(),
            )
            items = project_facts(evidence, pc, campaign, None, sheet, [*reviews, seed])
        elif correction.name is not None:
            raise HTTPException(422, "Existing items keep their source identity.")
        item = next((i for i in items if i["key"] == key and i["available"]), None)
        if item is None:
            raise HTTPException(409, "Item unavailable. Reload inventory.")
        if any(
            r["observation"]["session"] > correction.observation.session
            for r in reviews if "bond_event" not in r and r["key"]==key
        ):
            raise HTTPException(422, "Use the latest GM session or later.")
        if any(
            (e["session"] or 0) > correction.observation.session
            for e in item["history"]
        ):
            raise HTTPException(422, "Use the latest recorded session or later.")
        db.append(
            *args,
            revision=revision,
            graph=graph,
            expected=expected,
            operation=correction.operation_id,
            payload=dict(
                key=key,
                name=item["name"],
                basis=item["basis"],
                **references.record(correction, item, sheet),
                observation=correction.observation.model_dump(mode="json"),
            ),
        )
        return {"version": expected + 1}
    references.project(items, scope, version, sheet)
    comparison = active_items.compare(
        scope, version, principal, sheet, items, campaign=campaign, session=through,
        position=["players", graph, expected], observation=observation,
    )
    if observation is not None:
        return comparison
    # Only Players exposes a save affordance. Keep earlier checks available
    # without revealing a later list or offering an impossible correction.
    if valid and comparison.get("active_view") and through <= 2147483647:
        try:
            last = bond_history.latest(reviews)
            if not last or last["observation"]["session"] <= through:
                comparison["can_record_attunement"] = True
        except (TypeError, ValueError, KeyError):
            pass  # malformed journal stays inspection-only
    from .. import activations, funding
    return dict(
        funding=funding.view(scope,sheet,principal) if isinstance(sheet, sheets.Snapshot) else None,
        abilities=activations.printed(scope, sheet) if isinstance(sheet, sheets.Snapshot) else [],
        campaign=campaign,
        campaigns=campaigns,
        graph_revision=graph,
        expected=expected,
        items=items,
        definitions=options(),
        can_review=valid and through is None,
        **comparison,
        **bond_history.recorded(scope, version, sheet, items, reviews, campaign, through),
    )
