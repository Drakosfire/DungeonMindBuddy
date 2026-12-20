"""Decode a clarification model's proposal before the host can use it."""

from hashlib import sha256
from typing import Annotated, Literal
from unicodedata import normalize
from uuid import UUID

from pydantic import AfterValidator, Field, TypeAdapter, model_validator

from .dialogue_projection import DialogueProposal, expand_dialogue, semantic_collaboration
from .native_statement_input import Strict
from .rules_authority_types import canonical_sha256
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
_SearchText = Annotated[str, Field(strict=True, max_length=240), AfterValidator(_nonblank)]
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
    search_text: _SearchText | None = Field(default=None, exclude_if=lambda value: value is None)


ContextualFollowupV1 = Annotated[
    ContextualReplyV1 | ContextualQuestionV1 | ContextualHandoffV1,
    Field(discriminator="route"),
]
_RESULT = TypeAdapter(ContextualFollowupV1)
_Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class HostFollowupMessageV1(Strict):
    """A dialogue occurrence. The turn identifier stays in App."""

    turn_id: UUID
    role: Literal["user", "assistant"]
    text: str = Field(strict=True)
    proposed_work: DialogueProposal | None = Field(default=None, exclude_if=lambda value: value is None)

    @model_validator(mode="after")
    def only_assistant_proposes(self):
        if self.role != "assistant" and self.proposed_work is not None:
            raise ValueError("A user message cannot carry assistant work")
        return self

    def provider_message(self):
        message = {"role": self.role, "text": self.text}
        if self.proposed_work is not None:
            message["proposed_work"] = semantic_collaboration(self.proposed_work.model_dump(mode="json"))
        return message


class ContextualFollowupInputV1(Strict):
    world_id: str = Field(min_length=1, strict=True)
    conversation_id: UUID
    pointer_revision: int = Field(ge=0, strict=True)
    turn_id: UUID
    dialogue: tuple[HostFollowupMessageV1, ...] = Field(min_length=2)

    @model_validator(mode="after")
    def original_request_last(self):
        current = self.dialogue[-1]
        if current.turn_id != self.turn_id or current.role != "user":
            raise ValueError("Clarification must end with the original user request")
        _nonblank(current.text)
        occurrences = [(message.turn_id, message.role) for message in self.dialogue]
        if len(set(occurrences)) != len(occurrences) or any(
            message.turn_id == self.turn_id for message in self.dialogue[:-1]
        ):
            raise ValueError("Clarification history must identify distinct prior occurrences")
        return self

    def provider_messages(self) -> tuple[dict, ...]:
        """Only user-visible dialogue crosses the provider boundary."""
        return tuple(message.provider_message() for message in self.dialogue)

    def bind_result(self, raw: str) -> "BoundContextualFollowupV1":
        result = decode_contextual_followup(raw, message_count=len(self.dialogue))
        self.require_prior_basis(result)
        return BoundContextualFollowupV1(input_sha256=canonical_sha256(self), result=result)

    def require_prior_basis(self, result: ContextualFollowupV1) -> None:
        if isinstance(result, ContextualHandoffV1) and not any(
            index < len(self.dialogue) and (self.dialogue[index - 1].text.strip()
            or self.dialogue[index - 1].proposed_work is not None)
            for index in result.basis
        ):
            raise ValueError("A contextual handoff needs a nonblank prior message")


class BoundContextualFollowupV1(Strict):
    """A proposal tied to one App input, without action authority."""

    input_sha256: _Digest
    result: ContextualFollowupV1

    def require_input(self, captured: ContextualFollowupInputV1) -> None:
        """Replay a trusted App proposal through the same input checks."""
        if self.input_sha256 != canonical_sha256(captured):
            raise ValueError("Clarification input changed after model dispatch")
        _validate_result(self.result, message_count=len(captured.dialogue))
        captured.require_prior_basis(self.result)


class ContextualBuildSearchV1(Strict):
    """An App-owned lexical query, separate from the submitted message."""

    input_sha256: _Digest
    world_id: str = Field(min_length=1, strict=True)
    conversation_id: UUID
    pointer_revision: int = Field(ge=0, strict=True)
    submission_id: UUID
    original_sha256: _Digest
    query: _Request
    search_text: _SearchText | None = Field(default=None, exclude_if=lambda value: value is None)

    @property
    def lexical_query(self):
        return self.search_text or self.query

    @classmethod
    def from_proposal(
        cls, captured: ContextualFollowupInputV1, proposal: BoundContextualFollowupV1, *, submission_id: UUID,
    ):
        proposal.require_input(captured)
        if not isinstance(proposal.result, ContextualHandoffV1):
            raise ValueError("A contextual query requires a handoff proposal")
        return cls(
            input_sha256=proposal.input_sha256,
            world_id=captured.world_id,
            conversation_id=captured.conversation_id,
            pointer_revision=captured.pointer_revision,
            submission_id=submission_id,
            original_sha256=sha256(captured.dialogue[-1].text.encode()).hexdigest(),
            query=proposal.result.request,
            search_text=proposal.result.search_text,
        )

    def require_request(self, *, world_id, original_message, conversation_id=None, submission_id=None):
        if (
            self.world_id != world_id
            or self.original_sha256 != sha256(original_message.encode()).hexdigest()
            or conversation_id is not None and self.conversation_id != conversation_id
            or submission_id is not None and self.submission_id != submission_id
        ):
            raise ValueError("Contextual query differs from the admitted Build request")


def build_followup_input(
    *, world_id: str, conversation_id: UUID, pointer_revision: int, turn_id: UUID,
    original_message: str, history: list[dict],
) -> ContextualFollowupInputV1:
    """Use Build's frozen history, including compressed repeated dialogue."""
    dialogue = tuple(
        HostFollowupMessageV1(turn_id=row["turn_id"], role=role, text=row[role],
            proposed_work=row.get("collaboration") if role == "assistant" else None)
        for row in expand_dialogue(history)
        for role in ("user", "assistant")
    )
    return ContextualFollowupInputV1(
        world_id=world_id, conversation_id=conversation_id,
        pointer_revision=pointer_revision, turn_id=turn_id,
        dialogue=(*dialogue, HostFollowupMessageV1(turn_id=turn_id, role="user", text=original_message)),
    )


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
    _validate_result(result, message_count=message_count)
    return result


def _validate_result(result: ContextualFollowupV1, *, message_count: int) -> None:
    if isinstance(result, ContextualHandoffV1):
        if result.search_text is not None:
            from .corpus_source_search import terms

            search_terms = set(terms(result.search_text))
            if not search_terms or len(search_terms) > 16 or not search_terms <= set(terms(result.request)):
                raise ValueError("Search text must use a bounded set of terms from the handoff")
        if max(result.basis) > message_count or len(set(result.basis)) != len(result.basis):
            raise ValueError("Clarification basis must identify distinct supplied messages")
    elif isinstance(result, ContextualQuestionV1):
        labels = {normalize("NFC", " ".join(option.label.split()).casefold()) for option in result.options}
        requests = {normalize("NFC", " ".join(option.request.split()).casefold()) for option in result.options}
        if len(labels) != len(result.options) or len(requests) != len(result.options):
            raise ValueError("Clarification choices must have distinct labels and requests")
