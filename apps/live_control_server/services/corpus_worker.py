"""Run an explicitly reserved saved-page extraction under the existing worker lease."""

from contextlib import nullcontext
from dataclasses import asdict, replace
from uuid import uuid5, NAMESPACE_URL

from application_state.content import pages
from application_state.ingest.reference_history import earlier_pages
from application_state.ingest import processing_operation as operations
from application_state.ingest import document_publication as journal
from application_state.ingest.document_work import complete_document_work
from graph_memory.extraction.corpus_reader import reader, editorial

from ..integrations.dungeonmind import native_registry_source as native
from ..integrations.dungeonmind import native_world_source_admission as sources
from ..integrations.worldkeeper.registry_standing_consumer import digest
from . import automatic_markdown_commit as commit
from . import automatic_record_document as document
from . import corpus_claim_writer
from .corpus_scope import scoped_batches
from worldkeeper.application.contracts import CommittedObjectResult
from .corpus_support import SavedPages, MAX_NATIVE_TEXT_SPANS

PROFILE = "buddy-corpus-v1.1:" + reader.MODEL


def respond(request):
    from bootstrap_env import load_openai_api_key
    from openai import OpenAI

    key = load_openai_api_key()
    if not key:
        raise ValueError("Missing configured extraction credential")
    with OpenAI(
        api_key=key, base_url="https://api.openai.com/v1", max_retries=0
    ) as client:
        return client.responses.create(**request).model_dump(mode="json")


def _inputs(work, saved, operation, pinned=None, *, snapshot=None):
    world = work.world_id
    scope = work.campaign_id if work.campaign_id != world else None
    ordinal = saved.metadata.recap_session
    if work.is_recap and (
        not scope or not ordinal or scope != saved.metadata.recap_campaign_id
    ):
        raise ValueError("Invalid recap target")
    if not work.is_recap and ordinal is not None:
        raise ValueError("Unexpected recap")
    owners = {}

    def source(page, number):
        obj = page.page
        if (
            obj.world_id != world
            or obj.campaign_id not in (None, world, scope)
            or obj.kind != "worldbuilding_source"
            or obj.status != "active"
        ):
            raise ValueError("Invalid saved source")
        key = str(obj.work_object_id)
        owners[key] = obj.campaign_id
        return reader.Source(
            world,
            scope,
            key,
            str(obj.object_revision),
            page.revision.content_sha256,
            number,
            work.is_recap,
            page.revision.markdown,
        )

    if not work.is_recap:
        candidates = []
        for doc, owner, revision, content_hash, markdown in earlier_pages(
            work, operation, pinned, snapshot=snapshot
        ):
            owners[doc] = owner
            candidates.append(
                reader.Source(
                    world, scope, doc, str(revision), content_hash, 1, False, markdown
                )
            )
        active, earlier = reader.reference_window(source(saved, 1), candidates)
        return (
            active,
            earlier,
            {s.document: owners[s.document] for s in [active, *earlier]},
        )

    prior = {}
    ambiguous = set()
    # Only earlier active recaps are eligible. Never guess between competing saves.
    if work.is_recap:
        with (nullcontext(snapshot) if snapshot is not None else pages.page_read_snapshot()) as conn:
            rows = conn.execute(
                """SELECT w.work_object_id FROM content.work_object w
                JOIN content.page_metadata m USING(work_object_id)
                JOIN ingest.current_document_ingest_input i ON i.source_id=w.work_object_id
                AND i.world_id=w.world_id AND i.revision_id=w.current_revision_id
                WHERE w.world_id=%s AND w.kind='worldbuilding_source' AND w.status='active'
                AND w.current_revision_id IS NOT NULL AND m.document_class='recap'
                AND m.recap_campaign_id=%s AND m.recap_session < %s
                AND m.visibility_state IN ('internal','player_safe')
                AND (w.campaign_id IS NULL OR w.campaign_id IN (w.world_id,m.recap_campaign_id))
                AND (NOT m.require_processing_intent OR EXISTS (
                    SELECT FROM ingest.document_revision_work j
                    JOIN ingest.processing_operation o USING(work_id)
                    WHERE (j.world_id,j.source_id,j.revision_id,j.context_sha256,j.reader_version)
                      = (i.world_id,i.source_id,i.revision_id,i.context_sha256,i.reader_version)
                    AND o.page_revision=w.object_revision AND o.session_number=m.recap_session
                    AND o.subject IS NOT DISTINCT FROM %s AND o.binding=%s))
                ORDER BY m.recap_session,w.work_object_id""",
                (world, scope, ordinal, operation["subject"], operation["binding"]),
            ).fetchall()
            for (key,) in rows:
                if pinned is not None and str(key) not in pinned:
                    continue
                page = pages.saved_page_in_transaction(conn, key, world_id=world)
                number = page.metadata.recap_session
                item = source(page, number)
                if not any(
                    line.strip() for line in reader.corpus_source_lines(item.markdown)
                ):
                    continue
                if number in prior and prior[number].digest != item.digest:
                    ambiguous.add(number)
                prior[number] = item
    return (
        source(saved, ordinal or 1),
        [s for n, s in prior.items() if n not in ambiguous],
        owners,
    )


