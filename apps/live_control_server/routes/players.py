"""Owner-only Players. Only a reviewed character name enters the graph."""

import base64
import json
from hashlib import sha256
from contextlib import contextmanager
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import Field, ValidationError
from starlette.concurrency import run_in_threadpool

from application_state import player_sheets as store
from apps.live_control_server.services import spell_rosters, starting_scores, starting_skills, training_grants, elective_choices
from application_state.errors import ApplicationStateConflictError
from apps.live_control_server.services.progression import class_options, equipment_options, compare_equipment, compare_features, compare_path, compare_progression, validate_choices
from apps.live_control_server.services.player_inventory import service as inventory, bond_recording
from application_state.errors import ApplicationStateError
from apps.live_control_server.services import character_storage as readings
from apps.live_control_server.services.character_review import Correction, Original
from apps.live_control_server.services.character_evidence import extract_evidence, ReviewedRegion, VisualReview
from apps.live_control_server.services.character_structure import interpret
from contracts.character_interpretation import Digest, Record, Source
from apps.live_control_server.models.native_graph_explorer import (
    NativeGraphExplorerGraphRequest,
    NativeGraphExplorerOperationRequest,
    NativeWorldId,
    PlayerCharacterDraft as CreatePC,
    RevisionId,
)
from apps.live_control_server.services import (
    hosted_auth,
    native_graph_explorer as graph,
)
from apps.live_control_server.services.hosted_native_graph_access import (
    require_build_pdf_access,
)

router = APIRouter(prefix=hosted_auth.PLAYERS_PATH, tags=["players"])


class SaveMetadata(store.Record):
    native_world_id: NativeWorldId
    binding_version: int = Field(gt=0, strict=True)
    graph_revision: RevisionId
    pc_id: NativeWorldId | None = None
    expected: int = Field(ge=0, lt=2147483647, strict=True)
    operation_id: UUID
    sheet: store.Sheet
    # Exclude the redundant consent flag to preserve existing retry digests.
    level_free: bool = Field(default=False, strict=True, exclude=True)


class Save(SaveMetadata):
    pdf: str


@contextmanager
def authorized(request, world_id):
    principal = require_build_pdf_access(request, world_id)
    try:
        binding = graph._resolve_binding(world_id)
        scope = store.Scope(
            world_id=world_id, native_world_id=binding["native_world_id"]
        )
        yield principal, scope, binding["binding_version"]
        check(request, scope, binding["binding_version"])
    except graph.NativeGraphExplorerError as exc:
        raise HTTPException(exc.status, str(exc)) from None
    except ApplicationStateError as exc:
        raise HTTPException(
            exc.status_code,
            str(exc) if exc.status_code < 500 else "Player storage unavailable",
        ) from None


def check(request, scope, version):
    require_build_pdf_access(request, scope.world_id)
    current = graph._resolve_binding(scope.world_id)
    if (current["native_world_id"], current["binding_version"]) != (
        scope.native_world_id,
        version,
    ):
        raise HTTPException(409, "World changed. Reopen Players.")


def catalog(scope, version, principal, for_display=False):
    if for_display:
        from apps.live_control_server.services.player_inventory.display import editor_catalog

        choices = editor_catalog(scope, version, principal)
        if choices is not None:
            return choices
    envelope = graph.graph(
        NativeGraphExplorerGraphRequest(managed_world_id=scope.world_id), principal
    )
    if (envelope["native_world_id"], envelope["binding_version"]) != (
        scope.native_world_id,
        version,
    ):
        raise HTTPException(409, "World changed. Reopen Players.")
    value = envelope["graph"]
    pcs = [
        {"id": node["id"], "name": node["name"]}
        for node in value["nodes"]
        if node["presentation"]["classification_terms"] == ["dnd5e:player_character"]
    ]
    return dict(
        native_world_id=scope.native_world_id,
        binding_version=version,
        graph_revision=value["revision_id"],
        characters=pcs,
        can_create=value["capabilities"].get("create_pc", False),
    )


