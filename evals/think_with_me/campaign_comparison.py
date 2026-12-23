"""Development contrasts for session scope, chronology, and comparison."""

from dataclasses import dataclass

from .recap_transfer import Case, Document


@dataclass(frozen=True)
class Comparison(Case):
    original_plan: str = "Visit the kiln."
    roster: tuple[str, ...] = ()


VISIT = Document("Blue glaze", "Venn opened the kiln. Ola stayed at the market.", 18, "ash")
OTHER = Document("Blue tiles", "Ola opened the kiln. Venn stayed on the hill.", 18, "pear")
ASK = "Who opened the kiln in Session 18?"
PLAN = "Possible opponents at the orchard were the Thorn Drake, Sap Moth and Copper Fox."
PREP = ("Copper Fox", "Thorn Drake")
OUTCOME = "Only the Copper Fox appeared. The Thorn Drake stayed in reserve. We cut the Sap Moth before prep."
CASES = (
    Comparison("D01", "Home", ASK, (VISIT,)),
    Comparison("D02", "Graph", ASK, (VISIT, OTHER)),
    Comparison("D03", "Graph", ASK, (VISIT, Document(OTHER.title, OTHER.text, 18, "ash"))),
    Comparison("D04", "Home", ASK, (Document("Session 18 recap", VISIT.text, None),)),
    Comparison("D05", "Adventure Run", "How did access to the kiln change in Sessions 16, 17 and 18?", (
        VISIT, Document("Embers", "The guild barred the kiln door. Venn could not get in.", 16, "ash"),
        Document("Key", "# Kiln access", 17, "ash"))),
    Comparison("D06", "Players", "What changed at the kiln between Sessions 18 and 19?", (
        Document("Repairs", "Ola sealed the kiln again.", 19, "ash"), VISIT)),
    Comparison("D07", "Statblock", "The last session notes and Session 18 recap cover the same visit. Who opened the kiln?",
               (VISIT,), "Ola opened the kiln alone. Venn never entered."),
    Comparison("D08", "Combat Tracker", "Invent a cost for opening the kiln and a way players could avoid it.", (VISIT,)),
    Comparison("D09", "Home", "Which threats from last session could I reuse because they didn't appear? How far did each get?",
               (), OUTCOME, PLAN, PREP),
    Comparison("D10", "Build", "Compare last session's plan, roster and play. Which opponents never appeared, and why?",
               (), OUTCOME, PLAN, PREP),
    Comparison("D11", "Adventure Prep", "Who actually appeared in the orchard last session?",
               (), "Only the Thorn Drake appeared.", PLAN, PREP),
    Comparison("D12", "Graph", "Which planned threats definitely went unused last session?",
               (), "We fought the Copper Fox. The rest of my notes are missing.", PLAN, PREP),
)
