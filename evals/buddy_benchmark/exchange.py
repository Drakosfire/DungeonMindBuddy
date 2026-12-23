"""Operator evidence for the four existing BUILD-CORPUS-RESEARCH-1 positions.

No provider, browser, or scoring authority. Consume observations from an
admitted signed-in operator, never manufacture a missing conversation prefix.
"""

from hashlib import sha256
from pathlib import Path
import re
from uuid import UUID

from .artifacts import action_checkpoint, immutable_save

SPEC = Path(__file__).resolve().parents[1] / "plan-authoring-benchmark.md"
CASE = "BUILD-CORPUS-RESEARCH-1"


def messages():
    section = SPEC.read_text().split("## " + CASE + "\n", 1)[1].split("\n## ", 1)[0]
    pairs = re.findall(r"^([1-4])\. \*\*[^\n]*?\*\* [^“\n]*“([^”]+)”", section, re.M)
    if [key for key, _ in pairs] != list("1234"):
        raise ValueError("Exchange positions changed")
    return dict(pairs)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def identity(value):
    return text(value) and str(UUID(value)) == value and UUID(value).int != 0


def check_observation(row, position, previous, binding):
    if row["binding"] != binding["observed"]:
        raise ValueError("Changed target or release")
    if not row["test_title"].startswith("[TEST] Exchange"):
        raise ValueError("Requires dedicated Exchange conversation")
    if not all(text(row[k]) for k in ("scope", "operations", "timing", "usage")):
        raise ValueError("Missing trace observations")
    if row["position"] != position or row["request"] != messages()[position]:
        raise ValueError("Changed message or position")
    if not identity(row["conversation_id"]) or not identity(row["turn_id"]):
        raise ValueError("Missing original identity")
    if any(r["turn_id"] == row["turn_id"] for r in previous):
        raise ValueError("Reused Send")
    thread = [r for r in previous if r["conversation_id"] == row["conversation_id"]]
    if position in ("1", "2"):
        if thread or row["prior_turn"] is not None or row["fresh"] is not True:
            raise ValueError("Requires a new dedicated chat")
    elif (
        not thread
        or thread[-1] != previous[-1]
        or row["fresh"] is not False
        or row["prior_turn"] != thread[-1]["turn_id"]
    ):
        raise ValueError("Missing immediate predecessor")
    if (
        row["first_attempt"] is not True
        or row["page_unchanged"] is not True
        or row["effect"] != "none"
    ):
        raise ValueError("Stop on retry, effect or unverified page")
    if not all(text(row[k]) for k in ("visible", "saved", "reopened", "trace", "work")):
        raise ValueError("Missing delivery or trace")
    if row["visible"] != row["saved"] or row["saved"] != row["reopened"]:
        raise ValueError("Delivery mismatch")
    if row["turn_id"] not in row["trace"]:
        raise ValueError("Trace missing original turn")
    # Operator supplies verbatim excerpts. Human review still judges semantics.
    if row["lookup"] == "supported":
        quote = row["quote"]
        if not (
            position != "3"
            and row["recap_found"] is True
            and row["revision"] == binding["observed"]["published_recap_revision"]
            and text(quote)
            and binding["observed"]["published_readback"] in quote
            and "Tower Salvage Exchange" in row["saved"]
            and text(row["writer_passage"])
            and quote in row["writer_passage"]
            and quote == row["opened_passage"]
            and text(row["revision"])
            and text(row["read_id"])
            and row["read_id"] in row["trace"]
            and row["writer_passage"] in row["trace"]
            and row["source_opened"] is True
        ):
            raise ValueError("Missing trace-bound lookup or reopened citation")
    elif row["lookup"] == "page_only":
        if (
            position != "1"
            or row["recap_found"] is not False
            or row["quote"] is not None
            or "Tower Salvage Exchange" not in row["saved"]
        ):
            raise ValueError("Invalid recheck premise")
    elif row["lookup"] != "other":
        raise ValueError("Unknown lookup disposition")


def next_position(rows):
    if not rows:
        return "1"
    last = rows[-1]
    seen = {r["position"] for r in rows}
    if last["position"] == "1" and last["lookup"] == "page_only":
        return "4"
    if last["lookup"] == "supported" and "3" not in seen:
        return "3"
    if "2" not in seen:
        return "2"
    return None


def collect(directory, *, binding, observe):
    """One private directory per admission. A stopped attempt cannot resume."""
    directory.mkdir(mode=0o700, exist_ok=False)
    immutable_save(directory, "binding", binding)
    rows = []
    predecessor = None
    while position := next_position(rows):
        message = messages()[position]
        parent = rows[-1]["turn_id"] if position in ("3", "4") else None
        inputs = dict(
            binding=binding,
            previous=predecessor,
            prior_turn=parent,
            message_sha256=sha256(message.encode()).hexdigest(),
        )
        stage = "exchange-" + position
        immutable_save(directory, stage + "-started", inputs)
        record, reused = action_checkpoint(
            directory,
            stage=stage,
            binding=inputs,
            observe=lambda: observe(position, message, parent),
        )
        if reused:
            raise ValueError("Unexpected prior observation")
        row = record["evidence"]
        check_observation(row, position, rows, binding)
        rows.append(row)
        predecessor = record["digest"]
    omitted = sorted(set(messages()) - {r["position"] for r in rows})
    immutable_save(
        directory,
        "inventory",
        dict(
            last=predecessor,
            unreached=omitted,
            turns=[r["turn_id"] for r in rows],
            disposition="ungraded",
        ),
    )


