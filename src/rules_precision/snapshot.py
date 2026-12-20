"""Loaded only by the worker after admission. No benchmark or evaluator inputs."""

import json
import os
from pathlib import Path

root = Path(os.environ["PRECISION_INPUT"])
bundle = json.loads((root / "inputs.json").read_bytes())