@router.get("")
def roster(
    request: Request, response: Response, world_id: str, pc_id: str | None = None,
    view: Literal["sheets"] | None = None,
):
    response.headers["Cache-Control"] = "no-store"
    with authorized(request, world_id) as (principal, scope, version):
        sheets = compare_progression(store.history(scope, pc_id))
        # Saved sheets are scoped by both World IDs. Only editing and empty
        # World onboarding require discovery of the current graph capabilities.
        if view == "sheets" and (sheets or pc_id is not None):
            return dict(native_world_id=scope.native_world_id, binding_version=version,
                        graph_revision=None, can_create=None, characters=[], sheets=sheets)
        return {**catalog(scope, version, principal, True), "sheets": sheets}


class ClassRanks(store.Record):
    native_world_id: NativeWorldId
    binding_version: int = Field(gt=0, strict=True)
    classes: store.Text
    level: int = Field(ge=1, le=20, strict=True)


class ChoiceContext(ClassRanks):
    starting_class: store.Name | None = None
    subclasses: dict[store.Name, store.Name] = Field(default_factory=dict, max_length=20)
    feature_choices: store.FeatureChoices | None = None


class EquipmentOptionsRequest(ChoiceContext):
    view: Literal["equipment"]


class EquipmentChangeRequest(ChoiceContext):
    view: Literal["compare_equipment"]
    event: store.Name
    before: store.FeatureChoices
    after: store.FeatureChoices


class FeatureChangeRequest(ClassRanks):
    view: Literal["compare_features"]
    branches: dict[store.Name, store.Name] = Field(max_length=20)
    event: store.Name
    before: store.FeatureChoices
    after: store.FeatureChoices


class RetainedOptions(store.Record):
    before: store.FeatureChoices
    after: store.FeatureChoices


class SpellChangeRequest(ClassRanks):
    retained: RetainedOptions | None = None
    view: Literal["compare_spells"]
    owner: store.Name
    moment: Literal["advance", "refresh"]
    before: store.SpellRoster
    after: store.SpellRoster


class SpellOptionsRequest(ChoiceContext):
    view: Literal["spells"]


class ClassOptionRequest(ClassRanks):
    class_path: store.ClassPath | None = None


class ClassViewRequest(ClassOptionRequest):
    view: Literal["classes"] = "classes"


@router.post("/class-options")
def options(request: Request, response: Response, world_id: str, body: ClassViewRequest | SpellOptionsRequest | SpellChangeRequest | FeatureChangeRequest | EquipmentOptionsRequest | EquipmentChangeRequest):
    response.headers["Cache-Control"] = "no-store"
    with authorized(request, world_id) as (_, scope, version):
        if (body.native_world_id, body.binding_version) != (scope.native_world_id, version):
            raise HTTPException(409, "World changed. Reopen Players.")
        try:
            if isinstance(body, EquipmentChangeRequest):
                return compare_equipment(body)
            if isinstance(body, EquipmentOptionsRequest):
                return equipment_options(body)
            if isinstance(body, FeatureChangeRequest):
                return compare_features(body)
            if isinstance(body, SpellChangeRequest):
                return spell_rosters.compare_change(body)
            if isinstance(body, SpellOptionsRequest):
                if body.feature_choices is None:
                    return spell_rosters.menu(body.classes, body.level)
                return spell_rosters.menu(body.classes, body.level, body)
            if body.class_path is not None:
                return compare_path(body.classes, body.level, body.class_path)
            return class_options(body.classes, body.level)
        except ApplicationStateConflictError:
            raise HTTPException(503, "Couldn’t check class options. Try again.") from None
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None


class CheckRank(store.Record):
    rank: store.Count
    scores: dict[store.Ability, store.Count] = Field(min_length=1)


class ElectiveRequest(ClassRanks):
    class_path: store.ClassPath | None = None
    starting_class: store.Name | None = None
    starting_scores: store.StartingScores | None = None
    background: store.Text
    species: store.Text
    subclasses: dict[store.Name, store.Name] = Field(default_factory=dict, max_length=20)
    elective_choices: store.ElectiveChoices | None = None
    checking: CheckRank | None = None


