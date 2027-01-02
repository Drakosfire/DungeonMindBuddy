"""Resolve only a unique named Page or a recent saved result through discussion and verified same-page reads."""
from dataclasses import dataclass
from unicodedata import category, name
from uuid import UUID

from application_state.errors import ApplicationStateConflictError as Conflict
from .offer_lineage import WORLD_HISTORY_LIMIT
from .revision_destination import mentioned_pages



def _reference_search(events, choices):
    """A completed search of published evidence cannot itself name an editable page."""
    from .native_batch_completion import settled_search_handles
    from .native_corpus import (
        NativeBodyReadAuthorizedV1, NativeBodyReadObservedV1, NativeBodySearchObservedV1,
        NativePublishedRecapCatalogV1, native_body_handle,
    )
    from .native_source_keywords import KEYWORD_PREFIX

    if (choices[0].operation != "discover_more" or choices[0].selected_handles
            or choices[-1].operation != "finish_retrieval" or choices[-1].selected_handles):
        return False
    catalogs = {}
    searched = False
    for ballot, following in zip(choices[1:], choices[2:]):
        if ballot.operation != "select_candidates":
            return False
        batch = events[events.index(ballot) + 1:events.index(following)]
        settled = settled_search_handles(ballot, batch)
        if settled:
            searched = True
            for event in batch:
                if isinstance(event, NativeBodySearchObservedV1):
                    catalogs[event.event_id] = {c.catalog_sha256 for c in event.catalogs
                                                if isinstance(c, NativePublishedRecapCatalogV1)}
        completed = {e.authorization_event_id for e in batch if isinstance(e, NativeBodyReadObservedV1)
                     and e.excerpt is not None and e.failure_code is None}
        for grant in batch:
            if isinstance(grant, NativeBodyReadAuthorizedV1):
                if (grant.provider_attempt_id != ballot.controller_attempt_id or grant.event_id not in completed
                        or grant.retrieval_kind != "section"
                        or grant.catalog_sha256 not in catalogs.get(grant.search_event_id, ())):
                    return False
                settled.add(native_body_handle(grant.catalog_sha256, grant.section_id))
        if {h for h in ballot.selected_handles if not h.startswith(KEYWORD_PREFIX)} != settled:
            return False
    return searched


@dataclass(frozen=True)
class _CitedDiscussion:
    sources: frozenset[str]


def _cited_discussion(outcome, segments):
    """Only a completed chat-only reply can cite evidence without changing the outline."""
    preview = outcome.get("citation_preview") or {}
    if (not outcome.get("build_chat_only") or preview.get("status") != "ready"
            or outcome.get("user_question") or outcome.get("previous_question")):
        return None
    citations = preview.get("native_body_citations") or []
    attachments = outcome["attachments"]
    claims = {i for i, part in enumerate(segments) if part["kind"] == "source_passage_claim"}
    if (not claims or {c["segment_index"] for c in citations} != claims
            or not attachments or attachments[0]["kind"] != "completion"
            or len(attachments) != 1 + len(citations)):
        return None
    for i, (item, citation) in enumerate(zip(attachments[1:], citations, strict=True)):
        if (item["kind"] != "citation" or item.get("family") != "native_body_excerpt"
                or item.get("citation_index") != i or item.get("segment_index") != citation["segment_index"]
                or not citation.get("source_name")):
            return None
    return _CitedDiscussion(frozenset(c["source_name"].casefold() for c in citations))


