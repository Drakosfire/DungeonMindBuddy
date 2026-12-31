"""Private comparison of two complete owner-admitted inventory reads."""

from .projection import LINKS, SAME_CHARACTER, active, anchor, campaign_of, facts


def _relevant(rows):
    return tuple(
        r
        for r in rows
        if active(r)
        and (
            r.predicate in LINKS
            or r.predicate in (SAME_CHARACTER, "dnd5e:name", "dnd5e:classification")
        )
    )


def require_inventory_continuity(previous, replacement, *, characters, campaigns):
    """Compare stable PC and item witnesses, including prior session cutoffs.

    Both reads must be complete and independently authorized. The caller supplies
    all PCs and all campaign choices, including those from private observations.
    The same names or same visible counts cannot establish witness identity.
    """
    old, new = _relevant(previous), _relevant(replacement)
    pcs = set(characters)
    scopes = {"", *campaigns}
    for rows in (old, new):
        for row in rows:
            scope = campaign_of(row)
            if scope is None:
                continue
            scopes.add(scope)
            if (
                row.predicate == "dnd5e:classification"
                and row.value.kind == "term_ref"
                and row.value.term == "dnd5e:player_character"
            ):
                pcs.add(row.subject_entity_id)
    verified = set()
    for scope in sorted(scopes):
        pair = [
            tuple(r for r in rows if campaign_of(r) in ("", scope))
            for rows in (old, new)
        ]
        # The projector changes only at a point anchor, except that unsupported
        # time ranges are visible exclusively in the unbounded read.
        sessions = {1}
        for rows in pair:
            sessions.update(s for r in rows if (s := anchor(r.metadata)) is not None)
        for pc in sorted(pcs):
            for through in (None, *sorted(sessions)):
                left = facts(pair[0], pc, scope, through)
                right = facts(pair[1], pc, scope, through)
                if left != right:
                    raise ValueError("Inventory identity or custody evidence changed")
                if through is None and left[0]:
                    verified.add(pc)
    if verified != pcs:
        raise ValueError("Unverified inventory character")
    return frozenset(verified)


def transfer_verified_players(
    conn,
    checkpoint,
    *,
    world,
    native_world,
    version,
    previous,
    replacement,
    campaigns,
    verified_pc_ids,
):
    """Trusted offline operation on complete, pinned owner reads of one World.

    The operator independently verifies PC identity, owner access and admission
    under both bindings. Never accept client-supplied rows or PC attestations.
    """
    from application_state.ingest.player_parity import restore_player_history

    from .dependencies import require_player_records

    previous, replacement = tuple(previous), tuple(replacement)
    stable = require_inventory_continuity(
        previous, replacement, characters=checkpoint.characters, campaigns=campaigns
    )
    require_player_records(previous, replacement)
    if not stable.issubset(verified_pc_ids):
        raise ValueError("Unverified player identity")
    return restore_player_history(
        conn,
        checkpoint,
        world=world,
        native_world=native_world,
        version=version,
        verified_pc_ids=stable,
    )
