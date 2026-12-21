import json
import pytest
from evals import twm_veto as launcher
from evals.think_with_me import veto_projection as v


def test_two_lines():
    a = launcher.ACTIVATION
    p = launcher.PAGE
    old = {p: "WorldQuestionIntentV1(**common, page_key=request.page_key,", a: ""}
    lines = [
        '                fields["screen_key"] = getattr(adapter.submitted_intent, "page_key", None)\n',
        '                fields["result_format"] = "action_check_v1"\n',
    ]
    launcher.check_delta([a], old, dict(old, **{a: "".join(lines)}))
    for x in ("", *lines, "".join(lines) * 2, "".join(lines[::-1])):
        with pytest.raises(ValueError):
            launcher.check_delta([a], old, dict(old, **{a: x}))


def sample(active=True, work="propose_adventure_edit_with_source", action=0.1):
    labels = [work, "discuss"]
    if active and "describe_screen" not in labels:
        labels.append("describe_screen")

    def choice(label, p, labels):
        prob = dict.fromkeys(labels, 0.0)
        prob[label] = p
        prob[next(k for k in labels if k != label)] = 1 - p
        return dict(selected=label, kind="choice", probabilities=prob)

    answers = dict(requested_work=choice(work, 0.8, labels))
    if active:
        answers["requested_result"] = choice(
            "use_action" if action > 0.5 else "develop_in_chat",
            max(action, 1 - action),
            ["develop_in_chat", "use_action", "answer_in_chat"],
        )
    vote = dict(
        provider_attempt_id="a",
        answers=answers,
        **{k: x["selected"] for k, x in answers.items()},
    )
    menu = {
        k: dict(criteria=dict.fromkeys(x["probabilities"], "choice"))
        for k, x in answers.items()
    }
    opening = dict(
        model="jev-1.14.0",
        state=dict(surface="world", user_utterance="Question"),
        questions=menu,
    )
    event = dict(
        kind="native_retrieval_selected_v1",
        operation="finish_retrieval",
        controller_attempt_id="a",
    )
    execution = dict(
        policy=dict(action=dict(intent=dict(page_key="plan"))), events=[event]
    )
    return [
        "candidate" if active else "control",
        "Question",
        vote,
        opening,
        execution,
        [dict(input=[dict(content='{"requested_work":"discuss"}')])],
    ]


def test_effect_not_inferred():
    args = sample()
    assert v.project(*args)["veto_expected"]
    event = args[4]["events"][0]
    event["operation"] = "discover_more"
    assert v.project(*args)["contract_mismatch"]
    assert v.project(*args)["effective"]["operation"] == "discover_more"
    assert not v.project(*sample(False))["veto_expected"]
    assert not v.project(*sample(action=0.91))["veto_expected"]


def test_screen():
    args = sample(work="describe_screen")
    args[4]["events"][0]["screen_key"] = "plan"
    with pytest.raises(KeyError):
        v.project(*args)
    args[5][0]["input"][0]["content"] = json.dumps(
        dict(requested_work="discuss", screen_at_send=v.SCREEN)
    )
    assert not v.project(*args)["contract_mismatch"]


@pytest.mark.parametrize(
    "fault",
    [
        "wrong_attempt",
        "wrong_page",
        "label",
        "creative",
        "result",
        "probability",
        "menu",
        "writer",
        "purpose",
    ],
)
def test_reject(fault):
    args = sample()
    event = args[4]["events"][0]
    if fault == "wrong_attempt":
        event["controller_attempt_id"] = "x"
    if fault == "wrong_page":
        args[4]["policy"]["action"]["intent"]["page_key"] = "play"
    if fault == "label":
        args[3]["state"]["page_at_send"] = "Adventure"
    if fault == "creative":
        event["creative_response"] = False
    if fault == "result":
        args[2]["requested_result"] = "use_action"
    if fault == "probability":
        args[2]["answers"]["requested_result"]["probabilities"]["use_action"] = 0.9
    if fault == "menu":
        del args[3]["questions"]["requested_work"]["criteria"]["describe_screen"]
    if fault in ("writer", "purpose"):
        args[5][0]["input"][0]["content"] = json.dumps(
            dict(
                requested_work="discuss",
                **{
                    (
                        "screen_at_send" if fault == "writer" else "requested_result"
                    ): None
                },
            )
        )
    with pytest.raises(ValueError):
        v.project(*args)


def test_vetoed_proposal_in_writer_is_a_failure():
    args = sample()
    args[-1][0]["input"][0]["content"] = '{"requested_work":"write_current_page"}'
    assert v.project(*args)["contract_mismatch"]


def test_interrupted_without_votes_retains_prompt(tmp_path, monkeypatch):
    from evals.think_with_me import world_projection as capture

    opening = sample()[3]
    writer = dict(
        input=[
            dict(
                content=json.dumps(
                    dict(requested_work="discuss", screen_at_send=v.SCREEN)
                )
            )
        ]
    )
    prompts = [
        dict(api_mode=mode, provider_attempt_id=str(i), payload_sha256="pin")
        for i, mode in enumerate(("decision", "responses"))
    ]

    def payload(directory, prompt):
        return opening if prompt == prompts[0] else writer

    monkeypatch.setattr(v, "payload", payload)
    monkeypatch.setattr(capture, "payload", payload)
    unknown = dict(status="unknown")
    attempts = [dict(attempt=1)]
    vote = v.attach("candidate", "Question", tmp_path, unknown, attempts, prompts)
    retained = capture.partial(tmp_path, vote, prompts, veto=True)
    assert retained["interrupted"] and retained["vote"] == unknown
    assert retained["requests"][1]["writer_context"] == {"screen_at_send": v.SCREEN}
    with pytest.raises(ValueError):
        v.attach("candidate", "changed", tmp_path, unknown, attempts, prompts)
    with pytest.raises(ValueError):
        v.attach("control", "Question", tmp_path, unknown, attempts, prompts)
