"""Current and retained limitation projection contracts, without providers."""
from copy import deepcopy
from itertools import permutations

import pytest

from application_state.agent_conversation.source_writer_output import project_surface_limitations


def project(codes=(), gaps=(), *, question='first and second', derive=True, partial=False, empty=False):
    return project_surface_limitations(list(codes), list(gaps), user_question=question,
        derive_missing=derive, host_partial=partial, empty_answer=empty, strict_gap_array=True)


@pytest.mark.parametrize('codes', [p for n in range(4) for p in permutations(
    ('unresolved_conflict','partial_retrieval','missing_requested_details'),n)])
def test_supplied_code_order_and_host_partial_are_preserved(codes):
    result=project(codes,partial=True)
    expected=list(codes)+([] if 'partial_retrieval' in codes else ['partial_retrieval'])
    assert [s.code for s in result]==expected
    assert all(s.question_phrase is None for s in result)


def test_derivation_and_original_gap_order_preserve_retained_duplicate_caveats():
    codes=['unresolved_conflict'];gaps=[{'question_phrase':'second'},{'question_phrase':'first'}]
    before=deepcopy((codes,gaps))
    result=project_surface_limitations(codes,gaps,user_question='first and second',
        derive_missing=True,host_partial=True,empty_answer=False,strict_gap_array=True)
    assert [(s.code,s.question_phrase) for s in result]==[
        ('unresolved_conflict',None),('missing_requested_details',None),
        ('partial_retrieval',None),('missing_requested_details','second'),('missing_requested_details','first')]
    assert (codes,gaps)==before
    assert result[1].text=='The retrieved evidence does not establish all the requested details.'
    assert result[-1].text=='The selected source excerpts do not establish: “first”.'


def test_historical_missing_flag_requirement_is_not_silently_upgraded():
    with pytest.raises(ValueError,match='Gaps require'):
        project(gaps=[{'question_phrase':'first'}],derive=False)
    assert len(project(['missing_requested_details'],[{'question_phrase':'first'}],derive=False))==2


def test_empty_answer_fallback_and_collaboration_only_are_distinct():
    assert project()==[]  # Existing collaboration/discussion can be sufficient.
    assert [s.code for s in project(empty=True)]==['missing_requested_details']
    assert [s.code for s in project(partial=True,empty=True)]==['partial_retrieval']
    assert [s.code for s in project(['partial_retrieval'])]==['partial_retrieval']


def test_exact_phrase_escaping_and_serialized_fields_remain_stable():
    result=project(gaps=[{'question_phrase':'rest-location'}],question='Which rest-location?',derive=True)
    assert result[-1].model_dump(mode='json')=={
        'kind':'limitation','code':'missing_requested_details',
        'text':'The selected source excerpts do not establish: “rest\\-location”.',
        'question_phrase':'rest-location'}


@pytest.mark.parametrize('codes,gaps,question',[
    (['unknown'],[],'first'),(['partial_retrieval','partial_retrieval'],[],'first'),
    ([1],[],'first'),('partial_retrieval',[],'first'),([],{},'first'),
    ([],[{'question_phrase':'absent'}],'first'),
    ([],[{'question_phrase':'first'}],'first first'),
    ([],[{'question_phrase':'first'},{'question_phrase':'first and'}],'first and second'),
    ([],[{'question_phrase':' first '}],' first '),
    ([],[{'question_phrase':'first\nsecond'}],'first\nsecond'),
    ([],[],''),
])
def test_malformed_or_unsafe_declarations_remain_rejected(codes,gaps,question):
    with pytest.raises(ValueError):
        project_surface_limitations(codes,gaps,user_question=question,
            derive_missing=True,host_partial=False,empty_answer=False,strict_gap_array=True)


@pytest.mark.parametrize('gaps',[{},'',[],()])
def test_existing_surface_iterable_decoding_and_native_array_requirement(gaps):
    kwargs=dict(user_question='first',derive_missing=True,host_partial=False,empty_answer=True)
    assert [s.code for s in project_surface_limitations([],gaps,strict_gap_array=False,**kwargs)]==['missing_requested_details']
    if isinstance(gaps,list):
        assert project_surface_limitations([],gaps,strict_gap_array=True,**kwargs)
    else:
        with pytest.raises(ValueError):
            project_surface_limitations([],gaps,strict_gap_array=True,**kwargs)


def test_unbound_optional_gaps_keep_generic_notice_for_cited_answer():
    gaps = [{"question_phrase": "first"}, {"question_phrase": "paraphrased detail"}]
    result = project_surface_limitations([], gaps, user_question="first and second",
        derive_missing=True, host_partial=True, empty_answer=False, strict_gap_array=True,
        allow_generic_gap=True)
    assert [(row.code, row.question_phrase) for row in result] == [
        ("missing_requested_details", None), ("partial_retrieval", None)]


def test_unbound_gap_cannot_hide_unsafe_later_entry():
    gaps = [{"question_phrase": "absent"}, {"question_phrase": " bad "}]
    with pytest.raises(ValueError, match="bounded displayable detail"):
        project_surface_limitations([], gaps, user_question="first",
            derive_missing=True, host_partial=False, empty_answer=False, strict_gap_array=True,
            allow_generic_gap=True)


def test_resolved_title_does_not_repeat_an_absent_question_as_missing():
    def project(*phrases, resolved=True):
        return project_surface_limitations(["missing_requested_details", "unresolved_conflict"],
            [{"question_phrase": phrase} for phrase in phrases], user_question="Use West Pier",
            derive_missing=True, host_partial=False, empty_answer=False, strict_gap_array=True,
            resolved_title=resolved)
    assert [s.code for s in project("exact title")] == ["unresolved_conflict"]
    assert project("Pier")[-1].question_phrase == "Pier"
    with pytest.raises(ValueError, match="exactly once"):
        project("exact title", resolved=False)
    with pytest.raises(ValueError, match="exactly once"):
        project("exact title", "West")
    with pytest.raises(ValueError, match="exactly once"):
        project("exact title", "exact title")
    with pytest.raises(ValueError, match="exactly once"):
        project("exact title", "another detail")
    with pytest.raises(ValueError, match="nonoverlapping"):
        project("West Pier", "Pier")
    with pytest.raises(ValueError, match="bounded displayable"):
        project("exact title", " bad ")


def test_single_repeated_detail_retains_declared_generic_notice_only():
    def project_gap(*phrases, declared=True):
        return project_surface_limitations(
            ["missing_requested_details"] if declared else [],
            [{"question_phrase": phrase} for phrase in phrases],
            user_question="Check the gate and the gate again.", derive_missing=True,
            host_partial=True, empty_answer=False, strict_gap_array=True, allow_repeated_gap=True,
        )

    assert [(row.code, row.question_phrase) for row in project_gap("the gate")] == [
        ("missing_requested_details", None), ("partial_retrieval", None)]
    assert project_gap("again")[-1].question_phrase == "again"
    for phrases in [("absent",), ("the gate", "again"), ("again", "again."),
                    ("the gate", "the gate"), (" the gate",), ("",)]:
        with pytest.raises(ValueError):
            project_gap(*phrases)
    with pytest.raises(ValueError):
        project_gap("the gate", declared=False)


def test_repeated_detail_can_overlap_itself():
    result = project_surface_limitations(
        ["missing_requested_details"], [{"question_phrase": "ha ha"}],
        user_question="What does ha ha ha mean?", derive_missing=True, host_partial=False,
        empty_answer=False, strict_gap_array=True, allow_repeated_gap=True,
    )
    assert [(row.code, row.question_phrase) for row in result] == [("missing_requested_details", None)]
