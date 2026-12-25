import pytest
from generationengine.types import ChoiceDecisionQuestion, DecisionRequest
from application_state.agent_conversation import surface_action_catalog as catalog
from application_state.agent_conversation.jev_retrieval_contract import MODEL, PROVIDER
from evals.right_action_intent.segment import segment_action, DEFINITIONS


def ballot(domain, keys):
    def question(name, choices):
        return ChoiceDecisionQuestion(name=name, question=f"Requested help: {domain.title()}. Choose.",
                                      options=tuple(choices), option_descriptions={k:k for k in choices})
    return DecisionRequest(provider=PROVIDER, model=MODEL, max_transport_retries=0,
        state={"surface":"world","user_utterance":"Please help."},
        questions=(question("requested_work",keys),question("source_scope",["include","exclude"])))


@pytest.mark.parametrize("domain", DEFINITIONS)
def test_subset(domain):
    offers = catalog.opening_action_menu("world", capabilities=tuple(catalog.CAPABILITIES),
        draft_origin="build", saved_origin="build", suggestion_origin="build",
        editable_chat=True, accent_previews=True, document_read="named_v2")
    parent = ballot(domain, offers)
    snapshot = parent.model_dump()
    narrow = segment_action(parent,domain)
    from application_state.agent_conversation.domain_menu import segment_action as runtime_segment
    assert runtime_segment(parent, domain) == narrow
    work,scope = narrow.questions
    assert parent.model_dump() == snapshot and scope == parent.questions[1] and narrow.state == parent.state
    assert tuple(k for k in offers if k in work.options) == work.options == tuple(work.option_descriptions)
    assert {"discuss","read_source"} <= set(work.options) < set(offers)
    assert ("write_document" in work.options) == (domain=="make")
    assert ("edit_document" in work.options) == (domain=="change")
    assert ("undo_document" in work.options) == (domain in ("change","run"))
    assert segment_action(ballot(domain,["discuss","read_source"]),domain).questions[0].options == ("discuss","read_source")


def test_reject_drift():
    with pytest.raises(ValueError):
        segment_action(ballot("change",["discuss","write_document"]),"make")
    with pytest.raises(ValueError):
        segment_action(ballot("make",["discuss","unknown"]),"make")


@pytest.mark.parametrize("domain", DEFINITIONS)
def test_make_wording_only(domain):
    from evals.right_action_intent.make_words import make_words, DESCRIPTIONS

    original = ballot(domain, DESCRIPTIONS)
    before = original.model_dump()
    changed = make_words(original, domain)
    assert before == original.model_dump()
    if domain != "make":
        assert changed is original
        return
    work = changed.questions[0]
    assert changed.state == original.state and changed.questions[1:] == original.questions[1:]
    assert work.options == original.questions[0].options == tuple(work.option_descriptions)
    assert work.option_descriptions == DESCRIPTIONS and work.question != original.questions[0].question
    with pytest.raises(ValueError):
        make_words(ballot("make", ["discuss", "unknown"]), "make")


def test_make_preserves_restricted_menu():
    from evals.right_action_intent.make_words import make_words

    keys = ("discuss", "read_source")
    work = make_words(ballot("make", keys), "make").questions[0]
    assert work.options == tuple(work.option_descriptions) == keys


@pytest.mark.parametrize("domain", DEFINITIONS)
def test_request_first_only_changes_make_instructions(domain):
    from evals.right_action_intent.make_words import make_words, request_first, REQUEST_FIRST

    original = ballot(domain, ("discuss", "write_document"))
    changed = request_first(original, domain)
    if domain != "make":
        assert changed is original
        return
    prior = make_words(original, domain)
    first, *rest = changed.questions
    assert first.question == REQUEST_FIRST != prior.questions[0].question
    assert changed.model_copy(update={"questions": (
        first.model_copy(update={"question": prior.questions[0].question}), *rest
    )}) == prior


def test_request_first_does_not_direct_unavailable_creation():
    from evals.right_action_intent.make_words import request_first

    original = ballot("make", ("discuss", "read_source"))
    assert request_first(original, "make") is original


def test_make_runtime_matches_reviewed_experiment():
    from application_state.agent_conversation.make_action import describe_make
    from evals.right_action_intent.make_words import request_first

    offers = catalog.opening_action_menu("world", capabilities=tuple(catalog.CAPABILITIES),
        draft_origin="build", saved_origin="build", suggestion_origin="build",
        editable_chat=True, accent_previews=True, document_read="named_v2")
    full = segment_action(ballot("make", offers), "make")
    assert "write_document" in full.questions[0].options
    assert describe_make(full) == request_first(full, "make")
