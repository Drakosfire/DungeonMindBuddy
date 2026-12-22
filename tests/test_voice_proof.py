import json

import pytest

from evals.conversation_first.voice_proof import VOICE, VARIANT, proof


def test_exact_change():
    def body(text):
        return json.dumps(dict(instructions=text, tools=[]))

    original = ("same", body(VOICE.text))
    changed = ("same", body(VARIANT["writer_voice"]))
    proof(original, changed)
    for wrong in [
        original,
        ("other", changed[1]),
        ("same", changed[1] + " "),
        ("same", body("unused")),
    ]:
        with pytest.raises(ValueError):
            proof(original, wrong)
