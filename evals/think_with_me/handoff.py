"""Private offline evidence check for a GM-selected saved-card roster."""

from collections import Counter
from hashlib import sha256
from uuid import UUID

from application_state.agent_conversation.action_change import PreparedRoster
from application_state.combat_encounters.rulesets import DND5E_MANUAL_V1, ruleset_digest
from application_state.combat_encounters.adoption import numeric_defaults
from application_state.combat_encounters.scene_roster import (
    PrepareSceneRosterRequest,
    roster_body,
)
from application_state.combat_encounters.scene_template_types import (
    PlanScenePin,
    CreateSceneTemplateRequest,
    SceneTemplateView,
)
from application_state.combat_encounters.scene_templates import digest
from application_state.combat_encounters.types import (
    CombatEncounterRecord,
    CombatEncounterDraft,
    CombatEntity,
    SavedCombatMechanicsSnapshot,
)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def actors(view):
    require(
        view.scene_present and isinstance(view.encounter, CombatEncounterRecord),
        "Missing card encounter",
    )
    enc = view.encounter
    require(
        view.binding.world_id == enc.world_id
        and view.binding.encounter_id == enc.encounter_id,
        "Binding mismatch",
    )
    require(enc.ruleset_digest == ruleset_digest(enc.ruleset), "Invalid ruleset")
    result = {a.id: a for a in enc.draft.entities}
    require(len(result) == len(enc.draft.entities), "Duplicate actor")
    return result