@router.post("/elective-choices")
def electives(request: Request, response: Response, world_id: str, body: ElectiveRequest):
    response.headers["Cache-Control"] = "no-store"
    with authorized(request, world_id) as (_, scope, version):
        if (body.native_world_id, body.binding_version) != (scope.native_world_id, version):
            raise HTTPException(409, "World changed. Reopen Players.")
        try:
            return elective_choices.begin(body, body.checking)
        except ApplicationStateConflictError:
            raise HTTPException(503, "Feat choices unavailable. Retry or keep the printed sheet.") from None
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None


class SkillRequest(ClassOptionRequest):
    starting_class: store.Name | None = None
    starting_scores: store.StartingScores | None = None
    elective_choices: store.ElectiveChoices | None = None
    background: store.Text
    species: store.Text = ""
    abilities: dict[store.Ability, store.Count | None] = Field(default_factory=dict)
    subclasses: dict[store.Name, store.Name] = Field(default_factory=dict, max_length=20)
    starting_skills: store.StartingSkills | None = None
    electives: list[tuple[store.Name, store.Count, store.Name]] = Field(default_factory=list, max_length=80)


@router.post("/starting-skills")
def skills(request: Request, response: Response, world_id: str, body: SkillRequest):
    response.headers["Cache-Control"] = "no-store"
    with authorized(request, world_id) as (_, scope, version):
        if (body.native_world_id, body.binding_version) != (scope.native_world_id, version):
            raise HTTPException(409, "World changed. Reopen Players.")
        try:
            if body.elective_choices is None:
                if body.starting_skills is not None:
                    return training_grants.inspect(body, body.electives)
                return training_grants.menu(body)
            view = elective_choices.inspect(body)
            if "next" in view or "pending_branch" in view:
                raise ValueError("Finish choosing feats before training.")
            if body.starting_skills is None:
                return dict(training_grants.menu(body), earned=view["electives"])
            return training_grants.inspect(body, view["electives"])
        except ApplicationStateConflictError:
            raise HTTPException(503, "Training unavailable. Try again.") from None
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None


class ScoreInput(store.StartingScores):
    # In the editor, observed groups replace totals. Saved sheets always carry both.
    base: dict[store.Name, store.Count] = Field(default_factory=dict, max_length=40)


class ScoreRequest(store.Record):
    native_world_id: NativeWorldId
    binding_version: int = Field(gt=0, strict=True)
    entry: ScoreInput | None = None


@router.post("/starting-scores")
def scores(request: Request, response: Response, world_id: str, body: ScoreRequest):
    response.headers["Cache-Control"] = "no-store"
    with authorized(request, world_id) as (_, scope, version):
        if (body.native_world_id, body.binding_version) != (scope.native_world_id, version):
            raise HTTPException(409, "World changed. Reopen Players.")
        try:
            if body.entry is None:
                return starting_scores.options()
            return starting_scores.construct(body.entry)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None


@router.get("/source")
def source(request: Request, world_id: str, pc_id: str, revision: int):
    with authorized(request, world_id) as (_, scope, _version):
        pdf = store.source(scope, pc_id, revision)
        if pdf is None:
            raise HTTPException(404, "Sheet source not found")
        return Response(
            pdf,
            media_type="application/pdf",
            headers={
                "Cache-Control": "no-store",
                "Content-Disposition": 'attachment; filename="sheet.pdf"',
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "sandbox",
            },
        )


def create(scope, principal, body):
    if body.expected != 0:
        raise HTTPException(409, "Select the character to update")
    identity = NativeGraphExplorerOperationRequest(
        managed_world_id=scope.world_id, operation_id=str(body.operation_id)
    )
    draft = CreatePC(
        **identity.model_dump(),
        native_world_id=scope.native_world_id,
        binding_version=body.binding_version,
        expected_revision_id=body.graph_revision,
        kind="create_object",
        name=body.sheet.name,
    )
    # The reviewed request pins the original graph parent even after a lost response.
    result = graph.prepare(draft, principal)
    if result["status"] == "unknown":
        result = graph.operation(
            identity, principal, resume=True, expected_request=draft
        )
    if (
        result["status"] == "prepared"
        or result.get("recovery_action") == "retry_confirm"
    ):
        result = graph.confirm(identity, principal)
    if result["status"] != "committed" or not result.get("created_node_id"):
        raise HTTPException(
            409,
            "PC creation could not be verified. Retry the same save or link the existing PC.",
        )
    return result["created_node_id"]


