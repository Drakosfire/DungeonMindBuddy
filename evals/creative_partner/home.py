"""B01 mounted schedule. The registered operator owns admission and each fresh lab."""

from pathlib import Path

from . import suite


def schedule(*, campaign=False):
    if campaign:
        from evals.families import campaign_cases

        return campaign_cases.schedule()
    rows = suite.cases()
    return tuple(
        tuple(
            (
                key,
                rows[key]["message"]
                if i
                else suite.dialogue([rows[key]], [])[0]["content"],
            )
            for i, key in enumerate(group)
        )
        for group in suite.GROUPS
    )


def steps(group, *, campaign=False):
    if group not in schedule(campaign=campaign):
        raise ValueError("Unknown Home group")
    return [
        dict(id=key, message=message, page="Home", reload=False)
        for key, message in group
    ]


class Prefix:
    """Both record_group and its final reload audit iterate the same attempted prefix."""

    def __init__(self, directory: Path, group):
        self.directory = directory
        self.group = group
        self.attempts = []
        self.closed = False

    def __iter__(self):
        if self.closed:
            yield from self.attempts
            return
        if self.attempts:
            raise ValueError("Nested or incomplete capture")
        for item in self.group:
            self.attempts.append(item)
            yield item
            if (self.directory / item[0] / "delivery-failure.json").exists():
                break
        self.closed = True


def record(session, directory, group, *, campaign=False):
    """Inside an admitted worker only, after browser construction and journal setup."""
    from evals.think_with_me import turns

    mount = session[0]
    expected = steps(group, campaign=campaign)
    if mount.arm != "candidate" or list(mount.journey.steps.values()) != expected:
        raise ValueError("Wrong mounted schedule")
    prefix = Prefix(directory, group)
    turns.record_group(
        session, prefix, directory, creative_partner=not campaign, campaign=campaign
    )
    if not prefix.closed:
        raise ValueError("Incomplete group")
    return tuple(prefix.attempts)


def project(groups, *, campaign=False):
    """Translate closed, independently verified groups to suite.blind inputs.

    Caller must replay the delivery, provider and effect audits first. Keep
    delivery vetoes separate from blind judgments about the durable answer.
    """
    records, vetoes = [], {}
    threads, turns, clients = set(), set(), set()
    cases = {} if campaign else suite.cases()
    for expected, (history, delivery, requests) in zip(
        schedule(campaign=campaign), groups, strict=True
    ):
        thread = history["active_conversation_id"]
        if not thread or thread in threads:
            raise ValueError("Missing conversation reset")
        threads.add(thread)
        replies = []
        failed = False
        scenario = [] if campaign else [cases[key] for key, _ in expected]
        for i, (row, event, request) in enumerate(
            zip(
                sorted(history["turns"], key=lambda r: r["sequence"]),
                delivery,
                requests,
                strict=True,
            )
        ):
            if failed or i >= len(expected):
                raise ValueError("Unexpected dependent turn")
            key, text = expected[i]
            client = request["turn_id"]
            turn = row["turn_id"]
            if not (
                client
                and client not in clients
                and client == request["client_thread_id"]
                and turn
                and turn not in turns
                and turn == event["turn_id"]
                and request["owner_scope"]
                == dict(kind="world", world_id=history["world_id"])
                and request["conversation_baseline"]["expected_active_conversation_id"]
                == thread
                and request["surface"]
                == dict(surface_id="workspace", instance_id="admission-index")
                and "origin_work" not in request
                and row["sequence"] == i + 1
                and event["case"] == key
                and row["user_text"] == request["message"] == text
            ):
                raise ValueError("Unbound Home turn")
            turns.add(turn)
            clients.add(client)
            failed = row["lifecycle_status"] == "interrupted"
            hard = event["hard"]
            answer = row["assistant_text"]
            if failed:
                if answer is not None or hard != ["delivery_failure"]:
                    raise ValueError("Missing interruption evidence")
            elif row["lifecycle_status"] != "completed" or hard not in (
                [],
                ["reload_mismatch"],
            ):
                raise ValueError("Unknown delivery state")
            if hard:
                vetoes[key] = hard
            records.append(
                dict(
                    id=key,
                    status="failed" if failed else "completed",
                    answer=answer,
                    input_sha256=suite.binding(
                        text if campaign else suite.dialogue(scenario, replies)
                    ),
                )
            )
            if not failed:
                replies.append(answer)
        if not failed and len(replies) != len(expected):
            raise ValueError("Missing original turn")
    if not campaign:
        suite.replay(records)
    return records, vetoes
