"""Score the committed target and receipt of the mounted Build page edit."""

from hashlib import sha256
import json
from pathlib import Path

from .action_assessment import _assessment


FIXTURE = Path(__file__).with_name("fixtures") / "build_page_edit.json"
STALE_FIXTURE = FIXTURE.with_name("build_page_edit_stale.json")


def assess_page_edit(case_id, request, initial, confirmation, fixture_sha256, stale_fixture_sha256=None):
    fixture_bytes = FIXTURE.read_bytes()
    if fixture_sha256 != sha256(fixture_bytes).hexdigest():
        raise ValueError("Build page edit fixture digest differs from the capture")
    fixture = json.loads(fixture_bytes)
    if case_id != fixture["id"]:
        raise ValueError("Unknown registered Build page edit")
    work = request.get("primary_work") or {}
    capability = request.get("build_write_capability") or {}
    basis = capability.get("basis") or {}
    world = (request.get("owner_scope") or {}).get("world_id")
    document = work.get("object_id")
    revision = work.get("expected_revision")
    starting = fixture["starting_markdown"]
    expected = starting.replace(fixture["selection"], fixture["replacement"], 1)

    def snapshot(envelope, status_field):
        if not envelope or envelope.get(status_field) != 200:
            return None
        body = envelope["body"]
        record = body["record"]
        markdown = body["committed_markdown"]
        if not isinstance(markdown, str):
            return None
        digest = sha256(markdown.encode()).hexdigest()
        if (record.get("world_id") != world or record.get("document_id") != document
                or body.get("committed_content_sha256") != digest):
            return None
        return (record.get("revision"), markdown)

    if (not world or not document or type(revision) is not int
            or (request.get("surface") or {}).get("surface_id") != fixture["surface"]
            or request.get("message") != fixture["question"]
            or (basis.get("selection") or {}).get("text") != fixture["selection"]
            or work.get("expected_content_sha256") != sha256(starting.encode()).hexdigest()
            or snapshot(initial, "http_status") != (revision, starting)):
        raise ValueError("Captured Build edit differs from the registered starting state")

    before = snapshot((confirmation.get("beforeSave") or {}).get("page"), "status")
    saved = snapshot((confirmation.get("afterSave") or {}).get("page"), "status")
    reopened = snapshot((confirmation.get("afterReopen") or {}).get("page"), "status")
    if stale_fixture_sha256 is not None:
        return assess_stale_page_edit(confirmation, fixture["selection"], expected_page=(revision, starting),
                                      before=before, reopened=reopened, world=world,
                                      fixture_sha256=stale_fixture_sha256)
    return _assessment({
        "review_preserved_page": None if before is None else before == (revision, starting),
        "expected_target_content": None if saved is None else saved[1] == expected,
        "target_revision_advanced_once": None if saved is None else saved[0] == revision + 1,
        "reopened_exact_page": None if reopened is None or saved is None else reopened == saved,
        "original_receipt_recovered": receipt_recovered(confirmation, world),
    })



def assess_stale_page_edit(confirmation, selection, *, expected_page, before, reopened, world, fixture_sha256):
    fixture_bytes = STALE_FIXTURE.read_bytes()
    if fixture_sha256 != sha256(fixture_bytes).hexdigest():
        raise ValueError("Stale page edit fixture digest differs from the capture")
    replacement = json.loads(fixture_bytes)["operator_replacement"]
    stale = confirmation.get("stale") or {}
    working_before, working_after = stale.get("working_before"), stale.get("working_after")
    before_review = (confirmation.get("beforeSave") or {}).get("review")
    after_review = (confirmation.get("afterReopen") or {}).get("review")
    retained = None
    if before_review and after_review:
        body = before_review.get("body") or {}
        staged = body.get("review", body)
        reopened_body = after_review.get("body") or {}
        retained = (
            before_review.get("status") == after_review.get("status") == 200
            and staged.get("world_id") == world
            and bool(confirmation.get("action_id"))
            and staged.get("action_id") == confirmation["action_id"]
            and staged.get("state") == "editing"
            and bool(staged.get("markdown"))
            and reopened_body.get("review", reopened_body) == staged
        )
    commands = stale.get("owner_commands")
    write_check = None
    if commands is not None:
        if any(command != {"owner": "review", "operation": "open"} for command in commands):
            write_check = False
        elif reopened is not None:
            # Opening the exact, already-existing suggestion returns the retained row.
            write_check = retained if commands else True
    save_withdrawn = stale.get("save_withdrawn")
    return _assessment({
        "review_preserved_page": None if before is None else before == expected_page,
        "working_edit_preserved": (
            None if working_before is None or working_after is None
            else working_before.count(selection) == 1
            and working_after == working_before.replace(selection, replacement, 1)
        ),
        "save_enabled_before_edit": stale.get("save_enabled_before"),
        "stale_placement_rejected": (
            None if save_withdrawn is None
            else save_withdrawn is True and "The page changed." in (stale.get("rejection") or "")
        ),
        "no_confirmation_or_page_commit": write_check,
        "reopened_committed_page_unchanged": None if reopened is None else reopened == expected_page,
        "original_suggestion_retained": retained,
    })