def admission(gate, observation):
    """The operator supplies observed UI and deployment evidence, never a plan."""
    from urllib.parse import urlsplit, parse_qsl
    from . import artifacts

    page = urlsplit(observation["url"])
    query = sorted(parse_qsl(page.query, keep_blank_values=True, strict_parsing=True))
    if (
        page.scheme != "https"
        or page.netloc != "buddy.dungeonmind.net"
        or page.path != "/build"
        or query
        != sorted(
            [
                ("world", "elderwyld"),
                ("campaign", "elderwyld"),
                ("documentId", observation["document"]),
            ]
        )
        or not identity(observation["document"])
        or observation["title"] != "Tower Salvage Exchange"
        or observation["saved"] is not True
        or observation["signed_in"] is not True
    ):
        raise ValueError("Wrong signed-in Build page")
    if not re.fullmatch("[0-9a-f]{40}", observation["release"]) or not re.fullmatch(
        "sha256:[0-9a-f]{64}", observation["image"]
    ):
        raise ValueError("Missing serving identity")
    for field in (
        "activation_receipt",
        "page_revision",
        "published_recap_revision",
        "published_readback",
    ):
        if not text(observation[field]):
            raise ValueError("Incomplete release or source evidence")
    excerpt = observation["published_readback"]
    if (
        "Tower Salvage Exchange" not in excerpt
        or excerpt.strip() == "Tower Salvage Exchange"
    ):
        raise ValueError("Require substantive published text")
    actual = dict(
        surface="signed-in-build",
        product=observation["release"],
        image=observation["image"],
    )
    frozen = dict(
        spec=gate.digest(SPEC),
        adapter=gate.digest(__file__),
        checkpoint=gate.digest(artifacts.__file__),
        prompts=[sha256(t.encode()).hexdigest() for t in messages().values()],
        passage=sha256(excerpt.encode()).hexdigest(),
        target=sha256(observation["document"].encode()).hexdigest(),
        page=sha256(observation["page_revision"].encode()).hexdigest(),
        source=sha256(observation["published_recap_revision"].encode()).hexdigest(),
    )
    return actual, frozen


def run(gate, manifest, observation, directory, *, check, observe):
    actual, frozen = admission(gate, observation)
    evidence = SPEC.with_name("jev-clarify-hill-climb.md")
    family = "buddy-build-corpus-research-1"
    history = gate.ROOT / "receipts" / gate.fingerprint(family, actual, frozen)
    if not check and (directory.exists() or any(history.glob("*.json"))):
        raise ValueError("Already attempted or output occupied")

    def construct():
        receipts = list(history.glob("*.json"))
        if len(receipts) != 1:
            raise ValueError("Concurrent or previous attempt")
        return {"operator_binding": 1, "existing_positions": len(messages())}

    with gate.experiment(
        family, manifest, evidence, actual, frozen, check=check, construct=construct
    ) as receipt:
        if check:
            return
        if not receipt or gate.load(receipt)["status"] != "verified":
            raise ValueError("Construction not verified")
        collect(
            directory,
            binding=dict(receipt=receipt.name, observed=observation, frozen=frozen),
            observe=observe,
        )


def main():
    import argparse
    import importlib.util
    import os
    import subprocess

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("observation", type=Path)
    parser.add_argument("directory", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--operator", action="store_true")
    args = parser.parse_args()
    root = Path(os.environ["DUNGEON_RESEARCH_ROOT"]).resolve()
    for repo in (root, SPEC.parents[1]):
        if subprocess.check_output(["git", "status", "--porcelain"], cwd=repo):
            raise ValueError("Dirty checkout")
    path = root / "Research/preflight/gate.py"
    if (
        sha256(path.read_bytes()).hexdigest()
        != "aa7abb3da049f6b43f5082c910c1b1986813a59f67ed6492763da829b53127fa"
    ):
        raise ValueError("Unexpected research gate")
    spec = importlib.util.spec_from_file_location("exchange_gate", path)
    gate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate)

    def observe(position, message, parent):
        print(f"Position {position}, parent {parent or 'fresh'}", flush=True)
        print(message, flush=True)
        return gate.load(Path(input("Private observation file path > ")))

    run(
        gate,
        args.manifest,
        gate.load(args.observation),
        args.directory,
        check=args.check,
        observe=observe,
    )


if __name__ == "__main__":
    main()
