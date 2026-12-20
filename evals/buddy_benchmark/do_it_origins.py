"""Ordinary browser DO-IT capture. Inspect the answers independently of effects."""

import argparse
import json
import os
import subprocess
from pathlib import Path
from tempfile import mkdtemp
from urllib.parse import parse_qs, urlsplit
from uuid import UUID, uuid4

from .old_mill_connect import APP_DSN, CORE_DSN, empty_database, mount, setup_world


def exercise(out, bundle, surface):
    sock, origin, token, world, _ = setup_world(out)
    from application_state.content import pages
    from application_state.content.service import (
        commit_plan,
        create_world_plan,
        current_committed_revision,
        snapshot_plan,
    )
    from application_state.play.service import (
        create_world_play_run,
        get_world_play_run_aggregate,
    )
    from apps.live_control_server.integrations.dungeonmind import (
        native_world_source_admission as admission,
    )
    from apps.live_control_server.services.native_graph_explorer import (
        NativeGraphPrincipal,
    )
    from tests.application_state.play_runtime_helpers import V2_SOURCE_MARKDOWN
    from tests.application_state.session_encounter_helpers import session_request

    def page(title, text, recap=False):
        campaign = "northbank" if recap else world
        metadata = pages.PageMetadata(
            document_class="lore",
            **(dict(recap_campaign_id=campaign, recap_session=5) if recap else {}),
        )
        state = pages.create_page(
            world_id=world, title=title, campaign_id=campaign, metadata=metadata
        )
        doc = str(state.page.work_object_id)
        pages.commit_page(
            doc,
            text,
            world_id=world,
            expected_revision=state.page.object_revision,
            expected_working_copy_revision=pages.snapshot_page(
                doc, world_id=world
            ).working_copy_revision,
        )
        snapshot = admission.get_committed_page_snapshot(out, doc)
        admission.admit_native_world_source(
            out,
            doc,
            expected_revision=snapshot.loaded_revision,
            expected_body_sha256=snapshot.content_sha256,
            expected_campaign_id=campaign,
        )
        return doc

    source = page(
        "Founding of Mirathorn",
        "The harbor bells mark the first day of spring.\n\n"
        "Settlers fleeing the Empire repaired an ancient airship and discovered the Elderwyld.\n\n"
        "The eastern quay still bears the old red seal.",
    )
    recap = page(
        "Northbank session five",
        "At Mirathorn we heard the tale of the founders and toured the harbor.",
        True,
    )
    other = page(
        "Maelthor’s return",
        "The towers serve as anchors outside Mirathorn. Maelthor returned in autumn.",
    )
    plan = create_world_plan(title="[TEST] The Gate", world_id=world)
    pid = str(plan.work_object_id)
    markdown = V2_SOURCE_MARKDOWN.replace(
        "## Arrival\n", "## Arrival\n\nAt noon the bakers arrive.\n"
    ).replace("### The Gate\n", "### The Gate\n\nThe orchard gate is open.\n")
    if surface == "empty":
        markdown = V2_SOURCE_MARKDOWN
    plan, revision = commit_plan(
        pid, markdown, expected_revision=plan.object_revision, expected_world_id=world
    )
    run_id = str(uuid4())
    create_world_play_run(
        world_id=world,
        run_id=run_id,
        request=session_request(
            world_id=world,
            playable_artifact_id=plan.work_object_id,
            expected_playable_revision=revision.revision_n,
            expected_playable_content_sha256=revision.content_sha256,
        ),
    )

    def protected():
        return (
            {
                str(p.page.work_object_id)
                for p in pages.list_pages(world_id=world, status=None)
            },
            current_committed_revision(pid),
            snapshot_plan(pid),
            get_world_play_run_aggregate(run_id, world_id=world),
            *(pages.snapshot_page(doc, world_id=world) for doc in (recap, other)),
        )

    initial = protected()
    before = pages.committed_page(source, world_id=world)
    path = {
        "world": "/plan?world=" + world,
        "blank": "/build?world=" + world,
        "saved": f"/build?world={world}&documentId={other}",
        "empty": f"/plan?world={world}&documentId={pid}",
        "prep": f"/plan?world={world}&documentId={pid}",
        "run": f"/play?world={world}&run={run_id}",
    }[surface]
    env = dict(
        PATH=os.environ["PATH"],
        HOME=os.environ["HOME"],
        TMPDIR=str(out),
        DMB_BENCHMARK_PLAYWRIGHT=str(
            Path("apps/live-control-ui/node_modules/playwright").resolve()
        ),
        DMB_BENCHMARK_CHROMIUM=os.environ["DMB_BENCHMARK_CHROMIUM"],
        ORIGIN=origin,
        ENTRY=path,
        SURFACE=surface,
        WORLD=world,
        LOCAL_TOKEN=token,
    )
    actor = NativeGraphPrincipal("local_operator", "gm", "local_operator")
    with mount(bundle, sock, world, actor):
        browser = subprocess.run(
            ["node", str(Path(__file__).with_suffix(".cjs"))], env=env, timeout=500
        )
    after = pages.committed_page(source, world_id=world)
    from application_state.agent_conversation import repository, revision_commit
    from application_state.agent_conversation.offer_lineage import offered_revisions
    from application_state.unit_of_work import unit_of_work

    with unit_of_work(os.environ[APP_DSN]) as conn:
        jobs = conn.execute(
            "SELECT count(*) FROM ingest.document_revision_work WHERE source_id=%s AND revision_id=%s",
            (source, after.revision.work_revision_id),
        ).fetchone()[0]
        turns = conn.execute(
            "SELECT turn_id::text, status, attempt FROM agent.turn ORDER BY accepted_at"
        ).fetchall()
        records = [repository.get_turn(conn, world, UUID(row[0])) for row in turns]
        receipts = [
            proof for record in records if (proof := revision_commit.receipt(record))
        ]
        offers = (
            offered_revisions(
                records[:3], world_id=world, conversation_id=records[0].conversation_id
            )
            if records
            else {}
        )
    report = dict(
        offers=list(map(str, offers)),
        receipts=len(receipts),
        source=source,
        protected=protected() == initial,
        jobs=jobs,
        turns=turns,
        delta=after.page.object_revision - before.page.object_revision,
        before=before.revision.markdown,
        after=after.revision.markdown,
    )
    (out / "state.json").write_text(json.dumps(report))
    browser.check_returncode()
    assert report["protected"]
    capture = json.loads((out / "browser.json").read_text())
    assert len({r.conversation_id for r in records[:3]}) == 1
    assert (
        len(turns)
        == len(capture["posts"])
        == len(capture["turns"])
        == (1 if surface == "empty" else 4 if "href" in capture else 3)
    )
    for row, item, post in zip(turns, capture["turns"], capture["posts"], strict=True):
        assert row == (item["saved"]["turn_id"], "completed", 1)
        assert item["saved"]["client_turn_id"] == post["turn_id"]
        assert item["saved"]["world_id"] == world
        assert (
            post["surface"]
            == {
                "world": "plan",
                "blank": "build",
                "saved": "build",
                "prep": "plan",
                "empty": "plan",
                "run": "play",
            }[surface]
        )
    if surface == "empty":
        post = capture["posts"][0]
        assert post.get("work") == pid and not post["capture"]
        assert report["delta"] == 0 and not receipts
        print("Empty card discussion completed. Check grounding separately.")
        return
    assert all(
        post.get("work") == {"run": run_id, "saved": other, "prep": pid}.get(surface)
        for post in capture["posts"][1:3]
    )
    assert UUID(turns[1][0]) in offers, (
        "Correction produced no executable revision offer"
    )
    (proof,) = receipts
    assert proof.offer_turn_id == UUID(turns[1][0]) and proof.accepting_turn_id == UUID(
        turns[2][0]
    )
    assert proof.before.work_revision_id == before.revision.work_revision_id
    assert proof.after.work_revision_id == after.revision.work_revision_id
    assert report["delta"] == 1 and jobs == 1
    link = urlsplit(capture["href"])
    assert not link.scheme and not link.netloc and link.path == "/build"
    assert parse_qs(link.query) == dict(
        world=[world], documentId=[source], savedPassage=[turns[2][0]]
    )
    first, _, last = report["before"].split("\n\n")
    assert report["after"].startswith(first + "\n\n") and report["after"].endswith(
        "\n\n" + last
    )
    assert report["after"].split() == capture["reopened"].split()
    changed = report["after"][len(first) + 2 : -len(last) - 2]
    assert changed.strip() and changed.split() == capture["highlight"].split()
    print(
        "Mechanical checks passed. Assess the offered and saved meaning independently."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--live-providers", action="store_true", required=True)
    parser.add_argument(
        "--case", choices=["world", "blank", "saved", "prep", "run", "empty"], required=True
    )
    args = parser.parse_args()
    if not __debug__ or not (args.bundle / "index.html").is_file():
        raise RuntimeError("Requires assertions and a built UI")
    out = Path(mkdtemp(prefix="do-it-"))
    print(out, flush=True)
    with (
        empty_database("DMB_OM_APP_ADMIN") as app,
        empty_database("DMB_OM_CORE_ADMIN") as core,
    ):
        os.environ.update({APP_DSN: app, CORE_DSN: core})
        exercise(out, args.bundle, args.case)
