import pytest
from apps.live_control_server.services.player_inventory.continuity import (
    require_inventory_continuity,
)
from tests.test_player_inventory import assertion, world, read


def check(rows):
    return require_inventory_continuity(
        world(), rows, characters={"pc"}, campaigns={"a"}
    )


def test_stable_inventory_identity_is_independent_of_order():
    assert check(reversed(world())) == {"pc"}
    assert check(world() + [assertion("new", "unrelated", "name", "Lantern")]) == {"pc"}
    with pytest.raises(ValueError, match="Unverified"):
        require_inventory_continuity([], [], characters={"pc"}, campaigns=[])


@pytest.mark.parametrize(
    "change",
    [
        assertion("get", "other", "possesses", "i", 5, "a"),
        assertion("get", "pc", "possesses", "i", 5, "b"),
        assertion("get", "pc", "possesses", "i", 6, "a"),
        assertion("get", "pc", "holds", "i", 5, "a"),
        assertion("different", "pc", "possesses", "i", 5, "a"),
    ],
)
def test_inventory_rejects_changed_witnesses(change):
    with pytest.raises(ValueError, match="evidence changed"):
        check(world()[:-1] + [change])


def test_same_visible_item_is_not_the_same_review_basis():
    after = world()[:-1] + [assertion("different", "pc", "possesses", "i", 5, "a")]
    assert read(after)[0]["name"] == read(world())[0]["name"]
    assert read(after)[0]["basis"] != read(world())[0]["basis"]
    with pytest.raises(ValueError):
        check(after)


def test_history_mismatch_even_if_latest_name_is_equal():
    old = world() + [assertion("a", "i", "name", "Old", 6, "a")]
    new = world() + [assertion("a", "i", "name", "Old", 8, "a")]
    assert read(old) == read(new)
    assert read(old, 7) != read(new, 7)
    with pytest.raises(ValueError, match="evidence changed"):
        require_inventory_continuity(old, new, characters={"pc"}, campaigns={"a"})