def source_manifest(active, earlier, owners):
    return {
        "earlier": [s.document for s in earlier],
        "sources": [
            [
                s.document,
                s.revision,
                s.digest,
                s.ordinal,
                s.campaign,
                owners[s.document],
            ]
            for s in [active, *earlier]
        ],
    }


def _manifest(work, saved, operation):
    key = digest([PROFILE, str(operation["operation_id"]), "sources"])
    receipt = journal.read_publication_assessment(work.work_id, key)

    def resolve(snapshot):
        active, earlier, owners = _inputs(
            work, saved, operation, snapshot and snapshot["earlier"]
        )
        manifest = source_manifest(active, earlier, owners)
        if snapshot is not None and snapshot != manifest:
            raise ValueError("Corpus history changed")
        return active, earlier, owners, manifest

    active, earlier, owners, manifest = resolve(receipt)
    if receipt is None:
        if operation["state"] != "queued":
            raise ValueError("Missing corpus manifest")
        journal.save_publication_assessment(work.work_id, key, manifest)
    return active, earlier, owners, manifest, lambda: resolve(manifest)


def _reuse_scope(active, earlier, manifest):
    # Include even text hidden by the line filter. Only line endings and
    # trailing blank lines can differ, and the actual request must match too.
    return digest(
        [
            PROFILE,
            active.world,
            active.recap,
            [
                [
                    s.document,
                    s.ordinal,
                    s.campaign,
                    pin[5],
                    digest(s.markdown.replace("\r\n", "\n").rstrip("\n")),
                ]
                for s, pin in zip([active, *earlier], manifest["sources"], strict=True)
            ],
        ]
    )


def _prior_reader(work_id, scope):
    previous = operations.previous_completed(work_id)
    if previous is None:
        return None
    prior_id, operation, attempt = previous
    manifest = journal.read_publication_assessment(
        prior_id, digest([PROFILE, str(operation), "sources"])
    )
    if not manifest or attempt != uuid5(NAMESPACE_URL, str(operation) + PROFILE):
        return None

    def read(request):
        key = digest([PROFILE, str(attempt), manifest, request])
        receipt = journal.read_publication_assessment(prior_id, key)
        if (
            receipt
            and receipt.get("reuse_scope") == scope
            and receipt.get("request") == request
        ):
            return prior_id, receipt["response"]
        return None

    return read