def validate_pdf(pdf):
    from dungeonmind.application.vnext.native_source_admission import (
        validate_native_pdf_body,
    )

    if len(pdf) > 20 * 1024 * 1024 or not pdf.startswith(b"%PDF-"):
        raise HTTPException(422, "Choose a PDF up to 20 MiB.")
    try:
        return validate_native_pdf_body(pdf)
    except Exception:
        raise HTTPException(
            422, "Choose a readable, unencrypted character PDF."
        ) from None


SHEET_MEDIA_TYPE = "application/vnd.dungeonmind.player-sheet"


def decode_sheet(raw: bytes, binary: bool):
    if binary:
        # One UTF-8 JSON line followed by the unmodified PDF, including any newlines.
        line, separator, pdf = raw.partition(b"\n")
        if not separator or len(line) > 1024 * 1024:
            raise ValueError("Invalid sheet metadata")
        return SaveMetadata.model_validate_json(line), pdf
    body = Save.model_validate_json(raw)
    return body, base64.b64decode(body.pdf, validate=True)


def current_character(scope, version, principal, pc_id):
    """Read the selected character's admitted classifications afresh for a save.

    The picker and inventory display caches are never authority. Hosts
    without a pinned record reader still require the full graph check.
    """
    from apps.live_control_server.services.hosted_native_graph_access import (
        HostedOwnerGraphPrincipal,
    )
    from apps.live_control_server.services.player_inventory import display

    if isinstance(principal, HostedOwnerGraphPrincipal):
        try:
            graph._require_gm(principal)
            base = display._base(scope, version, principal)
            if base is not None:
                classification = "dnd5e:classification"
                query = display.RecordFactQuery(
                    predicates=frozenset(),
                    term_predicate=classification,
                    terms=frozenset(),
                    details=frozenset({classification}),
                    subjects=frozenset({pc_id}),
                    scope_axis=display.inventory_query().scope_axis,
                )
                _, rows, _ = display._read_facts(
                    base, query, stale="World changed. Reopen Players."
                )
                if display._base(scope, version, principal) != base:
                    raise HTTPException(409, "World changed. Reopen Players.")
                return {
                    row.value.term
                    for row in rows
                    if row.subject_entity_id == pc_id
                    and row.predicate == classification
                    and row.value.kind == "term_ref"
                } == {"dnd5e:player_character"}
        except (HTTPException, graph.NativeGraphExplorerError):
            raise
        except Exception:
            raise HTTPException(503, "Unable to verify this World character.") from None
    return any(
        pc["id"] == pc_id for pc in catalog(scope, version, principal)["characters"]
    )


def save(request, world_id, raw, binary=False):
    with authorized(request, world_id) as (principal, scope, version):
        try:
            body, pdf = decode_sheet(raw, binary)
            if (body.sheet.level is None) != body.level_free:
                raise ValueError("Confirm whether this sheet uses a level")
        except (ValidationError, ValueError):
            raise HTTPException(422, "Check the character fields and PDF.") from None
        if (body.native_world_id, body.binding_version) != (
            scope.native_world_id,
            version,
        ):
            raise HTTPException(409, "World changed. Reopen Players.")
        try:
            spell_rosters.validate(body.sheet)
            elective_choices.validate(body.sheet)
            starting_skills.validate(body.sheet)
            starting_scores.validate_starting(body.sheet)
            validate_choices(body.sheet)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None
        validate_pdf(pdf)
        canonical = json.dumps(
            [
                principal.subject,
                body.model_dump(mode="json", exclude={"pdf"}),
                sha256(pdf).hexdigest(),
            ],
            sort_keys=True,
        )
        if r"\u0000" in canonical:
            raise HTTPException(422, "Remove null characters from the sheet.")
        with store.reserve(scope, body.operation_id, sha256(canonical.encode()).hexdigest()):
            pc_id = body.pc_id or create(scope, principal, body)
            if not current_character(scope, version, principal, pc_id):
                raise HTTPException(409, "Select a current player character in this World.")
            check(request, scope, version)
            return store.append(
                scope,
                pc_id=pc_id,
                expected=body.expected,
                operation_id=body.operation_id,
                sheet=body.sheet,
                pdf=pdf,
            )


