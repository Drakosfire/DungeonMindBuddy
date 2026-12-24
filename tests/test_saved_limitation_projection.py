from evals.think_with_me.scorecard import _preview_segments
from application_state.agent_conversation.source_writer_output import LIMITATIONS
import pytest

def test_projection():
    claim = dict(kind="discussion", text="unchanged")
    for code, text in LIMITATIONS.items():
        original = dict(kind="limitation", code=code, text=text, question_phrase=None)
        expected = dict(kind="limitation", text=text)
        assert _preview_segments([claim, original]) == [claim, expected]
        assert original["code"] == code
        for change in [dict(code="unknown"), dict(text="different"), dict(question_phrase="extra"), dict(extra=True), dict(code=None)]:
            with pytest.raises(ValueError):
                _preview_segments([original | change])
        assert _preview_segments([original]) != [expected | {"extra": True}]
        assert _preview_segments([claim, original]) != [claim | {"text":"changed"}, expected]
