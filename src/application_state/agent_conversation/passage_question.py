"""The Page owner's question state. A choice identifies an excerpt, never a new destination."""
from hashlib import sha256
from typing import Literal
from unicodedata import normalize
from uuid import UUID, uuid5

from pydantic import Field, model_validator

from .collaboration import Closed
from .objective_evidence import ObjectiveGap
from .revision_destination import CitedParagraph, MAX_REVISION_LEADS


class Passage(Closed):
    target: CitedParagraph
    title: str
    text: str

    @model_validator(mode="after")
    def exact(self):
        ref = self.target
        raw = self.text.encode()
        if (not self.title.strip() or not self.text.strip() or ref.continuation_byte is not None
                or ref.end_byte - ref.start_byte != len(raw) or sha256(raw).hexdigest() != ref.paragraph_sha256):
            raise ValueError("Invalid cited paragraph")
        return self


class Exchange(Closed):
    earlier_request: str
    earlier_reply: str


class Correction(Closed):
    user_utterance: str = Field(min_length=1)
    completed_exchanges: tuple[Exchange, ...]
    amendments: tuple[str, ...] = ()

    def amend(self, message):
        return self.model_copy(update={"amendments": (*self.amendments, message)})


class PassageReply(Closed):
    question_turn: UUID
    turn_id: UUID
    change: Literal["title", "select", "unresolved", "cancel", "reject", "apply", "amend"]
    key: UUID | None = None

    def validate_for(self, pending, turn_id):
        if isinstance(pending, PassageTitle):
            if (self.turn_id != turn_id or turn_id in (pending.origin_turn, pending.question_turn)
                    or self.question_turn != pending.question_turn
                    or self.change not in ("title", "cancel", "unresolved")
                    or (self.change == "title") != (self.key is not None)):
                raise ValueError("Unbound passage title")
            return
        if (self.change == "title" or not isinstance(pending, (PendingPassage, PassageProposal)) or turn_id != self.turn_id
                or turn_id == self.question_turn or pending.question_turn != self.question_turn):
            raise ValueError("Stale passage reply")
        if self.change == "select":
            if not isinstance(pending, PendingPassage) or self.key not in pending.options():
                raise ValueError("Expected an offered passage")
        elif (self.key is not None or self.change == "apply" and not isinstance(pending, PassageProposal)
              or self.change == "reject" and not isinstance(pending, PendingPassage)):
            raise ValueError("Wrong passage response")


class PassageTitle(ObjectiveGap):
    """No passage was selected. The answer can identify only the missing page."""
    awaiting_title: Literal[True] = True
    correction: Correction

    @model_validator(mode="after")
    def check_origin(self):
        if self.searches or self.correction.amendments or self.revision_id != str(self.origin_turn):
            raise ValueError("Invalid passage title question")
        return self

    def card(self, *, preview=False):
        return dict(question_turn=str(self.question_turn), mode="preview_title" if preview else "edit_title",
                    prompt="Which page contains the original passage?",
                    preview=("Enter the exact page title to preview the correction without saving." if preview else
                             "Enter the exact page title to apply the correction there."),
                    consequence="", choices=[])

    def successor(self, turn, decision, pending):
        decision.validate_for(self, turn.turn_id)
        if isinstance(pending, PassageTitle):
            return self.model_copy(update={"question_turn": turn.turn_id})
        if (decision.change != "title" or pending.correction != self.correction
                or pending.origin_turn != self.origin_turn or pending.question_turn != turn.turn_id):
            raise ValueError("The correction changed")
        targets = (pending.passage,) if isinstance(pending, PassageProposal) else pending.passages
        if any(item.target.document_id != decision.key for item in targets):
            raise ValueError("The passage is on another page")
        return pending


class _Question(ObjectiveGap):
    revision_id: str = Field(pattern=r"^[0-9a-f]{64}$")
    correction: Correction

    @model_validator(mode="after")
    def check_basis(self):
        if self.searches or self.origin_turn == self.question_turn and self.correction.amendments:
            raise ValueError("Unexpected question history")
        return self

    def repeat(self, turn, decision):
        decision.validate_for(self, turn.turn_id)
        if decision.change not in ("amend", "unresolved"):
            raise ValueError("Only an unresolved request can repeat")
        basis = self.correction.amend(turn.user_text) if decision.change == "amend" else self.correction
        return self.model_copy(update=dict(correction=basis, question_turn=turn.turn_id))


class PassageProposal(_Question):
    proposal: Literal[True] = True
    passage: Passage
    replacement: str = Field(min_length=1)

    @model_validator(mode="after")
    def changed(self):
        if (self.replacement.strip() != self.replacement or self.replacement == self.passage.text
                or "\r" in self.replacement or "\x00" in self.replacement):
            raise ValueError("Expected changed wording")
        return self

    def card(self, *, preview=True):
        if not preview:
            raise ValueError("Only a preview can offer Apply")
        return dict(question_turn=str(self.question_turn), mode="preview",
            prompt=f"Proposed revision for {self.passage.title}",
            preview=f"Original\n{self.passage.text}\n\nRevision\n{self.replacement}",
            consequence="Apply replaces only this passage.", choices=[])

    def successor(self, turn, decision, pending):
        updated = self.repeat(turn, decision)
        if decision.change == "amend" and isinstance(pending, PassageProposal):
            return updated.model_copy(update={"replacement": pending.replacement})
        return updated


class PendingPassage(_Question):
    passages: tuple[Passage, ...] = Field(min_length=1, max_length=MAX_REVISION_LEADS)

    @model_validator(mode="after")
    def distinguishable(self):
        locators, excerpts, labels = set(), set(), set()
        for item in self.passages:
            ref = item.target
            location = (ref.document_id, ref.start_byte)
            excerpt = (ref.document_id, " ".join(normalize("NFKC", item.text).lower().split()))
            label = " · ".join((item.title, "excerpt", item.text))
            display = " ".join(normalize("NFKC", label).casefold().split())
            if location in locators or excerpt in excerpts or display in labels:
                raise ValueError("The proposed excerpts do not distinguish two locations")
            locators.add(location)
            excerpts.add(excerpt)
            labels.add(display)
        return self

    def options(self):
        return {uuid5(self.question_turn, item.target.model_dump_json()): item for item in self.passages}

    def selection(self, *, question_turn, key, turn_id):
        reply = PassageReply(question_turn=question_turn, turn_id=turn_id, change="select", key=key)
        reply.validate_for(self, turn_id)
        return reply

    def proposal_for(self, turn, decision, replacement):
        decision.validate_for(self, turn.turn_id)
        if decision.change != "select":
            raise ValueError("A preview requires one chosen passage")
        return PassageProposal(origin_turn=self.origin_turn, question_turn=turn.turn_id,
            revision_id=self.revision_id, correction=self.correction, passage=self.options()[decision.key],
            replacement=replacement)

    def successor(self, turn, decision, pending):
        if isinstance(pending, PassageProposal):
            return self.proposal_for(turn, decision, pending.replacement)
        return self.repeat(turn, decision)

    def card(self, *, preview=False):
        return dict(question_turn=str(self.question_turn), mode="choose",
            prompt="Which passage should I revise?", preview="I found these possible sources.",
            consequence=("Choosing a passage shows the revision without saving." if preview else
                         "Choosing a passage saves the correction there."),
            choices=[dict(key=str(key), name=item.title, kind="excerpt", detail=item.text,
                          view=dict(path="/build", parameter="documentId", id=str(item.target.document_id)))
                     for key, item in self.options().items()])
