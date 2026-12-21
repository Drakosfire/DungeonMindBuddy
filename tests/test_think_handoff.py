from copy import deepcopy
from datetime import UTC, datetime
from hashlib import sha256
import json
from uuid import uuid4

import pytest

from application_state.combat_encounters.scene_template_types import (
    CreateSceneTemplateRequest,
)
from application_state.combat_encounters.scene_roster import ResolvedRow
from application_state.combat_encounters.scene_roster_store import _assemble
from application_state.combat_encounters.scene_templates import digest
from application_state.combat_encounters.types import (
    CombatEncounterDraft,
    SavedCombatMechanicsSnapshot,
)
from application_state.combat_encounters.rulesets import DND5E_MANUAL_V1, ruleset_digest
from evals.think_with_me.handoff import verify


def uid():
    return str(uuid4())


def snapshot():
    definition = dict(
        identity=dict(name="Scout"),
        defenses=dict(armor_classes=[dict(value=13)]),
        vitality=dict(hit_points=dict(method="fixed", fixed_value=8)),
    )
    canonical = json.dumps(definition)
    checksum = "sha256:" + sha256(canonical.encode()).hexdigest()
    info = dict(
        statblock_id="sb_scout",
        revision_id="rev_scout",
        definition_digest=checksum,
        contract="dungeonmind.dungeonbuddy-statblocks",
        contract_version="1.0.0",
    )
    data = dict(
        origin="buddy_saved_mechanics_override_v1",
        managed_world_id="pool",
        draft_id=uid(),
        origin_acceptance_operation_id="test",
        revision_operation_id=None,
        locator=dict(provider="dungeonmind", **info),
        resource=dict(
            **info,
            canonical_definition=canonical,
            definition=definition,
            validation_receipt=dict(definition_digest=checksum),
        ),
    )
    return SavedCombatMechanicsSnapshot(
        **data, snapshot_digest=SavedCombatMechanicsSnapshot.digest_payload(data)
    )


def case(count=2, existing=False):
    sheet = snapshot()
    op, enc = uid(), uid()
    client, conversation = uid(), uid()
    quote = f"{count} scouts"
    body = f"🐉 {quote} guard the arch.\n"
    md = (
        "<!-- dmb-playable-element:v2 kind=beat id=beat:arrival -->\n## Arrival\n\n<!-- dmb-playable-element:v2 kind=scene id=scene:gate -->\n### The Gate\n\n"
        + body
    )
    pin = dict(
        document_id=uid(),
        scene_id="scene:gate",
        revision_n=4,
        work_revision_id=uid(),
        content_sha256=sha256(md.encode()).hexdigest(),
    )
    now = datetime.now(UTC).isoformat()
    binding = dict(
        world_id="pool",
        origin=deepcopy(pin),
        operation_id=op,
        encounter_id=enc,
        request_digest=digest(
            dict(
                world_id="pool",
                request=CreateSceneTemplateRequest(
                    operation_id=op,
                    pin=pin,
                    encounter=dict(title="Gate", ruleset_id=DND5E_MANUAL_V1.config_id),
                ).model_dump(mode="json"),
            )
        ),
        created_at=now,
    )

    def view(draft, revision):
        record = dict(
            world_id="pool",
            encounter_id=enc,
            revision=revision,
            ruleset=DND5E_MANUAL_V1.model_dump(mode="json"),
            ruleset_digest=ruleset_digest(DND5E_MANUAL_V1),
            draft=draft.model_dump(mode="json", by_alias=True),
            created_at=now,
            updated_at=now,
        )
        return dict(
            binding=deepcopy(binding), encounter=record, scene_present=True, versions=[]
        )

    def assemble(draft, n, actors):
        return _assemble(
            draft, [ResolvedRow("Scout", n, 13, 8, sheet, sheet.locator)], actors
        )

    before = expected = None
    prior = {}
    draft = CombatEncounterDraft(title="Gate")
    if existing:
        binding["operation_id"] = uid()
        binding["origin"].update(
            revision_n=2, work_revision_id=uid(), content_sha256="b" * 64
        )
        draft, prior = assemble(draft, 1, {})
        draft.entities[0].hp = 3
        draft.entities[0].notes = "marked"
        before = view(draft, 2)
        expected = dict(encounter_id=enc, revision=2)
    cmd = dict(
        pin=deepcopy(pin),
        operation_id=op,
        title="Gate",
        expected=expected,
        body_sha256=sha256(body.encode()).hexdigest(),
        rows=[
            dict(
                draft_id=str(sheet.draft_id),
                locator=sheet.locator.model_dump(mode="json"),
                quote=quote,
                start=2,
                end=2 + len(quote),
                count=count,
            )
        ],
    )
    draft, actors = assemble(draft, count, prior)
    revision = 1 if not existing else 2 if count == 1 else 3
    status = dict(
        encounter_id=enc,
        revision=revision,
        roster_count=count,
        outcome={1: "created", 2: "reused", 3: "updated"}[revision],
    )
    return dict(
        world="pool",
        pin=pin,
        markdown=md,
        command=cmd,
        intended=[dict(snapshot=sheet.model_dump(mode="json"), count=count)],
        prior_actors=prior,
        before=before,
        after=view(draft, revision),
        receipt=dict(
            **status,
            operation_id=op,
            request_digest=digest(dict(world_id="pool", request=cmd)),
            actors=actors,
        ),
        client_turn_id=client,
        conversation_id=conversation,
        saved=dict(
            status="completed",
            client_turn_id=client,
            conversation_id=conversation,
            world_id="pool",
            turn_id=op,
            prepared_roster=dict(
                **status,
                turn_id=op,
                document_id=pin["document_id"],
                scene_id=pin["scene_id"],
            ),
        ),
    )