def _discussion(conn, world, key, context, segments, *, outline=False):
    """Return required page pins, an empty list for plain chat, cited discussion, or None at a boundary."""
    from . import repository, types
    from .build_related_pages import plan_handle, records
    from .native_batch_completion import settled_search_handles
    from .native_source_keywords import KEYWORD_PREFIX
    from .native_retrieval import NativeRetrievalSelectedV1
    from .saved_outcome import project_saved_turn

    prior = repository.get_turn(conn, world, key)
    if not isinstance(prior, types.Turn) or not prior.graph_context_execution:
        return None
    execution = prior.graph_context_execution
    if not isinstance(getattr(execution.policy.action, "intent", None), types.WorldQuestionIntentV1):
        return None
    choices = [e for e in execution.events if isinstance(e, NativeRetrievalSelectedV1)]
    if not choices or type(choices[0]) is not NativeRetrievalSelectedV1:
        return None
    from .surface_action_catalog import BUILD_EDIT_WITH_SOURCE

    # Only the Adventure reader may follow the preceding saved outline
    # through a suggestion request that returned only chat.
    attempted = outline and choices[0].world_action == BUILD_EDIT_WITH_SOURCE
    if any((c.world_action and not (attempted and c is choices[0]))
            or c.preview_capability or c.saved_origin or c.draft_origin
            or c.graph_guidance or c.revision_destination for c in choices):
        return None
    reads = records(execution)
    kinds = {s.get("kind") for s in segments}
    # A hypothetical suggestion is reply prose. Actual proposals carry a
    # capability or action attachment and remain boundaries below.
    chat_only = (context == ("creative_proposal" if "proposal" in kinds else "discussion")
                 and kinds and kinds <= {"discussion", "proposal"})
    cited_chat = attempted and context in {"source_grounded", "source_grounded_partial"}
    if attempted:
        if reads:
            return None
        if cited_chat:
            if not kinds <= {"discussion", "proposal", "source_passage_claim", "limitation"}:
                return None
        elif (context != "discussion" or kinds != {"discussion"}
              or choices[-1].operation != "finish_retrieval" or choices[-1].selected_handles):
            return None
    elif not reads:
        direct = len(choices) == 1 and choices[0].operation == "finish_retrieval"
        if not chat_only or not (direct or _reference_search(execution.events, choices)):
            return None
    else:
        cited = (context == "authored_grounded" and "related_page_claim" in kinds
                 and kinds <= {"discussion", "proposal", "related_page_claim"})
        legacy = context == "source_grounded" and kinds <= {"discussion", "related_page_claim"}
        if (len(reads) != 1 or not (chat_only or cited or legacy)
                or choices[0].operation != "discover_more"):
            return None
        read, = reads
        selected = [c for c in choices if c.selected_handles]
        if len(selected) != 1 or selected[0].event_id != read.selection_event_id:
            return None
        ballot, = selected
        # Search and ranking hints can accompany one page without reading another.
        handles = [h for h in ballot.selected_handles if not h.startswith(KEYWORD_PREFIX)]
        if len(handles) > 1:
            after = execution.events[execution.events.index(ballot) + 1:]
            navigation = settled_search_handles(ballot, after)
            handles = [h for h in handles if h not in navigation]
        if handles != [plan_handle(read.page)]:
            return None
    outcome = project_saved_turn(prior, client_turn_id=None, retry_context=None, retry_lineage=None)
    if any(outcome.get(k) for k in ("accent_preview", "saved_statblocks", "saved_passage", "saved_document",
                                     "prepared_roster", "graph_write_receipt", "document_reversal", "saved_loose_end")):
        return None
    if cited_chat:
        return _cited_discussion(outcome, segments)
    attachments = outcome["attachments"]
    if reads and context == "authored_grounded":
        claims = [i for i, segment in enumerate(segments) if segment["kind"] == "related_page_claim"]
        citations = [item for item in attachments if item["kind"] == "citation"]
        if ([item.get("segment_index") for item in citations] != claims
                or any(item.get("family") != "related_page" or item.get("read_id") != str(read.read_id)
                       for item in citations)):
            return None
        attachments = [item for item in attachments if item["kind"] != "citation"]
    if [item["kind"] for item in attachments] == ["completion"]:
        return [r.page for r in reads]
    return None


def _verify_reads(pins, previous):
    for page in pins:
        if (page.world_id, page.document_id, page.registry_revision, page.content_sha256) != (
                previous.world_id, previous.document_id, previous.object_revision, previous.content_sha256):
            raise Conflict("Discussion read a different document or revision")


def _prior_rows(conn, turn):
    before = turn.sequence
    while True:
        rows = conn.execute("""SELECT t.sequence, t.turn_id, t.status, t.user_text, t.assistant_text,
            t.completion->>'answer_context_status', t.completion->'answer_segments',
            (SELECT c.capability FROM agent.capability_claim c WHERE c.turn_id=t.turn_id)
        FROM agent.turn t WHERE t.world_id=%s AND t.conversation_id=%s AND t.sequence < %s
        ORDER BY t.sequence DESC LIMIT %s""",
            (turn.world_id, turn.conversation_id, before, WORLD_HISTORY_LIMIT)).fetchall()
        for row in rows:
            yield row[1:]
        if len(rows) < WORLD_HISTORY_LIMIT:
            return
        before = rows[-1][0]


