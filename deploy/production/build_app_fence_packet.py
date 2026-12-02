"""Package reviewed App-fence v2 inputs for the protected deployment workflow."""

import argparse
import hashlib
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import tempfile


def build(pins, release, qualification, program, output):
    loader = importlib.machinery.SourceFileLoader(
        "app_fence_dispatcher", str(Path(__file__).with_name("deploy-buddy-app-fence"))
    )
    dispatcher = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(dispatcher)
    manifest = dispatcher.object_json(pins.read_bytes())
    if manifest.get("schema") != dispatcher.REUSABLE_SCHEMA or "files" in manifest:
        raise ValueError("Provide v2 manifest pins without a files field")

    files = {"release.json": release.read_bytes(),
             "qualification.json": qualification.read_bytes()}
    files.update({name: (program / name).read_bytes() for name in dispatcher.PROGRAMS})
    manifest["files"] = {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
    files["manifest.json"] = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    fingerprint = hashlib.sha256(files["manifest.json"]).hexdigest()
    args = [manifest[key] for key in (
        "candidate_revision", "registry_digest", "candidate_id", "rollback_revision", "rollback_id"
    )] + [fingerprint]
    dispatcher.validate_pins(args)

    with tempfile.TemporaryDirectory() as scratch:
        packet = Path(scratch)
        for name, data in files.items():
            (packet / name).write_bytes(data)
            (packet / name).chmod(0o600)
        dispatcher.validate_packet(packet, args, uid=os.getuid())

    payload = json.dumps({name: files[name].decode() for name in sorted(dispatcher.DATA_FILES)}).encode()
    if len(payload) > dispatcher.MAX_REQUEST_BYTES:
        raise ValueError("Release payload exceeds the dispatcher limit")

    previous_umask = os.umask(0o077)
    try:
        output.mkdir(mode=0o700)
        (output / "release-data.json").write_bytes(payload)
        (output / (manifest["candidate_revision"] + ".sha256")).write_text(fingerprint + "\n")
    finally:
        os.umask(previous_umask)
    return fingerprint


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pins", required=True, type=Path)
    parser.add_argument("--release", required=True, type=Path)
    parser.add_argument("--qualification", required=True, type=Path)
    parser.add_argument("--program", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    print(build(args.pins, args.release, args.qualification, args.program, args.output))


if __name__ == "__main__":
    main()
