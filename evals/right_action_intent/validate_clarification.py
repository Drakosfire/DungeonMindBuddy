"""Replay captured clarification replies through Buddy's result decoder."""

import argparse
from collections import Counter
import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from application_state.agent_conversation.contextual_followup import (
    ContextualFollowupInputV1,
    HostFollowupMessageV1,
)


def captured_input(row):
    # Bench-only identities exercise the host binding without entering model input.
    conversation_id = uuid5(NAMESPACE_URL, f"buddy-clarification-benchmark/{row['id']}")
    dialogue = tuple(HostFollowupMessageV1(
        turn_id=uuid5(conversation_id, str(index)), role=message["role"], text=message["text"],
    ) for index, message in enumerate(row["messages"]))
    capture = ContextualFollowupInputV1(
        world_id="clarification-benchmark", conversation_id=conversation_id,
        pointer_revision=0, turn_id=dialogue[-1].turn_id, dialogue=dialogue,
    )
    if capture.provider_messages() != tuple(row["messages"]):
        raise ValueError("Clarification provider projection changed the fixture")
    return capture


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dialogues", type=Path, nargs="+")
    parser.add_argument("--attempts", type=Path, required=True)
    args = parser.parse_args()

    inputs = {}
    for path in args.dialogues:
        for row in json.loads(path.read_text())["cases"]:
            if row["id"] in inputs:
                parser.error(f"Duplicate dialogue {row['id']}")
            inputs[row["id"]] = captured_input(row)

    results = {}
    for line in args.attempts.read_text().splitlines():
        row = json.loads(line)
        if row.get("will_retry"):
            continue
        case_id, arm = row["case"], row["arm"]
        if case_id not in inputs or (arm, case_id) in results:
            parser.error(f"Unexpected or duplicate final attempt for {arm}/{case_id}")
        outcome = "provider_failure" if row.get("status") != 200 else "incomplete_output"
        if row.get("status") == 200 and row.get("finish") == "stop":
            output = row.get("output")
            try:
                if not isinstance(output, str):
                    raise ValueError("Missing model output")
                inputs[case_id].bind_result(output)
            except ValueError:
                outcome = "invalid_contract"
            else:
                outcome = "valid"
        results[arm, case_id] = outcome
    if not results:
        parser.error("No final attempts to validate")
    for arm in sorted({arm for arm, _ in results}):
        subset = {case_id: outcome for (name, case_id), outcome in results.items() if name == arm}
        print(json.dumps({
            "arm": arm,
            "counts": dict(Counter(subset.values())),
            "missing": sorted(inputs.keys() - subset.keys()),
            "failures": {case_id: status for case_id, status in sorted(subset.items()) if status != "valid"},
        }, sort_keys=True))


if __name__ == "__main__":
    main()