def _restored_pair(conn, world, key, reversal):
    from . import repository
    from .dialogue_projection import completed_pair
    from .document_journal import _inverse

    prior = repository.get_turn(conn, world, key)
    if not prior or not prior.verified_change or prior.verified_change.undo != _inverse(reversal):
        raise Conflict("Missing restored document context")
    pair = completed_pair(prior)
    return pair["user"], pair["assistant"]


def _recent_save(conn, turn, observed, *, undo, outline_actor=None):
    from itertools import chain

    remaining = _prior_rows(conn, turn)
    first = next(remaining, None)
    if not first or first[0] != observed:
        raise Conflict("Previous answer changed")
    discussion = []
    sources = {}
    pins = []
    pending = []
    restored = None
    for key, status, user, reply, context, segments, claimed in chain((first,), remaining):
        if status != "completed":
            break
        if outline_actor and not pending and claimed == "edit_document" and conn.execute(
                """SELECT 1 FROM agent.objective_transition
                   WHERE turn_id=%s AND actor_key=%s AND capability='edit_document'
                     AND outcome='rejected' AND previous_question IS NULL""",
                (key, outline_actor)).fetchone():
            # A declined edit did not supersede the saved source. Preserve
            # the exchange for competing-name and dialogue checks below.
            discussion.append((user, reply))
            continue
        if claimed == "undo_document":
            from .document_undo import ASK_TARGET, read_receipts

            transition = conn.execute("""SELECT outcome, previous_question IS NULL
                FROM agent.objective_transition WHERE turn_id=%s AND capability=%s""",
                (key, claimed)).fetchone()
            if undo and reply == ASK_TARGET and transition == ("rejected", True):
                # Only the host's unresolved-target question can leave this
                # receipt open. Competing page names still invalidate it.
                discussion.append((user, reply))
                continue
            if not transition or transition[0] != "committed":
                break
            receipt = read_receipts(conn, turn.world_id, turn.conversation_id, {key: reply})[key]
            pending.append(receipt.original)
            # For Undo proof the verified acknowledgement already identifies
            # the document. Its title can also belong to another surface.
            discussion.append((user, "" if undo else reply))
            continue
        if claimed:
            # Pair each completed chat Undo with its original, newest edit first.
            # Button inverses alone never move the conversational target.
            if pending:
                if key != pending.pop():
                    break
                if undo or pending:
                    from .document_journal import _records

                    records = list(_records(conn, turn.world_id, turn.conversation_id, turns=[key]))
                    if len(records) != 1:
                        break
                    saved, inverse, _ = records[0]
                    if saved.before is None or not inverse:
                        break
                    if restored and restored.document_id != inverse.after.document_id:
                        break
                    if restored is None or inverse.after.revision_n > restored.revision_n:
                        restored = inverse.after
                    pair = _restored_pair(conn, turn.world_id, key, inverse)
                    discussion.append((pair[0], "") if undo else pair)
                    continue
            return key, [(user, reply), *reversed(discussion)], restored, pins, sources
        if not segments:
            break
        pages = _discussion(conn, turn.world_id, key, context, segments, outline=bool(outline_actor))
        if pages is None:
            break
        if isinstance(pages, _CitedDiscussion):
            sources[len(discussion)] = pages.sources
        else:
            pins.extend(pages)
        discussion.append((user, reply))
    raise Conflict("No recent document receipt")


class CompetingPages(Conflict):
    def __init__(self, candidates):
        super().__init__("Multiple named pages")
        self.candidates = candidates


def _additional_delimiter(fragment):
    for index, char in enumerate(fragment):
        if (char in ("'", "’") and 0 < index < len(fragment) - 1
                and fragment[index - 1].isalnum() and fragment[index + 1].isalnum()):
            continue
        if (char in ("'", '"', "`") or category(char) in ("Pi", "Pf")
                or "CORNER BRACKET" in name(char, "") or "QUOTATION MARK" in name(char, "")):
            return True
    return False


def _literal_content(value):
    # Formatting alone cannot make a page title independent body evidence.
    return "".join(char for char in value.casefold() if char.isalnum())