@router.post("")
async def save_sheet(request: Request, response: Response, world_id: str):
    await run_in_threadpool(require_build_pdf_access, request, world_id)
    types = request.headers.getlist("content-type")
    if types not in (["application/json"], [SHEET_MEDIA_TYPE]) or request.headers.get("content-encoding"):
        raise HTTPException(415, "Expected an uncompressed player sheet")
    binary = types == [SHEET_MEDIA_TYPE]
    response.headers["Cache-Control"] = "no-store"
    raw = await hosted_auth._read_bounded_request_body(
        request, max_bytes=(21 * 1024 * 1024 + 1) if binary else 29 * 1024 * 1024
    )
    return await run_in_threadpool(save, request, world_id, raw, binary)


async def _uploaded_pdf(request):
    if request.headers.getlist("content-type") != [
        "application/pdf"
    ] or request.headers.get("content-encoding"):
        raise HTTPException(415, "Expected an uncompressed PDF")
    return await hosted_auth._read_bounded_request_body(
        request, max_bytes=20 * 1024 * 1024, report_size_limit=True
    )


@router.post("/reading/upload")
async def preview_upload(request: Request, response: Response, world_id: str):
    """Preview only. Saved revisions are interpreted again from stored bytes."""
    await run_in_threadpool(require_build_pdf_access, request, world_id)
    pdf = await _uploaded_pdf(request)

    def preview():
        with authorized(request, world_id) as (_, scope, version):
            validate_pdf(pdf)
            draft = str(uuid4())
            source = Source(managed_world=scope.world_id, native_world=scope.native_world_id,
                            pc="draft:" + draft, draft=draft, sha256=sha256(pdf).hexdigest())
            original = interpret(extract_evidence(pdf, source))
            return dict(binding_version=version, reading=original.reading,
                        exceptions=original.exceptions)

    response.headers["Cache-Control"] = "no-store"
    return await run_in_threadpool(preview)


@router.post("/extract")
async def extract_sheet(request: Request, response: Response, world_id: str, trace: bool = False):
    from fastapi.responses import JSONResponse
    from apps.live_control_server.services.provider_transcript import capture_calls, operation_trace
    from apps.live_control_server.services import player_import

    def access():
        with authorized(request, world_id) as (_, scope, version):
            return scope, version

    scope, version = await run_in_threadpool(access)
    pdf = await _uploaded_pdf(request)
    count = await run_in_threadpool(validate_pdf, pdf)

    async def recheck():
        await run_in_threadpool(check, request, scope, version)

    error = "Luna could not read this sheet. Retry or enter it manually."
    draft = None
    with capture_calls() as calls:
        try:
            pages = await run_in_threadpool(player_import.render, pdf, count)
            draft = await player_import.extract(pages, recheck)
        except HTTPException:
            raise
        except Exception:
            if not trace:
                raise HTTPException(503, error) from None
    await recheck()
    response.headers["Cache-Control"] = "no-store"
    if not trace:
        return draft
    record = operation_trace(world_id, "Player sheet extraction", calls,
                             "Draft for review" if draft is not None else "Failed", draft)
    if draft is None:
        return JSONResponse({"detail": error, "trace": record}, status_code=503,
                            headers={"Cache-Control": "no-store"})
    return {"draft": draft, "trace": record}


class ReadingRequest(Record):
    native_world_id: NativeWorldId
    binding_version: int = Field(gt=0)
    pc_id: NativeWorldId
    revision: int = Field(gt=0, le=2147483647)


class PreviewRequest(ReadingRequest):
    digest: Digest
    regions: tuple[ReviewedRegion, ...] | None = Field(default=None, max_length=2048)


class AcceptRequest(ReadingRequest):
    base: Digest
    expected: Digest | None
    operation_id: UUID
    changes: tuple[Correction, ...] = Field(max_length=256)


def _pin(scope, principal, version, body):
    if (body.native_world_id, body.binding_version) != (scope.native_world_id, version):
        raise HTTPException(409, "World changed. Reopen Players.")
    if "\0" in body.pc_id:
        raise HTTPException(422, "Invalid character identity.")
    return readings.Pin(**scope.model_dump(), owner_id=principal.subject,
                        pc_id=body.pc_id, revision=body.revision)


