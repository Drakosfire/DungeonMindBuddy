from importlib import import_module

import pytest


def migration(name):
    return import_module(f"application_state.migrations.versions.{name}")


@pytest.mark.parametrize("pending", [False, True])
def test_generated_image_storage_preserves_the_previous_lifecycle(pending):
    generated = migration("20261128_0208_generated_image_placement")
    moves = migration("20261122_0184_build_image_move_native_fence")
    source = (
        migration("20261127_0201_pending_build_records")._PENDING
        if pending else migration("20261101_0103_shared_native_turns")._NATIVE
    )
    previous = moves.extend_native_storage_shape(source)
    updated = generated.extend_storage_shape(previous, pending=pending)
    anchor = "WHEN completion->>'schema'='dmb_build_authoring_completion_v1' THEN"
    assert updated.count(anchor) == 1
    assert updated[updated.index(anchor):] == previous[previous.index(anchor):]
    assert "completion->>'schema'='dmb_build_image_move_completion_v1'" in updated
    assert "completion->>'schema'='dmb_build_generated_image_completion_v1'" in updated
    assert ("(completion->'placement')->'pointer_revision'=graph_context_receipt#>"
            "'{conversation_observation,pointer_revision}'" in updated) == pending
    with pytest.raises(RuntimeError, match="already installed"):
        generated.extend_storage_shape(updated, pending=pending)
    with pytest.raises(RuntimeError, match="predicate changed"):
        generated.extend_storage_shape(previous.replace(anchor, ""), pending=pending)