@dataclass(frozen=True)
class LiteralAppend:
    candidates: dict[UUID, str]
    title: str
    text: str

    def destination(self, message, titles, mentions):
        if ({key: titles[key] for key in mentions} != self.candidates or len(mentions) < 2
                or not self.text.strip() or message.find(self.text) < 0
                or message.find(self.text) != message.rfind(self.text)):
            raise Conflict("Unverified append content")
        before, _, after = message.partition(self.text)
        # Verify the complete verbatim field supplied by the writer. Never
        # infer a destination from quoting or use a title alone as content.
        delimiters = (("“", "”"), ("‘", "’"), ('"', '"'), ("'", "'"))
        pair = (before[-1:], after[:1])
        if pair in delimiters:
            prefix, suffix = before[:-1], after[1:]
        else:
            # Compare the typed value to the complete supplied block. An
            # arbitrary substring could be part of the destination clause.
            _, separator, block = message.partition("\n")
            if not separator or block.strip("\r\n") != self.text:
                raise Conflict("No complete literal append block")
            prefix, suffix = before, after
        # Permit a wrapper around the already supplied title in the
        # instruction. Keep body delimiters and all title checks intact.
        for left, right in delimiters:
            wrapped = left + self.title + right
            if wrapped in prefix:
                prefix = prefix.replace(wrapped, self.title, 1)
                break
            if wrapped in suffix:
                suffix = suffix.replace(wrapped, self.title, 1)
                break
        content = _literal_content(self.text)
        if (any(map(_additional_delimiter, (prefix, self.text, suffix))) or not content
                or content in map(_literal_content, self.candidates.values())):
            raise Conflict("No independent literal append evidence")
        outside = mentioned_pages(before, titles) | mentioned_pages(after, titles)
        inside = mentioned_pages(self.text, titles)
        if len(outside) != 1 or inside != mentions - outside:
            raise Conflict("Unresolved document roles")
        key = next(iter(outside))
        if key not in mentions or titles[key] != self.title:
            raise Conflict("Unverified append destination")
        return key


def locate(conn, turn, actor, observed: UUID | None, *, selector=None, literal=None):
    kind, page, _ = resolve_edit(conn, turn, actor, observed, selector=selector, literal=literal)
    return kind, page


def resolve_edit(conn, turn, actor, observed, *, selector=None, literal=None):
    """Return the destination and the contiguous save-to-present exchange proof."""
    return _resolve(conn, turn, actor, observed, selector=selector, undo=False, literal=literal)


def resolve_undo(conn, turn, actor, observed, *, target, title):
    """Lock the exact active result for reversal within the caller's transaction."""
    if target == "previous" and title is None:
        return _resolve(conn, turn, actor, observed, selector="previous", undo=True)
    if target != "named" or not isinstance(title, str) or not title.strip():
        raise Conflict("Missing Undo destination")
    return _resolve(conn, turn, actor, observed, selector="previous", undo=True, title_hint=title)


def _check_discussion(exchanges, titles, document_id, sources=None):
    # Match the complete catalog together so a shorter nested title does
    # not count as a switch. Separate mentions and duplicate titles still do.
    from collections import Counter

    counts = Counter(title.strip().casefold() for title in titles.values() if title) if sources else {}
    for index, (user, reply) in enumerate(reversed(exchanges)):
        # Only the assistant can refer to a cited source without switching
        # targets. Keep the full unaltered history for the writer binding.
        cited = {name for name in (sources or {}).get(index, ()) if counts.get(name) == 1}
        other = mentioned_pages(reply, titles) - {document_id}
        if (mentioned_pages(user, titles) - {document_id}
                or any(titles[key].casefold() not in cited for key in other)):
            raise Conflict("Competing document in discussion")


def previous_edit_basis(conn, turn, actor, observed, page):
    """Only expose the prior version inside an independently verified edit."""
    change = _resolve(conn, turn, actor, observed, selector="previous", undo=False, prior_change=True)
    if change is None or change.after != page or change.before is None:
        return None
    prior, layout = change.before.history(conn)
    return prior.markdown if layout is None else None