def _result(pair):
    if pair is None:
        return None
    history, reading = pair
    return dict(base=history.original.base, reading=reading,
                exceptions=history.original.exceptions, decisions=history.decisions)


@router.get("/reading")
def reading(request: Request, response: Response, world_id: str, pc_id: str,
            revision: int, native_world_id: str, binding_version: int,
            version: Digest | None = None, base: Digest | None = None,
            companion_operation: UUID | None = None, expected_reading: Digest | None = None,
            pool_operation: UUID | None = None, inspect_class: bool = False):
    response.headers["Cache-Control"] = "no-store"
    with authorized(request, world_id) as (principal, scope, current):
        try:
            body = ReadingRequest(native_world_id=native_world_id, binding_version=binding_version,
                                  pc_id=pc_id, revision=revision)
        except ValidationError:
            raise HTTPException(422, "Invalid reading identity.") from None
        pin = _pin(scope, principal, current, body)
        if pool_operation is not None:
            from apps.live_control_server.services.live_pool import inspect_pool
            return inspect_pool(pin, pool_operation)
        if companion_operation is not None:
            from apps.live_control_server.services.character_binding import load_binding
            from apps.live_control_server.services.companion_provider import construct

            if version or base:
                raise HTTPException(422, "Use the current accepted reading.")
            saved = next((s for s in store.history(scope, pc_id)
                          if s.revision == revision and s.operation_id == companion_operation), None)
            if saved is None:
                raise HTTPException(409, "Pinned sheet unavailable.")
            source = Source(managed_world=world_id, native_world=native_world_id,
                            pc=pc_id, revision=revision, sha256=saved.digest)
            if expected_reading is None:
                pair = readings.load(pin)
                if not pair:
                    return {"needs_reading": True}
                expected_reading = pair[1].interpretation.version
            try:
                return construct(load_binding(pin, source=source, version=expected_reading))
            except (ValueError, OSError, KeyError):
                raise HTTPException(409, "Reopen the sheet to refresh its abilities.") from None
        pair = readings.load(pin, version=version, base=base)
        result = _result(pair)
        if inspect_class and result and not version and not base and pair[1].interpretation.review == "accepted":
            from apps.live_control_server.services.combat_cast import sheet_status
            latest = store.history(scope, pc_id)
            if latest and latest[0].revision == revision:
                from application_state.errors import ApplicationStateConflictError
                try:
                    result["capabilities"] = sheet_status(pair, vars(latest[0].sheet))
                except ApplicationStateConflictError:
                    result["capabilities"] = {}
        return result


def _write_reading(request, world_id, body):
    with authorized(request, world_id) as (principal, scope, version):
        pin = _pin(scope, principal, version, body)

        def recheck():
            check(request, scope, version)

        if isinstance(body, AcceptRequest):
            return readings.publish(pin, base=body.base, expected=body.expected,
                                    operation_id=body.operation_id, changes=body.changes,
                                    recheck=recheck)
        pdf = store.source(scope, pin.pc_id, pin.revision)
        if pdf is None:
            raise HTTPException(404, "Player revision unavailable.")
        if sha256(pdf).hexdigest() != body.digest:
            raise HTTPException(409, "Source changed. Reopen the sheet.")
        source = Source(managed_world=scope.world_id, native_world=scope.native_world_id,
                        pc=pin.pc_id, revision=pin.revision, sha256=body.digest)
        review = None
        if body.regions is not None:
            if not body.regions or not any(region.text.strip() for region in body.regions):
                raise HTTPException(422, "Provide reviewed source regions.")
            review = VisualReview(source=source, regions=body.regions)
        extraction = extract_evidence(pdf, source, review=review)
        if review and extraction.unresolved:
            raise HTTPException(422, "Check reviewed pages and region order.")
        original = Original.from_draft(interpret(extraction))
        base = readings.stage(pin, original, recheck=recheck)
        return _result(readings.load(pin, base=base))


