"""Serialize two independently admitted workers over a fresh local socket pair."""

import re
import socket

from evals.buddy_benchmark.artifacts import immutable_save

ARMS = ("control", "candidate")
BLOCKS = ((0, 1), (2, 3), (4, 5), (6, 7), (8, 9), (10,))


UNREACHED = "buddy-think-slices-five-unreached"
FIRST_UNUSED = {"control": 6, "candidate": 4}


def run_pair(channel, spec, pins, output, run_group, *, diagnostic=False):
    """The launcher passes one SOCK_SEQPACKET endpoint to each process."""
    if channel.family != socket.AF_UNIX or channel.type != socket.SOCK_SEQPACKET:
        raise ValueError("Expected a private local packet socket")
    channel.settimeout(7200)
    if set(spec) != {"arm", "first", "peer_plan"}:
        raise ValueError("Invalid pair configuration")
    arm, first = spec["arm"], spec["first"]
    if arm not in ARMS or first not in ARMS:
        raise ValueError("Invalid arm")
    other = ARMS[1 - ARMS.index(arm)]
    plans = {arm: pins["plan"], other: spec["peer_plan"]}
    if len(set(plans.values())) != 2 or not all(
        re.fullmatch("[0-9a-f]{64}", value) for value in plans.values()
    ):
        raise ValueError("Expected distinct pinned plans")

    def expect(message):
        if channel.recv(1024) != message.encode("ascii"):
            raise ValueError("Missing or inconsistent paired worker acknowledgment")

    # No conversation content or credentials are sent between workers.
    header = " ".join(
        (
            "unused-five-v1" if diagnostic else "paired-v1",
            first,
            plans["control"],
            plans["candidate"],
            pins["catalog"],
            pins["gate"],
            *((pins["matched"],) if "matched" in pins else ()),
        )
    )
    channel.sendall((arm + " " + header).encode("ascii"))
    expect(other + " " + header)
    for index, groups in enumerate(BLOCKS):
        if diagnostic and index < 2:
            continue
        leader = ARMS[(ARMS.index(first) + index) % 2]
        for current in (leader, ARMS[1 - ARMS.index(leader)]):
            if diagnostic and groups[0] < FIRST_UNUSED[current]:
                continue
            for group in groups:
                if current == arm:
                    channel.sendall(f"start {arm} {group}".encode("ascii"))
                    expect(f"ready {other} {group}")
                    run_group(group)
                else:
                    expect(f"start {other} {group}")
                    channel.sendall(f"ready {arm} {group}".encode("ascii"))
            if current == arm:
                immutable_save(
                    output,
                    f"pair-{index}",
                    dict(arm=arm, leader=leader, groups=list(groups)),
                )
                channel.sendall(f"{arm} {index}".encode("ascii"))
            else:
                expect(f"{other} {index}")
