"""Compare the installed frontend runners' discovery with CI inventory."""

import json
import subprocess
from pathlib import Path

if __package__:
    from .ci_contract import ROOT, contracts, discover
else:
    from ci_contract import ROOT, contracts, discover


def conversation_selection(ui: Path) -> tuple[str, set[str], set[str]]:
    # Vitest permits a stale file filter when another filter still matches.
    # Compare the actual filtered discovery to every exact file in the job.
    selectors = contracts(ROOT)["world-conversation-ui"]["argv"][3:]
    selected = json.loads(subprocess.check_output(
        # --json takes an optional output filename. Keep it after every path.
        ["node_modules/.bin/vitest", "list", *selectors, "--filesOnly", "--json"], cwd=ui
    ))
    return ("World conversation", set(selectors),
            {Path(entry["file"]).relative_to(ui).as_posix() for entry in selected})


def main() -> int:
    prefix = "apps/live-control-ui/"
    ui = ROOT / prefix
    candidates = {path.removeprefix(prefix) for path in discover(ROOT) if path.startswith(prefix)}
    vitest = json.loads(subprocess.check_output(
        ["node_modules/.bin/vitest", "list", "--filesOnly", "--json"], cwd=ui
    ))
    playwright = json.loads(subprocess.check_output(
        ["npm", "run", "--silent", "ui:visual", "--", "--list", "--reporter=json"], cwd=ui
    ))
    test_dir = Path(playwright["config"]["projects"][0]["testDir"])
    visual = {
        (test_dir / suite["file"]).relative_to(ui).as_posix()
        for suite in playwright["suites"]
    }
    comparisons = (
        conversation_selection(ui),
        ("Vitest", {p for p in candidates if not p.endswith(".pw.ts")},
         {Path(entry["file"]).relative_to(ui).as_posix() for entry in vitest}),
        ("Playwright visual", {p for p in candidates if Path(p).name == "ui-visual.pw.ts"}, visual),
    )
    failed = False
    for name, expected, selected in comparisons:
        if expected != selected:
            print(f"{name}: missing={sorted(expected - selected)}, extra={sorted(selected - expected)}")
            failed = True
        else:
            print(f"{name}: verified {len(selected)} selected files")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
