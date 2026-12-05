"""Replay captured clarification replies through Buddy's result decoder."""

import argparse
from collections import Counter
import json
from pathlib import Path

from application_state.agent_conversation.contextual_followup import decode_contextual_followup


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dialogues", type=Path, nargs="+")
    parser.add_argument("--attempts", type=Path, required=True)
    args = parser.parse_args()

    message_counts = {}
    for path in args.dialogues:
        for row in json.loads(path.read_text())["cases"]:
            if row["id"] in message_counts:
                parser.error(f"Duplicate dialogue {row['id']}")
            message_counts[row["id"]] = len(row["messages"])

    results = {}
    for line in args.attempts.read_text().splitlines():
        row = json.loads(line)
        if row.get("will_retry"):
            continue
        case_id, arm = row["case"], row["arm"]
        if case_id not in message_counts or (arm, case_id) in results:
            parser.error(f"Unexpected or duplicate final attempt for {arm}/{case_id}")
        outcome = "provider_failure" if row.get("status") != 200 else "incomplete_output"
        if row.get("status") == 200 and row.get("finish") == "stop":
            output = row.get("output")
            try:
                if not isinstance(output, str):
                    raise ValueError("Missing model output")
                decode_contextual_followup(output, message_count=message_counts[case_id])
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
            "missing": sorted(message_counts.keys() - subset.keys()),
            "failures": {case_id: status for case_id, status in sorted(subset.items()) if status != "valid"},
        }, sort_keys=True))


if __name__ == "__main__":
    main()