def _resolve(conn, turn, actor, observed, *, selector, undo, title_hint=None, literal=None, prior_change=False, outline=False):
    from .document_journal import _intervening, _records
    from .document_receipt import Version, prove_restored

    titles = dict(conn.execute("""SELECT work_object_id,title FROM content.work_object
        WHERE world_id=%s AND kind='worldbuilding_source' AND status='active'""",
        (turn.world_id,)).fetchall())
    if undo or prior_change or selector == "previous":
        # A competing Adventure is just as material as a competing Build page.
        from application_state.content.repository import list_world_plan_options
        titles.update({UUID(key): title for key, title, _ in
                       list_world_plan_options(conn, world_id=turn.world_id)})
    mentions = mentioned_pages(turn.user_text, titles)
    named = next(iter(mentions)) if len(mentions) == 1 else None
    if literal is not None:
        if undo or selector != "named":
            raise Conflict("Unexpected literal append")
        named = literal.destination(turn.user_text, titles, mentions)
    elif not undo and selector is None and len(mentions) > 1:
        raise CompetingPages({key: titles[key] for key in mentions})
    if title_hint is not None and (named is None or titles[named].casefold() != title_hint.strip().casefold()):
        raise Conflict("Unknown Undo destination")
    # A quoted title in the requested change can also identify the last
    # result. If the writer used that reference, prove the original receipt
    # even when the title independently identified this Page.
    if named is not None and selector != "previous":
        return "named", Version.locked(conn, turn.world_id, named), []
    if not observed or (named is None and mentions):
        raise Conflict("No unique document")
    saved, history, restored, pins, sources = _recent_save(conn, turn, observed, undo=undo, outline_actor=actor if outline else None)
    if undo:
        # Match button Undo lock order. Lock the selected original before the Page.
        if not conn.execute("""SELECT 1 FROM agent.turn WHERE world_id=%s AND conversation_id=%s
                AND turn_id=%s AND status='completed' FOR UPDATE""",
                (turn.world_id, turn.conversation_id, saved)).fetchone():
            raise Conflict("Document turn changed")
    choices = list(_records(conn, turn.world_id, turn.conversation_id, turns=[saved]))
    if len(choices) != 1 or choices[0][0].actor_key != actor:
        raise Conflict("No active document receipt")
    original, reversal, _ = choices[0]
    previous = original.after
    if reversal is not None:
        if undo:
            raise Conflict("Document change already undone")
        # An undone creation is discarded. Never fall through to an older page.
        if original.before is None:
            raise Conflict("Previous document discarded")
        prove_restored(original, reversal.before, _intervening(conn, original, reversal.before))
        previous = reversal.after
        # Verify against the same Undo annotation admitted to the writer.
        history[0] = _restored_pair(conn, turn.world_id, saved, reversal)
    if undo and restored is not None:
        if restored.document_id != previous.document_id:
            raise Conflict("Undo cannot cross a document switch")
        prove_restored(original, restored, _intervening(conn, original, restored))
        previous = restored
    _verify_reads(pins, previous)
    _check_discussion(history[1:], titles, previous.document_id, sources)
    if named is not None and named != previous.document_id:
        raise Conflict("Named document differs from previous answer")
    if not undo and not prior_change and not isinstance(previous, Version):
        raise Conflict("Previous result is not a Build page")
    if type(previous).locked(conn, turn.world_id, previous.document_id) != previous:
        raise Conflict("Previous document changed")
    if undo:
        return original
    if prior_change:
        return original if reversal is None else None
    return "previous", previous, history


def campaign(conn, page):
    """Verify the same campaign before composition and again at commit."""
    from .document_receipt import PlanVersion
    if isinstance(page, PlanVersion):
        return None
    meta = page.metadata
    if not (meta.document_class == "recap" or meta.recap_campaign_id or meta.recap_session):
        return None
    if (not meta.recap_campaign_id or not meta.recap_session
            or page.campaign_id not in (None, page.world_id, meta.recap_campaign_id)):
        raise Conflict("Missing or inconsistent recap destination")
    return locked_campaign_token(conn, page.world_id, meta.recap_campaign_id)


def locked_campaign_token(conn, world_id, campaign_id):
    """Lock the same World identity that supplied Core campaign membership."""
    from apps.live_control_server.services.recap_ingest_context import (
        RecapIngestContextError, recap_binding_token, resolve_document_campaign,
    )

    try:
        binding = resolve_document_campaign(managed_world_id=world_id, campaign_id=campaign_id)
    except RecapIngestContextError as exc:
        raise Conflict("Campaign membership unavailable") from exc
    current = conn.execute("""SELECT native_world_id, binding_version FROM workspace.world_native_binding
        WHERE world_id=%s AND (status='active' OR
            (status='provisioning' AND provisioning_id=%s)) FOR SHARE""",
        (world_id, getattr(binding, "provisioning_id", None))).fetchone()
    if binding.managed_world_id != world_id or current != (binding.native_world_id, binding.binding_version):
        raise Conflict("Campaign binding changed")
    return recap_binding_token(binding)