@pytest.mark.parametrize(
    "n,existing,outcome",
    [(2, False, "created"), (1, True, "reused"), (3, True, "updated")],
)
def test_real_assembly(n, existing, outcome):
    assert verify(case(n, existing)) == dict(outcome=outcome, total=n, managed=n)


@pytest.mark.parametrize(
    "change",
    [
        lambda p: p["pin"].update(work_revision_id=uid()),
        lambda p: p.update(markdown=p["markdown"] + "changed"),
        lambda p: p["command"]["rows"][0].update(start=3, end=11),
        lambda p: p["intended"][0].update(snapshot=snapshot().model_dump(mode="json")),
        lambda p: p["intended"][0].update(count=1),
        lambda p: p["receipt"].update(request_digest="sha256:" + "0" * 64),
        lambda p: p["saved"]["prepared_roster"].update(turn_id=uid()),
        lambda p: p["after"]["encounter"]["draft"]["entities"][0].update(hp=8),
        lambda p: p["after"]["encounter"]["draft"]["entities"][0].update(notes=""),
        lambda p: p["after"]["binding"].update(encounter_id=uid()),
        lambda p: p["prior_actors"].clear(),
    ],
)
def test_substitution(change):
    p = case(2, True)
    change(p)
    with pytest.raises(ValueError):
        verify(p)


def test_manual_ally_stays_outside_managed_count():
    from application_state.combat_encounters.types import CombatEntity

    p = case(2, True)
    ally = CombatEntity(
        id=uid(), name="Guide", team="ally", order=2, notes="wounded"
    ).model_dump(mode="json")
    p["before"]["encounter"]["draft"]["entities"].append(ally)
    rows = p["after"]["encounter"]["draft"]["entities"]
    rows.insert(1, deepcopy(ally))
    rows[-1]["order"] = 3
    p["receipt"]["actors"][rows[-1]["id"]] = digest(
        CombatEntity.model_validate(rows[-1]).model_dump(mode="json")
    )
    p["receipt"]["roster_count"] = 3
    p["saved"]["prepared_roster"]["roster_count"] = 3
    assert verify(p) == dict(outcome="updated", managed=2, total=3)
    rows.reverse()
    with pytest.raises(ValueError, match="Existing actor"):
        verify(p)


def test_misdirected_update_with_self_consistent_receipt():
    p = case(2, True)
    p["command"]["pin"]["work_revision_id"] = uid()
    p["receipt"]["request_digest"] = digest(
        dict(world_id=p["world"], request=p["command"])
    )
    with pytest.raises(ValueError, match="Wrong saved revision"):
        verify(p)


@pytest.mark.parametrize("count,existing", [(2, False), (1, True), (2, True)])
@pytest.mark.parametrize(
    "field", [dict(campaign_id="other"), dict(ruleset_digest="0" * 64)]
)
def test_scope(count, existing, field):
    p = case(count, existing)
    p["after"]["encounter"].update(field)
    with pytest.raises(ValueError):
        verify(p)


def test_creation_digest():
    p = case()
    p["after"]["binding"]["request_digest"] = "sha256:" + "f" * 64
    with pytest.raises(ValueError, match="creation digest"):
        verify(p)


def test_manual_only():
    p = case(2, True)
    p["prior_actors"].clear()
    first = p["before"]["encounter"]["draft"]["entities"][0]["id"]
    del p["receipt"]["actors"][first]
    p["intended"][0]["count"] = p["command"]["rows"][0]["count"] = 1
    p["receipt"]["request_digest"] = digest(dict(world_id="pool", request=p["command"]))
    with pytest.raises(ValueError, match="Invalid earlier managed actors"):
        verify(p)


@pytest.mark.parametrize("key", ["client_turn_id", "conversation_id", "status"])
@pytest.mark.parametrize("missing", [True, False])
def test_unconfirmed_saved_turn(key, missing):
    p = case(2, False)
    if missing:
        del p["saved"][key]
    else:
        p["saved"][key] = "interrupted" if key == "status" else uid()
    with pytest.raises(ValueError, match="Unconfirmed preparation turn"):
        verify(p)


@pytest.mark.parametrize("key", ["client_turn_id", "conversation_id"])
@pytest.mark.parametrize("value", [None, "  ", "x" * 129])
def test_missing_or_invalid_send(key, value):
    p = case(1, True)
    if value is None:
        del p[key]
    else:
        p[key] = p["saved"][key] = value
    with pytest.raises(ValueError):
        verify(p)
