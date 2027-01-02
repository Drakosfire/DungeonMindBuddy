from types import SimpleNamespace as NS

import pytest

from apps.live_control_server.services.discussion_origin_read import orientation_text
from application_state.agent_conversation.native_execution import orientation_origin
from application_state.agent_conversation.native_retrieval import NativeRetrievalSelectedV1


def test_outline_context_is_partial():
    assert orientation_text("# Heading\n\nLead\n\n## Next\n\nBody") == "Heading\nLead\nNext"
    assert orientation_text("# Title\n\n## Secrets\n\nPrivate body") == "Title\nSecrets"
    assert orientation_text("# Title\n\nPrivate body\n\n---") == "Title"
    assert orientation_text("# Title\n\n> Intro\n\nLater body\n\nMore") == "Title"
    assert orientation_text("Unstructured body") == "Title only"


def test_saved_context_only_for_unambiguous_discussion():
    origin = NS(text_selection=None, playable_target=None)
    intent = NS(origin_work=origin, working_text=None, client_work_state="none",
                pending_scene=None, surface_id="build")
    action = NS(surface_id="world", intent=intent)
    event = NativeRetrievalSelectedV1.model_construct(operation="finish_retrieval",
        selected_handles=(), selected_read=None, world_action=None, preview_capability=None,
        graph_guidance=None, draft_origin=None, saved_origin=None, revision_response=None,
        revision_destination=None)
    execution = NS(policy=NS(action=action), events=[event])
    assert orientation_origin(execution) == "build"
    execution.events = [event, event]
    assert orientation_origin(execution) is None
    for key in ("operation", "selected_handles", "selected_read", "draft_origin", "saved_origin", "world_action", "preview_capability", "revision_response"):
        execution.events = [event.model_copy(update={key: "occupied"})]
        assert orientation_origin(execution) is None
    execution.events = [event]
    intent.surface_id = "plan"
    assert orientation_origin(execution) is None
    origin.playable_target = object()
    assert orientation_origin(execution) == "plan"
    intent.origin_work = None
    assert orientation_origin(execution) is None


def test_missing_reader_leaves_discussion_alone():
    from apps.live_control_server.services.discussion_origin_read import saved_context
    origin = object()
    intent = NS(origin_work=origin, world_id="world", surface_id="build", surface_instance_id="instance")
    turn = NS(world_id="world", graph_context_execution=NS(policy=NS(action=NS(intent=intent)), events=[object()]))
    adapter = NS(request=NS(origin_work=origin, surface=NS(instance_id="instance")))
    assert saved_context(adapter, turn, "build", orientation=True) is None
    from application_state.agent_conversation.native_execution import NativeWriterAuthorizedV1
    turn.graph_context_execution.events = [NativeWriterAuthorizedV1.model_construct(discussion_saved=None)]
    assert saved_context(adapter, turn, "build", orientation=True) is None


def test_open_page_target_menu():
    from apps.live_control_server.services import conversation_caret as caret, conversation_document_edit as edit

    schema = caret.build_schema(edit._schema())
    assert set(schema["required"]) == set(schema["properties"])
    assert set(schema["properties"]["operation"]["enum"]) == {
        "insert_at_caret", "replace", "clarify", "section_start", "section_end", "append",
    }
    assert schema["properties"]["section_id"]["type"] == ["string", "null"]
    args = caret.BuildArguments.model_validate(dict(
        target="open_page", title="", operation="section_end", section_id="section2",
        first_id=None, last_id=None, requires_recap=False, campaign=None, session=None,
        session_literal=None, background_campaigns=[], replacement="Bells.", page_reference="", quote=""))
    assert args.section_id == "section2"


@pytest.mark.parametrize("surface", ["build", "adventure"])
def test_saved_adventure_names_only_the_pinned_scene(surface):
    from hashlib import sha256

    from application_state.agent_conversation.types import DiscussionOriginWorkV1
    from apps.live_control_server.services.discussion_origin_read import _excerpt

    markdown = (
        "<!-- dmb-playable-element:v1 kind=scene id=scene:first -->\n"
        f"## Opening <https://buddy.dungeonmind.net/{surface}?documentId=11111111-2222-4333-8444-555555555555>\nThe procession starts.\n"
        "<!-- dmb-playable-element:v1 kind=scene id=scene:second -->\n"
        "## Confrontation\nTwo thieves."
    )
    digest = sha256(markdown.encode()).hexdigest()
    origin = DiscussionOriginWorkV1.model_validate(dict(
        work=dict(kind="plan", object_id="plan", expected_revision=8,
                  expected_revision_n=5, expected_content_sha256=digest),
        playable_target=dict(schema="dmb_plan_playable_target_v1", kind="scene", id="scene:first"),
        scene_saved=True,
    ))
    work = NS(world_id="world", owner_id="world", owner_kind="world", kind="plan",
              object_id="plan", revision=8, changed_since_expected=False, plan_markdown=markdown,
              content_basis=NS(document_id="plan", world_id="world", object_revision=8,
                               revision_n=5, content_sha256=digest))
    excerpt = _excerpt("world", origin, work)
    assert excerpt.title.startswith("Saved Adventure · selected scene only · Opening")
    assert "11111111" not in excerpt.title and "documentId" not in excerpt.title
    assert excerpt.text.strip() == "The procession starts."
    assert not excerpt.truncated
    framed = _excerpt("world", origin, work, orientation=True)
    assert framed.title == excerpt.title and framed.text == "Title only" and framed.truncated
    work.plan_markdown = markdown.replace("Opening", "Changed")
    with pytest.raises(ValueError, match="Saved text changed"):
        _excerpt("world", origin, work)