def verify(packet):
    world = packet["world"]
    pin = PlanScenePin.model_validate(packet["pin"])
    cmd = PrepareSceneRosterRequest.model_validate(packet["command"])
    markdown = packet["markdown"]
    require(
        pin == cmd.pin and sha256(markdown.encode()).hexdigest() == pin.content_sha256,
        "Wrong saved revision",
    )
    body = roster_body(markdown, pin.scene_id)
    require(sha256(body.encode()).hexdigest() == cmd.body_sha256, "Wrong saved body")
    expected = {}
    for item in packet["intended"]:
        snapshot = SavedCombatMechanicsSnapshot.model_validate(item["snapshot"])
        count = item["count"]
        require(
            type(count) is int and count > 0 and snapshot.managed_world_id == world,
            "Invalid intention",
        )
        key = snapshot.locator.statblock_id
        require(key not in expected, "Duplicate sheet")
        expected[key] = snapshot, count
    require(len(expected) == len(cmd.rows), "Wrong sheet set")
    for row in cmd.rows:
        require(body[row.start : row.end] == row.quote, "Wrong card passage")
        sheet, count = expected[row.locator.statblock_id]
        require(
            (row.draft_id, row.locator, row.count)
            == (sheet.draft_id, sheet.locator, count),
            "Wrong selection",
        )

    receipt = packet["receipt"]
    require(
        receipt["request_digest"]
        == digest(dict(world_id=world, request=cmd.model_dump(mode="json"))),
        "Command mismatch",
    )
    view = SceneTemplateView.model_validate(packet["after"])
    current = actors(view)
    enc = view.encounter
    binding = view.binding
    require(
        enc.world_id == world
        and binding.origin.document_id == pin.document_id
        and binding.origin.scene_id == pin.scene_id,
        "Wrong card",
    )
    require(
        type(receipt["revision"]) is int and type(receipt["roster_count"]) is int,
        "Invalid receipt",
    )
    require(
        UUID(receipt["operation_id"]) == cmd.operation_id
        and UUID(receipt["encounter_id"]) == enc.encounter_id
        and receipt["revision"] == enc.revision
        and receipt["roster_count"] == len(current),
        "Wrong receipt",
    )
    saved = packet["saved"]
    client = packet.get("client_turn_id")
    conversation = packet.get("conversation_id")
    require(
        isinstance(client, str)
        and bool(client.strip())
        and len(client) <= 128
        and isinstance(conversation, str)
        and str(UUID(conversation)) == conversation
        and saved.get("status") == "completed"
        and saved.get("client_turn_id") == client
        and saved.get("conversation_id") == conversation,
        "Unconfirmed preparation turn",
    )
    roster = PreparedRoster.model_validate(saved["prepared_roster"])
    require(
        packet["saved"]["world_id"] == world
        and UUID(packet["saved"]["turn_id"]) == cmd.operation_id,
        "Wrong saved turn",
    )
    require(
        roster
        == PreparedRoster(
            turn_id=cmd.operation_id,
            document_id=pin.document_id,
            scene_id=pin.scene_id,
            encounter_id=enc.encounter_id,
            revision=enc.revision,
            roster_count=len(current),
            outcome=receipt["outcome"],
        ),
        "Wrong historical preparation",
    )

    previous = {}
    prior = {}
    if cmd.expected is None:
        creation = CreateSceneTemplateRequest(
            operation_id=cmd.operation_id,
            pin=pin,
            encounter=dict(title=cmd.title, ruleset_id=DND5E_MANUAL_V1.config_id),
        )
        require(
            binding.request_digest
            == digest(dict(world_id=world, request=creation.model_dump(mode="json"))),
            "Wrong creation digest",
        )
        require(
            enc.campaign_id is None
            and enc.session is None
            and enc.ruleset == DND5E_MANUAL_V1,
            "Wrong initial encounter scope",
        )
        require(
            enc.draft.model_dump(exclude={"entities"})
            == CombatEncounterDraft(title=cmd.title).model_dump(exclude={"entities"}),
            "Unexpected initial combat state",
        )
        require(
            packet["before"] is None
            and binding.origin == pin
            and binding.operation_id == cmd.operation_id
            and enc.revision == 1
            and roster.outcome == "created",
            "Wrong creation",
        )
    else:
        before = SceneTemplateView.model_validate(packet["before"])
        previous = actors(before)
        prior = packet["prior_actors"]
        require(
            isinstance(prior, dict)
            and (prior or not previous)
            and prior.keys() <= previous.keys(),
            "Invalid earlier managed actors",
        )
        require(binding.operation_id != cmd.operation_id, "Replayed preparation")
        require(
            before.encounter.draft.model_dump(exclude={"entities"})
            == enc.draft.model_dump(exclude={"entities"}),
            "Draft metadata changed",
        )
        require(
            before.binding == binding
            and cmd.expected.encounter_id == enc.encounter_id
            and cmd.expected.revision == before.encounter.revision,
            "Wrong prior encounter",
        )
        changed = enc.draft != before.encounter.draft
        exclude = {"draft", "revision", "updated_at"} if changed else set()
        require(
            before.encounter.model_dump(exclude=exclude)
            == enc.model_dump(exclude=exclude),
            "Encounter metadata changed",
        )
        require(
            enc.revision == cmd.expected.revision + int(changed)
            and roster.outcome == ("updated" if changed else "reused"),
            "Wrong revision transition",
        )
        # This diagnostic covers additive changes only. Never silently discard manual actors.
        require(
            list(current.values())[: len(previous)] == list(previous.values()),
            "Existing actor changed",
        )

    counts = Counter()
    managed = receipt["actors"]
    require(
        isinstance(managed, dict)
        and set(managed) == set(prior) | (current.keys() - previous.keys())
        and all(managed[k] == v for k, v in prior.items()),
        "Unaccounted actor",
    )
    names = {a.name for a in previous.values()}
    order = max((a.order for a in previous.values()), default=0)
    for key, actor in current.items():
        if key not in managed:
            continue
        fingerprint = managed[key]
        snap = actor.mechanics_snapshot
        require(
            isinstance(snap, SavedCombatMechanicsSnapshot)
            and snap == expected[snap.locator.statblock_id][0],
            "Wrong saved sheet",
        )
        counts[snap.locator.statblock_id] += 1
        if key not in previous:
            ac, hp = numeric_defaults(snap)
            require(
                ac is not None and hp is not None and hp > 0, "Invalid sheet defaults"
            )
            name = snap.resource["definition"]["identity"]["name"]
            order += 1
            require(
                actor.name.startswith(name + " ")
                and actor.name[len(name) + 1 :].isdigit()
                and actor.name not in names,
                "Wrong actor label",
            )
            names.add(actor.name)
            require(
                actor
                == CombatEntity(
                    id=key,
                    name=actor.name,
                    order=order,
                    ac=ac,
                    hp=hp,
                    max_hp=hp,
                    mechanics_snapshot=snap,
                ),
                "Wrong new actor",
            )
            require(
                fingerprint == digest(actor.model_dump(mode="json")),
                "Wrong actor receipt",
            )
    require(counts == {k: v[1] for k, v in expected.items()}, "Wrong managed counts")
    return dict(outcome=roster.outcome, total=len(current), managed=len(managed))
