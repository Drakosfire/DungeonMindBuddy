import pytest

from evals.buddy_benchmark.build_page_edit import assess_caret


@pytest.mark.parametrize("mode", ["preview", "direct"])
@pytest.mark.parametrize("stale", [True, False])
def test_caret_delivery(mode, stale):
    prefix = "🐦 her".encode()
    body = prefix + b"ons"
    page = ("world", "page")
    before = {page:body, ("world", "neighbor"):b"stay"}
    start = len(prefix)
    at = len(body) if mode == "preview" else start
    prior = {**before, page:b"another edit"} if stale else None
    events = []
    if mode == "preview":
        events = [("preview", page, start), ("split_warning", page, start),
                  ("move", page, at), ("confirm", page, at)]
    events += [("save", page, at), ("undo", page, at)]
    saved = prior or {**before, page:body + b"\n\nA sparrow calls." if mode == "preview"
                      else prefix + b"A sparrow calls.ons"}
    case = dict(mode=mode, variant="stale_target" if stale else "primary", before=before,
                target=page, caret=start, relocated=len(body), observed_caret=start,
                events=[("conflict", page, start)] if stale else events, delivered=saved,
                reloaded=saved, restored=prior or before, intervening=prior)
    assert assess_caret(**case)["status"] == "pass"
    for k in ("events", "delivered", "reloaded", "restored", "observed_caret"):
        assert assess_caret(**{**case, k:None})["status"] == "unproven"
    for k in ("delivered", "reloaded", "restored"):
        assert assess_caret(**{**case, k:{page:body}})["status"] == "fail"
    for wrong in ([], [("save", page, at)] + case["events"], case["events"][1:]):
        assert assess_caret(**{**case, "events":wrong})["status"] == "fail"
    assert assess_caret(**{**case, "observed_caret":start-1})["status"] == "fail"
    if stale:
        for missing in (None, bytes([255])):
            with pytest.raises(ValueError):
                assess_caret(**{**case, "intervening":{**prior, page:missing}})