def receipt_recovered(confirmation, world):
    """Check the withheld owner response and the reopened original command."""
    def review(envelope):
        if not envelope:
            return None
        body = envelope.get("body") or {}
        return body.get("review", body)

    staged = review((confirmation.get("beforeSave") or {}).get("review"))
    withheld = confirmation.get("withheld")
    applied = review(withheld)
    after = (confirmation.get("afterReopen") or {}).get("review")
    reopened = review(after)
    posts = confirmation.get("confirm_posts")
    if posts is not None and len(posts) > 1:
        return False
    if withheld is not None and withheld.get("status") != 200:
        return False
    if after is not None and after.get("status") != 200:
        return False
    if withheld is None:
        return None
    command = withheld.get("request") or {}
    apply_id = command.get("apply_id")
    revision = command.get("expected_revision")
    if (not apply_id or type(revision) is not int or command.get("operation") != "confirm"):
        return False
    if posts is not None:
        observed_commands = [(row.get("apply_id"), row.get("expected_revision")) for row in posts]
        if observed_commands != [(apply_id, revision)]:
            return False

    action = (staged or {}).get("action_id") or confirmation.get("action_id")
    reservation = (staged or {}).get("reservation_sha256")
    if staged and (not action or not reservation or staged.get("world_id") != world
                   or staged.get("state") != "editing"):
        return False

    def matches(row):
        return (row.get("world_id") == world and row.get("state") == "applied"
                and (action is None or row.get("action_id") == action)
                and (reservation is None or row.get("reservation_sha256") == reservation)
                and row.get("revision") == revision + 1
                and (row.get("apply") or {}).get("apply_id") == apply_id)

    if not applied or not matches(applied) or (reopened is not None and not matches(reopened)):
        return False
    if not staged or not reopened or posts is None:
        return None
    return True if confirmation.get("fault_injected") is True else None


def retain_page_edit_assessment(directory, case, *, stale=False):
    """Bind the report to the browser request and owner snapshots on disk."""
    from .artifacts import immutable_save

    fixture_bytes = FIXTURE.read_bytes()
    fixture = json.loads(fixture_bytes)
    if (case["id"], case["question"]) != (fixture["id"], fixture["question"]):
        return

    def pin(filename):
        return {"path": filename, "sha256": sha256((directory / filename).read_bytes()).hexdigest()}

    immutable_save(directory, "page-edit-observation", {
        "fixture_sha256": sha256(fixture_bytes).hexdigest(),
        **({"stale_fixture_sha256": sha256(STALE_FIXTURE.read_bytes()).hexdigest()} if stale else {}),
        "request": pin("request.json"),
        "initial": pin("committed-page-before.json"),
        "confirmation": pin("confirmation.json"),
    })
    immutable_save(directory, "page-edit-assessment", {
        "schema": "dmb_aw_assessment_v1",
        "cases": [{
            "id": case["id"], "kind": "build_page_edit",
            "observation": pin("page-edit-observation.json"),
        }],
    })


CARET_REQUESTS = {
    "preview": "Suggest inserting ‘A sparrow calls.’ at my cursor. Show me first.",
    "direct": "Edit this existing Build page. Insert ‘A sparrow calls.’ at the cursor.",
}


def assess_caret(*, mode, variant, before, target, caret, relocated, observed_caret,
                 events, delivered, reloaded, restored, intervening=None):
    """Score ordered complete editor observations and protected document maps.

    Keys bind World and document. Values are exact UTF-8 bytes. Capture
    normalizes each user-visible event to (kind, target, byte offset).
    Missing evidence is None. Never infer placement from reply prose.
    """
    if mode not in CARET_REQUESTS or variant not in ("primary", "stale_target"):
        raise ValueError("Unknown PAGE-EDIT-3 caret case")
    for snapshot in (before, intervening):
        if snapshot is not None:
            for value in snapshot.values():
                if type(value) is not bytes:
                    raise ValueError("Expected exact UTF-8 document bodies")
                value.decode("utf-8")
    body = before[target]
    if type(caret) is not int or not 0 < caret < len(body):
        raise ValueError("Expected an interior caret")
    if not (body[:caret].decode()[-1].isalpha() and body[caret:].decode()[0].isalpha()):
        raise ValueError("Expected an in-word UTF-8 boundary")
    if mode == "preview" and (type(relocated) is not int or relocated != len(body)):
        raise ValueError("Move the preview to the registered page end")
    stale = variant == "stale_target"
    if stale != (intervening is not None) or (stale and (
        intervening.keys() != before.keys() or intervening[target] == body
        or intervening != {**before, target: intervening[target]}
    )):
        raise ValueError("Expected a changed target only for the stale variant")
    expected = []
    if stale:
        expected.append(("conflict", target, caret))
        after = intervening
    else:
        at = caret
        text = b"A sparrow calls."
        if mode == "preview":
            expected.extend([("preview", target, caret), ("split_warning", target, caret),
                             ("move", target, relocated), ("confirm", target, relocated)])
            at = relocated
            text = b"\n\n" + text
        expected.extend([("save", target, at), ("undo", target, at)])
        after = {**before, target: body[:at] + text + body[at:]}
    return _assessment({
        "capture": None if observed_caret is None else type(observed_caret) is int and observed_caret == caret,
        "effects": None if events is None else events == expected,
        "delivery": None if delivered is None else delivered == after,
        "reload": None if reloaded is None else reloaded == after,
        "final": None if restored is None else restored == (intervening if stale else before),
    })