def _read(work, operation, active, earlier, current, manifest, verify):
    attempt = uuid5(NAMESPACE_URL, str(operation["operation_id"]) + PROFILE)
    dispatch = operation["state"] == "queued" and operations.begin(
        work.work_id, attempt
    )

    def ask(request):
        nonlocal prior
        if not current():
            raise ValueError("Saved page changed")
        key = digest([PROFILE, str(attempt), manifest, request])
        stored = journal.read_publication_assessment(work.work_id, key)
        if stored is None:
            if not dispatch:
                raise ValueError("Unresolved extraction attempt")
            reused = prior(request) if prior else None
            verify()
            if not current():
                raise ValueError("Processing authority changed")
            stored = {"request": request, "reuse_scope": scope}
            if reused is None:
                prior = None
                stored["response"] = respond(request)
            else:
                stored["reused_work_id"], stored["response"] = reused
            journal.save_publication_assessment(work.work_id, key, stored)
        return stored["response"]

    try:
        scope = _reuse_scope(active, earlier, manifest)
        prior = _prior_reader(work.work_id, scope) if dispatch else None
        return reader.read(active, earlier, respond=ask)
    except Exception:
        operations.transition(work.work_id, "unknown")
        raise


def supports_topology(repo, space, head):
    _, profile = native.descriptors(repo, space, head.revision_id)
    return any(
        p.term == "dnd5e:associated_with" and "entity_ref" in p.allowed_value_kinds
        for p in profile.predicates
    )


def review_key(run, version):
    return digest([PROFILE, str(run), version, "editorial-v1"])


def batch_fence(root, binding, selected_result, aliases, owners, admissions, authorize):
    selected = {}
    for address in aliases:
        page = selected_result.passages[address].source
        selected[page.document] = page
        if page.document not in admissions:
            admissions[page.document] = sources.admit_native_world_source(
                root,
                page.document,
                expected_revision=int(page.revision),
                expected_body_sha256=page.digest,
                expected_campaign_id=owners[page.document],
                authorize_world=authorize,
            )
    return SavedPages(
        root,
        binding,
        tuple(admissions[k] for k in selected),
        tuple(owners[k] for k in selected),
        selected_result.active.campaign,
        authorize,
    )