async def _review_request(request, response, world_id, schema):
    response.headers["Cache-Control"] = "no-store"
    await run_in_threadpool(require_build_pdf_access, request, world_id)
    if request.headers.getlist("content-type") != ["application/json"]:
        raise HTTPException(415, "Expected a JSON review.")
    raw = await hosted_auth._read_bounded_request_body(request)
    try:
        body = schema.model_validate_json(raw)
    except ValidationError:
        raise HTTPException(422, "Check the character review.") from None
    return await run_in_threadpool(_write_reading, request, world_id, body)


@router.post("/reading/preview")
async def preview_reading(request: Request, response: Response, world_id: str):
    return await _review_request(request, response, world_id, PreviewRequest)


@router.post("/reading/accept")
async def accept_reading(request: Request, response: Response, world_id: str):
    return await _review_request(request, response, world_id, AcceptRequest)


@router.get("/reading/inventory")
def reading_inventory(request: Request, response: Response, world_id: str,
                      native_world_id: str, binding_version: int):
    response.headers["Cache-Control"] = "no-store"
    with authorized(request, world_id) as (principal, scope, current):
        if (scope.native_world_id, current) != (native_world_id, binding_version):
            raise HTTPException(409, "World changed. Reopen Players.")
        return readings.inventory(scope, principal.subject)


@router.get("/inventory/references")
def inventory_references(request: Request, response: Response, world_id: str):
    response.headers["Cache-Control"] = "no-store"
    with authorized(request, world_id):
        return inventory.references.choices()


@router.get("/inventory/recipient")
def inventory_recipient(request: Request, response: Response, world_id: str, pc_id: NativeWorldId,
                        native_world_id: NativeWorldId, binding_version: int, revision: int,
                        operation_id: UUID, source: str, evidence: str):
    """Compare the selected source with the pinned revision, including historical sheets."""
    from apps.live_control_server.services.player_inventory import recipient

    response.headers["Cache-Control"] = "no-store"
    with authorized(request, world_id) as (principal, scope, current):
        if (scope.native_world_id, current) != (native_world_id, binding_version):
            raise HTTPException(409, "World changed. Reopen the sheet.")
        saved = next((s for s in store.history(scope, pc_id)
                      if (s.pc_id, s.revision, s.operation_id) == (pc_id, revision, operation_id)), None)
        if not saved:
            raise HTTPException(409, "Reopen this sheet to check the item.")
        return recipient.compare(scope, principal, saved, source, evidence)


@router.get("/inventory")
def inventory_view(request: Request, response: Response, world_id: str, pc_id: NativeWorldId,
                   native_world_id: NativeWorldId, binding_version: int, revision: int,
                   campaign: str | None = None, through: int | None = None):
    response.headers["Cache-Control"] = "no-store"
    if through is not None and through < 1:
        raise HTTPException(422, "Select a positive session number.")
    with authorized(request, world_id) as (principal, scope, version):
        return inventory.read(scope, version, principal, pc_id, native_world_id,
                              binding_version, revision, campaign, through)


@router.post("/inventory/capacity")
def item_capacity(request: Request, response: Response, world_id: str,
                  body: inventory.active_items.Observation, pc_id: NativeWorldId,
                  native_world_id: NativeWorldId, binding_version: int,
                  revision: int, campaign: str, through: int):
    response.headers["Cache-Control"] = "no-store"
    if through < 1:
        raise HTTPException(422, "Select a positive session number.")
    with authorized(request, world_id) as (principal, scope, version):
        return inventory.read(scope, version, principal, pc_id, native_world_id,
                              binding_version, revision, campaign, through, observation=body)


@router.post("/inventory/attunement")
def record_attunement(request: Request, response: Response, world_id: str, body: bond_recording.Record):
    response.headers["Cache-Control"] = "no-store"
    with authorized(request, world_id) as (principal, scope, version):
        return bond_recording.save(scope, version, principal, body, lambda: check(request, scope, version))


@router.post("/inventory")
def record_inventory(request: Request, response: Response, world_id: str, body: inventory.Correction):
    response.headers["Cache-Control"] = "no-store"
    with authorized(request, world_id) as (principal, scope, version):
        return inventory.read(scope, version, principal, body.pc_id, body.native_world_id,
                              body.binding_version, body.revision, body.campaign, correction=body)
