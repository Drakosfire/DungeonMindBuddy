"""Decode a clarification model's proposal before the host can use it."""

from typing import Annotated, Literal
from unicodedata import normalize

from pydantic import AfterValidator, Field, TypeAdapter

from .native_statement_input import Strict
from .source_writer_output import strict_json


def _nonblank(value: str) -> str:
    if not value.strip():
        raise ValueError("Clarification text must not be blank")
    if "\x00" in value:
        raise ValueError("Clarification text must not contain NUL")
    # Reject unpaired surrogates accepted by JSON escapes before storing text.
    value.encode("utf-8")
    return value


_Label = Annotated[str, Field(strict=True, max_length=120), AfterValidator(_nonblank)]
_Request = Annotated[str, Field(strict=True, max_length=2_000), AfterValidator(_nonblank)]
_Reply = Annotated[str, Field(strict=True, max_length=4_000), AfterValidator(_nonblank)]


class ContextualReplyV1(Strict):
    route: Literal["reply_user"]
    reply: _Reply


class ContextualChoiceV1(Strict):
    label: _Label
    request: _Request


class ContextualQuestionV1(Strict):
    route: Literal["ask_user"]
    question: _Request
    options: tuple[ContextualChoiceV1, ...] = Field(min_length=2, max_length=5)


class ContextualHandoffV1(Strict):
    route: Literal["return_to_jev"]
    request: _Request
    basis: tuple[Annotated[int, Field(strict=True, ge=1)], ...] = Field(min_length=1)


ContextualFollowupV1 = Annotated[
    ContextualReplyV1 | ContextualQuestionV1 | ContextualHandoffV1,
    Field(discriminator="route"),
]
_RESULT = TypeAdapter(ContextualFollowupV1)


def decode_contextual_followup(raw: str, *, message_count: int) -> ContextualFollowupV1:
    """Validate wire shape and one-based references against the supplied dialogue.

    A decoded result is a proposal. The conversation owner still determines
    grounding, target identity, permissions, and whether an action can run.
    """
    if message_count < 1:
        raise ValueError("Clarification requires a supplied dialogue")
    if len(raw.encode("utf-8")) > 16_384:
        raise ValueError("Clarification output exceeds its byte limit")
    result = _RESULT.validate_python(strict_json(raw))
    if isinstance(result, ContextualHandoffV1):
        if max(result.basis) > message_count or len(set(result.basis)) != len(result.basis):
            raise ValueError("Clarification basis must identify distinct supplied messages")
    elif isinstance(result, ContextualQuestionV1):
        labels = {normalize("NFC", " ".join(option.label.split()).casefold()) for option in result.options}
        requests = {normalize("NFC", " ".join(option.request.split()).casefold()) for option in result.options}
        if len(labels) != len(result.options) or len(requests) != len(result.options):
            raise ValueError("Clarification choices must have distinct labels and requests")
    return result
