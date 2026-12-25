"""Synthetic World ballots only. No worker, provider or action execution."""

import pytest

from evals.think_with_me import world_projection as w, pi_pair, veto_projection as v


def ballot(work, *, surface="adventure", share=0.9, action=0.75):
    def choice(key, options, p):
        probs = {x: (1 - p) / (len(options) - 1) for x in options}
        probs[key] = p
        return dict(kind="choice", selected=key, probabilities=probs)

    labels = ["discuss", "read_source", "inspect_relationship"]
    if work == "preview_document":
        labels.append(work)
    if surface:
        direct = f"propose_{surface}_edit"
        labels.extend([direct, direct + "_with_source"])
    answers = dict(requested_work=choice(work, labels, share))
    if surface:
        answers["requested_result"] = choice("use_action", sorted(v.RESULTS), action)
    vote = dict(
        answers=answers,
        provider_attempt_id="first",
        **{k: x["selected"] for k, x in answers.items()},
    )
    opening = dict(
        model="jev-1.14.0",
        state=dict(user_utterance="Q", surface="world"),
        questions={
            k: dict(criteria=dict.fromkeys(x["probabilities"], "criterion"))
            for k, x in answers.items()
        },
    )
    return vote, opening


def run(data, expected, *, more=False, action=None, writers=()):
    vote, opening = data
    event = dict(
        kind="native_retrieval_selected_v1",
        controller_attempt_id="first",
        operation="discover_more" if more else "finish_retrieval",
        world_action=action,
    )
    execution = dict(policy=dict(action=dict(intent={})), events=[event])
    return w.project(
        "candidate",
        "Q",
        vote,
        opening,
        execution,
        writers,
        pi_summary=dict(opening_provider_attempt_id="first", work=expected),
        single_loop=True,
    )


@pytest.mark.parametrize("surface", ["adventure", "build"])
@pytest.mark.parametrize("source", [True, False])
@pytest.mark.parametrize(
    "share,action,keep",
    [
        (0.8, 0.7, True),
        (0.5, 0.8, False),
        (0.9, 0.5, False),
        (0.38, 0.9, False),
        (0.8, 0.4, False),
    ],
)
def test_proposal_majorities(surface, source, share, action, keep):
    work = f"propose_{surface}_edit" + ("_with_source" if source else "")
    data = ballot(work, surface=surface, share=share, action=action)
    expected = work if keep else ("read_source" if source else "discuss")
    resolution = work if keep else None
    row = run(data, expected, more=source, action=resolution)
    assert row["vote"]["answers"] == data[0]["answers"]
    assert row["effective"]["world_action"] == resolution
    with pytest.raises(ValueError):
        run(data, expected, more=source, action=None if keep else work)
    with pytest.raises(ValueError):
        run(data, expected, more=not source, action=resolution)


@pytest.mark.parametrize("surface", ["adventure", None])
@pytest.mark.parametrize("work", ["inspect_relationship", "preview_document", "read_source", "discuss"])
def test_result_does_not_grant_action(work, surface):
    data = ballot(work, surface=surface)
    more = work != "discuss"
    expected = "read_source" if more else "discuss"
    run(data, expected, more=more)
    if work == "preview_document":
        with pytest.raises(ValueError):
            run(data, "discuss", more=False)
    with pytest.raises(ValueError):
        run(data, expected, more=more, action="propose_adventure_edit")
    with pytest.raises(ValueError):
        run(
            data,
            expected,
            more=more,
            writers=[dict(input=[dict(content='{"requested_result":"use_action"}')])],
        )
    menu = data[1]["questions"]
    if surface:
        del menu["requested_result"]
    else:
        menu["requested_result"] = dict(criteria=dict.fromkeys(v.RESULTS))
    with pytest.raises(ValueError):
        run(data, expected, more=more)


@pytest.mark.parametrize(
    "relation,more,work",
    [
        ("repeat", True, "discuss"),
        ("amend", True, "read_source"),
        ("amend", False, "discuss"),
    ],
)
def test_revision_owns_existing_objective(relation, more, work):
    vote, _ = ballot("propose_build_edit", surface="build")
    selected = dict(
        operation="discover_more" if more else "finish_retrieval",
        revision_response=dict(relation=relation),
    )
    summary = dict(work=work, opening_provider_attempt_id="first")
    pi_pair.check_choice(summary, vote, selected, single_loop=True)
    with pytest.raises(ValueError):
        pi_pair.check_choice(
            dict(summary, work="propose_build_edit"), vote, selected, single_loop=True
        )


@pytest.mark.parametrize("result", ["develop_in_chat", "answer_in_chat"])
def test_chat_result_veto_keeps_independent_read(result):
    data = ballot("propose_adventure_edit_with_source")
    vote, opening = data
    vote["requested_result"] = result
    answer = vote["answers"]["requested_result"]
    answer.update(
        selected=result,
        probabilities={k: 0.8 if k == result else 0.1 for k in v.RESULTS},
    )
    run(data, "read_source", more=True)
    with pytest.raises(ValueError):
        run(
            data,
            "propose_adventure_edit_with_source",
            more=True,
            action=vote["requested_work"],
        )
    answer["probabilities"][result] = 0.7
    with pytest.raises(ValueError):
        run(data, "read_source", more=True)


def test_historical_pi_menu_requires_no_second_question():
    data = ballot("propose_adventure_edit")
    vote, opening = data
    with pytest.raises(ValueError):
        v.validate("control", "Q", vote, opening)
    del vote["answers"]["requested_result"], vote["requested_result"]
    del opening["questions"]["requested_result"]
    v.validate("control", "Q", vote, opening)
    with pytest.raises(ValueError):
        v.validate("control", "Q", vote, opening, single_loop=True)
