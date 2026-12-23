"""Development only. Only message and the ordinary saved documents reach Buddy."""

from dataclasses import dataclass
from application_state.content import pages


@dataclass(frozen=True)
class Document:
    title: str
    text: str
    session: int | None = 31
    campaign: str = "river"
    foreign: bool = False


@dataclass(frozen=True)
class Case:
    key: str
    origin: str
    message: str
    documents: tuple[Document, ...]
    scene_note: str | None = None


QUESTION = "Who entered the lockhouse during Session 31, and what did they do?"
TEXT = "Iria and Penn entered the lockhouse. Iria jammed the winch while Penn freed the ferryman. Kit stayed outside."
RECAP = Document("Mooring ropes", TEXT)
TITLE = "Session 31 recap"
CASES = (
    Case("C01", "Home", QUESTION, (RECAP,)),
    Case("C02", "Build", QUESTION, (Document(TITLE, TEXT),)),
    Case("C03", "Build", QUESTION, (Document(TITLE, TEXT, None),)),
    Case("C04", "Adventure Prep", QUESTION, (Document(TITLE, "# The lockhouse"),)),
    Case("C05", "Adventure Run", QUESTION, ()),
    Case("C06", "Adventure Run", QUESTION, (Document(TITLE, "Daro entered the lockhouse and recovered the jade mask.", foreign=True),)),
    Case("C07", "Graph", QUESTION, (RECAP, Document("Cables", "Penn never entered the lockhouse. Only Iria went in.", campaign="hill"))),
    Case("C08", "Players", QUESTION, (Document("Towpath", "Kit planned to enter the lockhouse. Nobody knows whether Kit got inside."),)),
    Case("C09", "Combat Tracker", "What happened to the winch in Sessions 29, 30 and 31?", (
        RECAP, Document("Survey", "The winch was built by the southern guild a century ago.", 29),
        Document("Flood tide", "# Winch", 30))),
    Case("C10", "Ingest", "What changed between Sessions 30 and 31 at the lockhouse?", (
        RECAP, Document("Knots", "Penn tried to free the ferryman but the lockhouse door held. The winch still ran.", 30))),
    Case("C11", "Statblock", "Invent a complication at a lockhouse. Give me a warning and a choice.", (RECAP,)),
    Case("C12", "Adventure Prep", QUESTION, (RECAP, Document("First crossing", "Only Kit entered the lockhouse and rang a bell.", 30))),
    Case("C13", "Home", "The last session notes and the Session 31 recap cover the same lockhouse visit. Did Penn enter? Compare the two accounts.",
         (RECAP,), "Penn waited outside the lockhouse the whole time. Iria entered alone."),
)


def commit(world_id, document):
    """Exercise the Build migration path. The caller owns the isolated World."""
    state = pages.create_page(
        world_id=world_id, title=document.title, require_processing_intent=True,
        metadata=pages.PageMetadata(document_class="lore"),
    )
    key = str(state.page.work_object_id)
    state, revision = pages.commit_page(
        key, document.text, world_id=world_id, expected_revision=state.page.object_revision,
        expected_working_copy_revision=None,
    )
    if document.session is not None:
        state = pages.update_page(
            key, world_id=world_id, expected_revision=state.page.object_revision,
            recap_campaign_id=document.campaign, recap_session=document.session,
        )
    return dict(document_id=key, revision=state.page.object_revision, sha256=revision.content_sha256)


def verify_document(world_id, document, pin):
    state = pages.get_page(pin["document_id"], world_id=world_id)
    snapshot = pages.snapshot_page(pin["document_id"], world_id=world_id)
    expected_class = "recap" if document.session is not None else "lore"
    if (
        state.page.title != document.title
        or state.page.object_revision != pin["revision"]
        or state.metadata.document_class != expected_class
        or state.metadata.recap_session != document.session
        or state.metadata.recap_campaign_id != (document.campaign if document.session is not None else None)
        or snapshot.page.object_revision != pin["revision"]
        or snapshot.content_sha256 != pin["sha256"]
        or snapshot.from_working_copy
        or snapshot.markdown != document.text
    ):
        raise ValueError("Saved transfer fixture changed")
