import pytest

from application_state.agent_conversation.session_plan_spans import plan_body_options


def row(text, index=0, **changes):
    passage = dict(kind="original_plan", selection_id=f"record{index}.0", text=text)
    return dict({"kind": "plan", "truncated": False, "passages": [passage]}, **changes)


def test_preserve_original_text_and_local_indices():
    text = "Threats planned: Warden, Keeper."
    plan = ("# Gate\n\n<!-- dmb-playable-element:v2 kind=beat id=beat:arrival -->\n"
            "## Arrival\n<!-- dmb-playable-element:v2 kind=scene id=scene:gate -->\n"
            "### Gate\n  " + text + "  \n")
    packet = {"records": [row(text, kind="review"), row(plan, 1), row("x" * 256, 2)]}
    assert plan_body_options(packet) == {"record1.0": text, "record2.0": "x" * 256}


@pytest.mark.parametrize("record", [
    row(""), row("# Title"), row("First\nSecond"), row("Warden\nWarden"),
    row("# Gate   guard\nGate guard"), row("<!-- unknown -->\nWarden"),
    row("<details>"), row("x" * 257), row("partial", truncated=True),
    row("hidden", status="unavailable"), row("wrong", 1), row("none", passages=[]),
    row("note", kind="review"), row("roster", kind="preparation"),
    row("wrong", passages=[dict(kind="scene_note", selection_id="record0.0", text="note")]),
])
def test_no_plan_option(record):
    assert plan_body_options({"records": [record]}) == {}


def test_fresh_and_retained_plan_format_boundaries():
    from types import SimpleNamespace
    from application_state.agent_conversation.session_plan_spans import FORMAT, world_version

    work = dict(schema="dmb_world_discussion_v1", completed_sessions=dict(
        records=[row("Warden"), row("First\nSecond", 1)]))
    assert plan_body_options(work["completed_sessions"]) == {"record0.0": "Warden"}
    rules = SimpleNamespace(lookups=[])
    frame = dict(native_statements=dict(statements=[]), native_body_evidence=dict(excerpts=[]),
                 native_assertions=None)
    old = "surface_native_evidence_selectors_v2"
    args = work, rules, frame, None
    assert world_version(*args, direct=False, actual=old) == 14
    assert world_version(*args, direct=False, retained=True, actual=old) == 2
    assert world_version(*args, direct=False, retained=True, actual=FORMAT) == 14
    work["dialogue_reference"] = ["previous"]
    assert world_version(*args, direct=False, retained=True, actual=FORMAT) != 14
    assert world_version(*args, direct=False, retained=True, actual=old) == 2
