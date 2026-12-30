"""Register all passages for one claim under the same saved-page and World authority."""

from collections.abc import Callable
from dataclasses import asdict, dataclass

from dungeonmind.contracts.vnext.native_source import MAX_NATIVE_TEXT_SPANS

from ..integrations.dungeonmind import native_world_source_admission as sources
from . import automatic_record_document as document


@dataclass(frozen=True)
class SavedPages:
    """A first write must hold every cited revision. A committed retry reads its receipt."""

    root: object
    binding: dict
    pages: tuple[sources.NativeWorldSourceAdmissionStatus, ...]
    storage_owners: tuple[str | None, ...]
    campaign: str | None
    authorize_world: Callable[[str, str], None]
    expected_sessions: tuple[int | None, ...] = ()

    def covers(self, source):
        pins = (source.selection, *(pin for pin, _ in source.companions))
        return len(pins) == len(self.pages) and all(
            (
                pin.space_id,
                pin.admission_id,
                pin.source_artifact_id,
                pin.source_revision_id,
                pin.body_sha256,
            )
            == (
                page.space_id,
                page.admission_id,
                page.source_artifact_id,
                page.source_revision_id,
                page.body_sha256,
            )
            for pin, page in zip(pins, self.pages, strict=True)
        )

    def __call__(self):
        def authorize():
            document._allowed(self.binding)
            self.authorize_world(
                self.binding["managed_world_id"], self.binding["native_world_id"]
            )

        authorize()
        snapshots = []
        if not self.pages or len(self.storage_owners) != len(self.pages):
            raise ValueError("Every saved page requires an explicit storage owner")
        sessions = set()
        for page, owner in zip(self.pages, self.storage_owners, strict=True):
            snapshot, _, _, admission, bound = sources._load_exact_snapshot(
                self.root,
                page.document_id,
                page.loaded_revision,
                page.body_sha256,
                expected_campaign_id=owner,
            )
            if (
                bound.native_world_id != self.binding["native_world_id"]
                or snapshot.record.world_id != self.binding["managed_world_id"]
                or admission != page.admission_id
            ):
                raise ValueError("Saved source admission changed")
            record = snapshot.record
            if self.expected_sessions and (
                len(self.expected_sessions) != len(self.pages)
                or record.recap_session != self.expected_sessions[len(snapshots)]
            ):
                raise ValueError("Source session differs from selected evidence")
            if owner not in (None, record.world_id, self.campaign):
                raise ValueError("Source belongs to a different campaign")
            if record.recap_session is not None or record.recap_campaign_id is not None:
                if (
                    not self.campaign
                    or record.recap_campaign_id != self.campaign
                    or type(record.recap_session) is not int
                    or record.recap_session < 1
                    or record.recap_session in sessions
                    or snapshots
                    and (
                        not sessions
                        or record.recap_session >= snapshots[0].record.recap_session
                    )
                ):
                    raise ValueError("Invalid campaign or recap order")
                sessions.add(record.recap_session)
            elif sessions:
                raise ValueError("Expected earlier recaps in the same campaign")
            snapshots.append(snapshot)
        return sources.saved_source_write_fence(
            self.root,
            snapshots[0],
            bound,
            authorize,
            companions=tuple(snapshots[1:]),
        )


def register(repo, fence: SavedPages, groups):
    context, groups = register_ordered(repo, fence, groups)
    return context, frozenset(ref for group in groups for ref in group)


def register_ordered(repo, fence: SavedPages, groups):
    """Reopen in selection order so earlier and current evidence cannot trade roles."""
    pages = fence.pages
    if (
        not pages
        or len(pages) != len(groups)
        or not all(groups)
        or sum(map(len, groups)) > MAX_NATIVE_TEXT_SPANS
        or len({p.document_id for p in pages}) != len(pages)
        or any(
            p.space_id != fence.binding["native_world_id"]
            or p.state != "admitted"
            or p.world_id != fence.binding["managed_world_id"]
            for p in pages
        )
    ):
        raise ValueError("Invalid document support set")
    with fence():
        binding = fence.binding
        head = document.current(repo, binding)
        if head is None:
            raise ValueError("Corpus claims require record storage")
        registered = []
        for page, spans in zip(pages, groups, strict=True):
            context, refs = document.register(repo, page, spans, binding, head)
            head = document.current(repo, binding)
            if head is None or (head.revision_id, head.source_epoch) != (
                context["revision_id"],
                context["source_epoch"],
            ):
                from .automatic_markdown_commit import AutomaticPublicationPinChanged

                raise AutomaticPublicationPinChanged(
                    "Graph advanced during registration"
                )
            registered.append(refs)
        companions = []
        support = set()
        ordered = []
        for page, spans, expected in zip(pages, groups, registered, strict=True):
            pin = document._selection(page, head)
            used, missing = document._resolve(
                repo, pin, spans, allowed=lambda: document._allowed(binding)
            )
            if (
                missing
                or frozenset(used.values()) != expected
                or len(expected) != len(spans)
                or not support.isdisjoint(expected)
            ):
                raise ValueError("Registered passages differ from the selected support")
            if support:
                companions.append(
                    {"selection": asdict(pin), "evidence_ref_ids": sorted(expected)}
                )
            else:
                context["document_selection"] = asdict(pin)
            support.update(expected)
            ordered.append(tuple(used[span.client_ref] for span in spans))
        if companions:
            context["companion_documents"] = companions
        return context, tuple(ordered)