def process(root, work, saved, operation, current):
    if operation["state"] in {"finished", "failed"} or not current():
        return False
    binding = native.binding(work.world_id)
    repo = native.repository()
    if document.current(repo, binding) is None:
        raise ValueError("Corpus worker requires record storage")
    run = str(operation["operation_id"])
    version = binding["binding_version"]
    rows = journal.read_publication_candidates(work.work_id, binding_version=version)
    for key, row in rows.items():
        if row.run_id != run:
            raise ValueError("Unexpected corpus run")
        if row.state == "prepared":
            try:
                recovered = commit.commit_automatic_candidate(
                    repo, row, binding=binding, source_fence=None, recover_only=True
                )
            except commit.AutomaticPublicationPinChanged:
                recovered = None
            if recovered is not None:
                rows[key] = recovered

    def finish():
        return current() and complete_document_work(
            work,
            lambda conn, _: operations.transition(work.work_id, "finished", run, conn),
        )

    plan = digest([PROFILE, run, version, "expected"])
    expected = journal.read_publication_assessment(work.work_id, plan)
    if (
        expected is not None
        and operation["state"] == "publishing"
        and (
            set(rows) == {("source_observation", k) for k in expected["keys"]}
            and all(r.state in {"published", "rejected"} for r in rows.values())
        )
    ):
        return finish()
    if expected is None or "layout" in expected:
        head = document.current(repo, binding)
        if not supports_topology(repo, binding["native_world_id"], head):
            raise ValueError(
                "Corpus topology needs a relationship-capable World profile"
            )
    active, earlier, owners, manifest, verify = _manifest(work, saved, operation)
    result = _read(work, operation, active, earlier, current, manifest, verify)
    # Only trusted work-level receipts are eligible. Freeze even an empty set
    # with the plan so a retry never blends two versions of a document.
    if expected is None or "reviews" in expected:
        reviews = journal.read_publication_assessment(
            work.work_id, review_key(run, version)
        )
        if reviews is None:
            reviews = {}
        if expected is not None and expected["reviews"] != editorial.digest(reviews):
            raise ValueError("Publication reviews changed")
        result = editorial.apply_reviews(result, reviews)
    holds = [asdict(h) for h in result.admission.holds]
    # Resume a pinned pre-topology journal without mixing two publication schemes.
    layout = "topology-v2"
    legacy = expected is not None and "layout" not in expected
    findings = result.admission.findings
    if legacy:
        jobs = [("claim:" + f.local_id, f, None, result) for f in findings]
    else:
        if expected is not None and expected["layout"] not in ("topology-v1", layout):
            raise ValueError("Unknown publication layout")
        batches, additional = scoped_batches(
            result,
            owners,
            MAX_NATIVE_TEXT_SPANS,
            legacy=expected is not None and expected["layout"] == "topology-v1",
        )
        holds.extend(asdict(h) for h in additional)
        jobs = [(b.key, None, b, scoped) for b, scoped in batches]
    keys = [f"hold:{i}" for i in range(len(holds))]
    keys += [k for k, _, _, _ in jobs]
    if len(set(keys)) != len(keys) or expected is not None and expected["keys"] != keys:
        raise ValueError("Inconsistent corpus publication plan")
    if expected is None:
        journal.save_publication_assessment(
            work.work_id,
            plan,
            {"keys": keys, "layout": layout, "reviews": editorial.digest(reviews)},
        )
    operations.transition(work.work_id, "publishing", run)

    def authorize(world, space=None):
        if (
            world != work.world_id
            or space not in (None, binding["native_world_id"])
            or not current()
        ):
            raise ValueError("Extraction authority changed")

    def candidate(key):
        row = rows.get(("source_observation", key))
        if row and row.run_id != run:
            raise ValueError("Publication belongs to another extraction")
        return row or journal.PublicationCandidate(
            work.work_id,
            "source_observation",
            key,
            run,
            "Corpus statement",
            "deferred",
            0,
            {},
            version,
        )

    for i, hold in enumerate(holds):
        row = candidate(f"hold:{i}")
        if not row.generation:
            journal.save_publication_candidate(
                replace(row, state="rejected", payload=hold)
            )
    admissions = {}
    receipts = []

    def remember(row):
        receipts.extend(
            CommittedObjectResult(**item)
            for item in row.payload["result"]["object_results"]
        )

    for key, finding, batch, selected_result in jobs:
        authorize(work.world_id)
        row = candidate(key)
        if batch is not None and row.state == "published":
            remember(row)
        if batch is not None and row.state == "rejected":
            raise ValueError("Rejected corpus batch needs a new plan")
        if row.state in ("published", "rejected"):
            continue
        aliases = (
            batch.aliases if batch is not None else finding.current + finding.earlier
        )
        if len(set(aliases)) > MAX_NATIVE_TEXT_SPANS:
            journal.save_publication_candidate(
                replace(row, state="rejected", payload={"reason": "evidence_limit"})
            )
            continue
        fence = batch_fence(
            root, binding, selected_result, aliases, owners, admissions, authorize
        )
        if row.state == "deferred":
            op = commit._operation_id(row, row.generation, binding["native_world_id"])
            parent, packet, manifest_roles = corpus_claim_writer.prepare_with_roles(
                repo,
                fence,
                selected_result,
                key if batch else finding.local_id,
                op,
                batch=batch,
                receipts=tuple(receipts),
            )
            row = journal.save_publication_candidate(
                replace(
                    row,
                    state="prepared",
                    payload={
                        "parent": parent,
                        "binding": binding,
                        "prepared": packet,
                        "assessment": {"corpus_roles_v1": manifest_roles}
                        if batch
                        else {},
                    },
                )
            )
        try:
            published = commit.commit_automatic_candidate(
                repo, row, binding=binding, source_fence=fence
            )
            if batch is not None:
                remember(published)
        except commit.AutomaticPublicationBindingChanged:
            raise
        except commit.AutomaticPublicationPinChanged:
            journal.save_publication_candidate(
                replace(row, state="deferred", payload={"reason": "native_pin_changed"})
            )
            return False
    return finish()
