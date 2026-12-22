"""B05 read-only component check. No browser Send or inference."""

import json
from pathlib import Path
from subprocess import run

from . import authoring_editor as editor
from .inventory import require

UI_TREE = "269d7c6ba8fe4ac321097370f52f12d962a84f75"


def render(ui, documents):
    """Run under the existing shared frontend lock. Caller retains the private result."""
    require(
        isinstance(documents, list)
        and documents
        and all(isinstance(doc, str) for doc in documents),
        "Missing reader inputs",
    )
    ui = Path(ui).resolve()
    require(ui.parts[-2:] == ("apps", "live-control-ui"), "Wrong UI path")

    def git(*args):
        return run(
            ["git", *args], cwd=ui, capture_output=True, text=True, check=True
        ).stdout.strip()

    require(
        git("rev-parse", "HEAD:apps/live-control-ui") == UI_TREE
        and not git("status", "--porcelain", "--", "."),
        "Changed B05 frontend",
    )
    result = run(
        ["node", Path(__file__).with_suffix(".cjs")],
        cwd=ui,
        input=json.dumps(documents),
        text=True,
        stdout=-1,
        check=True,
        timeout=180,
    )
    observations = json.loads(result.stdout)
    require(
        [o["markdown"] for o in observations] == documents, "Reader inventory drift"
    )
    return observations


def text(node):
    return node.get("text", "") + "".join(
        text(child) for child in node.get("content", [])
    )


def disclosure(node, row):
    label = node["attrs"].get("label") or None
    paragraphs = [text(p) for p in node["content"]]
    expected = "".join(paragraphs)
    kind = node["attrs"]["kind"]
    names = {
        "read-aloud": "Read aloud",
        "gm-note": "GM note",
        "warning": "Warning",
        "rules": "Rules",
    }
    return bool(
        expected
        and row["kind"] == node["attrs"]["kind"]
        and row["label"] == label
        and kind in names
        and row["summary"] == names[kind] + (": " + label if label else "")
        and all(
            row[key]
            == dict(
                open=opened,
                visible=opened,
                text=expected,
                paragraphs=paragraphs,
                shown=paragraphs if opened else [None] * len(paragraphs),
            )
            for key, opened in (
                ("initial", True),
                ("folded", False),
                ("expanded", True),
            )
        )
    )


def folded(observation):
    nodes = [
        node for node in observation["doc"]["content"] if node["type"] == "callout"
    ]
    rows = observation["rows"]
    return bool(
        nodes
        and len(nodes) == len(rows)
        and all(disclosure(node, row) for node, row in zip(nodes, rows, strict=True))
    )


def replay(position, asset, markdown, starter, saved):
    """Check body disclosure separately from insertion and canonical serialization."""
    fixture = editor.fixture(position, asset)
    require(
        starter["markdown"] == fixture["markdown"] == starter["canonical"]
        and not starter["diagnostics"]
        and not starter["errors"]
        and folded(starter)
        and saved["markdown"] == markdown,
        "Unbound reader input",
    )
    structural = editor.compare(position, asset, starter["doc"], saved["doc"])
    callouts = [node for node in saved["doc"]["content"] if node["type"] == "callout"]
    rows = saved["rows"]
    return dict(
        structural=structural,
        canonical=markdown == saved["canonical"],
        parse_clean=not saved["diagnostics"],
        browser_clean=not saved["errors"],
        callouts=len(callouts),
        rendered=len(rows),
        disclosure=folded(saved),
    )


def documents(root, position, choice):
    """Bind to the actual reopened member, including a failed or absent review."""
    from . import authoring_build, authoring_plan, authoring_turn
    from evals.think_with_me.reload_evidence import load

    result = authoring_turn.audit(root, position)
    require(
        result == load(root, "verified-turn")
        and not result["interrupted"]
        and result["original_unchanged"],
        "Unverified original editor turn",
    )
    asset = load(root, "fixture")["image"]["asset"]
    directory = root / "sample"
    build = position["surface"] == "Build"
    if position["id"] == "X01":
        require(
            choice == "discuss"
            and not any(
                (directory / name).exists()
                for name in (
                    "opening.json",
                    "confirmation.json",
                    "recovery",
                    "post-review.json",
                    "X01/block-commands.json",
                )
            ),
            "Unexpected review on discussion",
        )
        final = load(directory, "after")
    else:
        owner = authoring_build if build else authoring_plan
        owner.audit(root, position, choice)
        final = load(directory, "post-review")
    return asset, [
        editor.fixture(position, asset)["markdown"],
        final["body"]["committed_markdown"] if build else final["markdown"],
    ]


def inspect(ui, root, position, choice):
    """Caller retains both observations separately from the owner packet."""
    asset, pair = documents(root, position, choice)
    observations = render(ui, pair)
    return observations, replay(position, asset, pair[1], *observations)
