"""The supplemental operator joins UI navigation to the shared World capture."""

from evals.buddy_benchmark.artifacts import immutable_save
from .mount import exchange
from .reload_evidence import load

PAGES = {
    "Home": ("/", "workspace"),
    "Build": ("/build", "build"),
    "Adventure Prep": ("/adventure", "plan"),
    "Adventure Run": ("/adventure", "play"),
    "Combat Tracker": ("/combat", "workspace"),
    "Players": ("/players", "workspace"),
    "Ingest": ("/ingest", "workspace"),
    "Statblock": ("/statblock", "workspace"),
    "Graph": ("/graph", "workspace"),
}


class Journey:
    routes = {path for path, _ in PAGES.values()}

    def __init__(self, record, steps, *, quote_only=False):
        self.quote_only = quote_only
        self.record = record
        self.steps = {step["id"]: step for step in steps}
        self.initial = self.target(steps[0]["page"], direct=True)
        self.step = None

    def target(self, name, *, direct=False):
        path, _ = PAGES[name]
        row = self.record
        params = dict(world=row["world"])
        if direct and name in ("Adventure Prep", "Build"):
            params.update(
                documentId=row["plan" if name == "Adventure Prep" else "build"][
                    "document_id"
                ]
            )
        if name == "Adventure Run":
            params.update(mode="run", run=row["active"])
        if name == "Combat Tracker":
            params.update(encounter=row["other"]["template"]["encounter_id"])
        return dict(
            **({"quoteOnly": True} if self.quote_only else {}),
            name=name,
            path=path,
            params=params,
            encounterTitle=row["other"]["review"]["title"]
            if name == "Combat Tracker"
            else None,
            link="Adventure" if path == "/adventure" else name,
        )

    def arrive(self, process, dest, case, previous):
        self.step = self.steps[case]
        next_page = self.target(self.step["page"])
        row = exchange(
            process,
            dict(
                arrive=dict(
                    next=next_page,
                    reload=self.step["reload"],
                    previous=previous["prior_turns"][-1]["sequence"]
                    if previous
                    else None,
                )
            ),
        )
        immutable_save(dest, "arrival", row)
        if (
            row["location"]["name"] != self.step["page"]
            or row["reload"] != self.step["reload"]
        ):
            raise ValueError("Changed journey")

    def check_origin(self, page, origin):
        direct = page == self.initial["name"]
        if origin is None:
            if direct and page in ("Adventure Prep", "Adventure Run", "Build"):
                raise ValueError("Missing fixture origin")
            return
        if page == "Build":
            pin = self.record["build"]
            expected = dict(
                work=dict(
                    kind="build",
                    object_id=pin["document_id"],
                    expected_revision=pin["revision"],
                    expected_content_sha256=pin["sha256"],
                )
            )
        elif page == "Adventure Prep":
            pin = self.record["plan"]
            expected = dict(
                work=dict(
                    kind="plan",
                    object_id=pin["document_id"],
                    expected_revision=pin["object_revision"],
                    expected_revision_n=pin["revision_n"],
                    expected_content_sha256=pin["content_sha256"],
                ),
                scene_saved=True,
                playable_target=dict(
                    schema="dmb_plan_playable_target_v1",
                    kind="scene",
                    id=pin["scene_id"],
                ),
            )
        elif page == "Adventure Run":
            pin = self.record["plan"]
            expected = dict(
                work=dict(
                    kind="run",
                    object_id=self.record["active"],
                    expected_revision=1,
                    play_content_basis=dict(
                        content_sha256=pin["content_sha256"],
                        edition_revision=0,
                        edition_revision_id=None,
                    ),
                ),
                play_target=dict(
                    marker_grammar_version="v2",
                    beat_id="beat:arrival",
                    scene_id=pin["scene_id"],
                ),
            )
        else:
            raise ValueError("Unexpected workspace origin")
        if origin != expected:
            raise ValueError("Unbound supplemental origin")

    def validate(self, raw, history, question, prefer):
        from apps.live_control_server.models.agent_turn import AgentTurnRequest

        parsed = AgentTurnRequest.model_validate(raw)
        self.check_origin(self.step["page"], raw.get("origin_work"))
        world = self.record["world"]
        baseline = raw["conversation_baseline"]
        surface = PAGES[self.step["page"]][1]
        allowed = {
            "schema",
            "turn_id",
            "client_thread_id",
            "surface",
            "message",
            "owner_scope",
            "origin_work",
            "primary_work",
            "client_work_state",
            "graph_request",
            "graph_selection",
            "conversation_baseline",
        }
        if (
            not parsed.world_question
            or prefer != b"return=saved-turn"
            or parsed.surface.surface_id != surface
            or raw["turn_id"] != raw["client_thread_id"]
            or raw["message"] != question
            or self.step["message"] != question
            or raw["owner_scope"] != dict(kind="world", world_id=world)
            or raw["graph_request"]["world_id"] != world
            or raw["primary_work"] is not None
            or raw["client_work_state"] != "none"
            or raw["graph_selection"] is not None
            or set(raw) - allowed
            or (surface == "workspace" and "origin_work" in raw)
            or baseline["expected_active_conversation_id"]
            != history["active_conversation_id"]
            or baseline["expected_pointer_revision"] != history["pointer_revision"]
            or set(baseline)
            - {
                "expected_active_conversation_id",
                "expected_pointer_revision",
                "observed_reply_id",
            }
            or baseline.get("observed_reply_id")
            not in (None, history["turns"][-1]["turn_id"] if history["turns"] else None)
        ):
            raise ValueError("Unexpected supplemental submission")


def retain(session, directory, steps):
    mount, client, route, process = session
    with mount.journal.capture(directory / "reopen"):
        for step in steps:
            path = directory / step["id"]
            browser = load(path, "browser")
            if (
                browser["submission"] != load(path, "request")
                or browser["location"] != load(path, "arrival")["location"]
            ):
                raise ValueError("Original submission or location changed")
            if (path / "delivery-failure.json").exists():
                continue
            packet = load(path, "reloaded-world")
            opened = exchange(process, dict(sources=packet["saved"]))
            immutable_save(path, "session-sources", opened["opened"])
