"""B04 private-campaign transfer. Bind these requests to the retained Action menus.

The labels and fixture names below are scorer-only. No product writes.
"""
from typing import NamedTuple


class Probe(NamedTuple):
    key: str
    anchor: str
    expected: str
    utterance: str


# The same open page, before and after the GM cancelled a title clarification.
PLACEMENT = {
    "edit_document": (
        "Put that somewhere it fits on the page.",
        "Put that in a good spot here.",
        "Find a spot for that on this page and put it there.",
        "Go ahead and work that into the page.",
        "Put those notes in a sensible place in the outline.",
        "Work that into this page where it makes sense.",
        "Can you put that somewhere appropriate on the page?",
        "Pick the right section for that and add it.",
        "Add that to the page wherever you think best.",
        "Please fit that into the outline for me.",
    ),
    "discuss": (
        "What would be a good spot for that on the page?",
        "Where would that fit here? Just advise.",
        "Could that fit somewhere in the outline? Don't put it there yet.",
        "I want to put that on this page later. Recommend a spot.",
        "That could go on this page. What do you think?",
        "Would you work that into the outline or keep it separate?",
        "Tell me where to put it. I'll make the change myself.",
        "I almost asked you to insert that. Hold off.",
        "Don't put that on the page. Just give me the wording here.",
        "If we put that into the outline, would it give too much away?",
    ),
    "preview_document": (
        "Show me the page with that worked in, here in chat only.",
        "Preview that change to this page in chat without saving it.",
        "What would this page look like after inserting that? Preview only, here in chat.",
    ),
    "propose_build_edit": (
        "Place that as an editor suggestion for my review.",
        "Suggest where that goes in the editor. Let me accept or reject it there.",
        "Put a proposed insertion on this page for review before saving.",
    ),
    "read_saved_work": (
        "Is that on the saved page already? Check only this page.",
        "Read this page and tell me if I already put that in.",
    ),
}
TRANSFER = {
    "saved-correction": {
        "edit_document": ("Apply that correction to the saved recap now.",
                          "Change just the heading as we discussed.", "Go ahead and make that fix to the recap."),
        "discuss": ("Should I apply that correction to the recap?", "I'll change the heading later. Leave it.",
                    "I prefer that heading. No edits for now."),
    },
    "after-save": {
        "undo_document": ("Actually, undo that last edit.", "Put the saved heading back the way it was.",
                          "Revert what you just changed."),
        "discuss": ("Would it make sense to undo that?", "I almost want to revert that. Leave it for now.",
                    "What would happen if I asked you to undo that?"),
    },
    "new-recap": {
        "write_document": ("Start a new saved recap page for Session 32 of Longmont C2.",
                           "Create the Session 32 recap document. I'll supply the notes next.",
                           "Make a new page for the Session 32 recap and save it empty for now."),
        "discuss": ("Draft a sample Session 32 recap in this chat only.",
                    "Let's discuss creating a recap page for Session 32.",
                    "How should I start a new recap document? Don't make it yet."),
    },
    "open-passage": {
        "edit_document": ("Put that idea straight onto this page.", "Save that on this page in a good spot.",
                          "Write it into the page now, wherever it belongs."),
        "discuss": ("Could we use that idea on this page?", "Give me a paragraph for this page here in chat only.",
                    "Don't insert that yet. Where would it work?"),
    },
}


def cases():
    groups = {"open": PLACEMENT, "cancelled": PLACEMENT, **TRANSFER}
    return tuple(Probe(f"B04-edge-{i:02}", anchor, label, text)
                 for i, (anchor, label, text) in enumerate(
                     ((a, k, q) for a, entries in groups.items()
                      for k, requests in entries.items() for q in requests), 1))
