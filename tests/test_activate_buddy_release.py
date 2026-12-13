"""Exercise the same isolated deployment contract under pytest and in the runbook."""

from pathlib import Path
import subprocess


def test_activate_buddy_release():
    script = Path(__file__).resolve().parents[1] / "deploy/production/test-activate-buddy-release.sh"
    subprocess.run(["bash", str(script)], check=True, timeout=120)
