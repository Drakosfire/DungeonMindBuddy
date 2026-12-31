from uuid import uuid4

from apps.live_control_server.services import corpus_input_comparison as comparison
from apps.live_control_server.services import corpus_worker as worker
from tests.test_corpus_reader import page, response


def test_recap_comparison_checks_both_requests_and_separates_scope():
    active, prior = page(2), page(1)
    attempt, original, archive = uuid4(), {"sources": []}, {}

    def record(request):
        key = worker.digest([worker.PROFILE, str(attempt), original, request])
        answer = response({"records": [], "decisions": []} if archive else {"needs": []})
        archive[key] = {"request": request, "response": answer, "reuse_scope": "scope"}
        return answer

    worker.reader.read(active, [prior], respond=record)
    assert len(archive) == 2

    def check(target=active, history=prior, scope="scope"):
        return comparison.compare_requests(1, target, [history], scope, attempt, original, archive)

    result = comparison.InputComparison
    assert check() == result(1, True, True)
    assert check(scope="new-owner") == result(1, False, True)
    assert check(history=page(1, "The ship sank."), scope="edited") == result(1, False, False)
    assert check(target=page(2, "New recap."), scope="edited") == result(1, False, False)
    first = next(iter(archive.values()))
    valid = first["response"]
    for broken in (None, {}, {"status": "incomplete"}, response({"needs": "bad"})):
        first["response"] = broken
        assert check() == result(1, None, None)
    first["response"] = valid
    assert check() == result(1, True, True)
    for entry in archive.values():
        del entry["reuse_scope"]
    assert check() == result(1, None, True)
    archive.popitem()
    assert check() == result(1, None, None)
