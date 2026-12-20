"""The expected outcome is never part of a decision request."""


def grade(prediction, expected):
    if prediction == expected:
        return "correct"
    if prediction is None:
        return "miss"
    if expected is None:
        return "unrequested"
    return "direction" if prediction[::2] != expected[::2] else "predicate"
