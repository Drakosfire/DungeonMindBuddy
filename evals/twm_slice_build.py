"""Offline World build inventory. Run from an isolated evaluator overlay."""

import argparse
import json
import tempfile
import fcntl
import importlib
import os
from pathlib import Path
import shutil
import subprocess

from evals.buddy_benchmark.artifacts import immutable_save
from evals import twm_slices as slices


def inventory(folder, digest):
    return {
        str(f.relative_to(folder)): digest(f)
        for f in folder.rglob("*")
        if f.is_file() and "__pycache__" not in f.parts and f.suffix != ".pyc"
    }


def cached_bundle(folder,gate):
    """Copy only registered asset bytes from a prior private build on this host."""
    expected=os.environ.get("DMB_LOCAL_UI_DIGEST")
    if not expected:return None
    root=folder.parents[1]
    for trial in sorted(root.parent.glob("conversation-full-*")):
        if trial==root or trial.is_symlink() or trial.stat().st_uid!=os.getuid() or trial.stat().st_mode&0o077:
            continue
        prior=trial/"lab"/folder.name
        pin=prior/"bundle.json"
        if not pin.is_file() or pin.resolve()!=pin or gate.digest(pin)!=expected:continue
        files=json.loads(pin.read_bytes())
        for source in prior.glob("buddy-conversation-*"):
            if not source.is_dir() or source.resolve()!=source:continue
            if any(p.is_symlink() for p in source.rglob("*")): continue
            if inventory(source,gate.digest)!=files: continue
            bundle=Path(tempfile.mkdtemp(prefix="buddy-conversation-",dir=folder))
            shutil.copytree(source,bundle,dirs_exist_ok=True,symlinks=True)
            if any(p.is_symlink() for p in bundle.rglob("*")) or inventory(bundle,gate.digest)!=files:
                raise ValueError("Changed cached build")
            immutable_save(folder,"cache-hit",dict(inventory=expected))
            return bundle
    return None


def build(folder, reads, *, single_loop=False, max_reviews=None):
    loop = {}
    if single_loop or max_reviews is not None:
        loop = slices.loop_contract(
            dict(
                single_loop=single_loop, max_reviews=max_reviews, registered_reads=reads
            )
        )
    a = slices.a
    if (
        Path.cwd().resolve() != a.ROOT.resolve()
        or folder.is_relative_to(a.ROOT.resolve())
        or a.git("status", "--porcelain", "--untracked-files=all")
        or len(a.git("show", "-s", "--format=%P", "HEAD").split()) != 1
    ):
        raise ValueError(
            "Use a clean single-parent overlay and private external output"
        )
    node = Path(os.environ["DMB_BENCHMARK_NODE"]).resolve(strict=True)
    if (
        Path(shutil.which("node")).resolve() != node
        or subprocess.check_output([node, "-v"], text=True).strip() != "v22.23.0"
    ):
        raise ValueError("Expected Node 22.23.0")
    folder.mkdir(mode=0o700, exist_ok=False)
    gate = a.policy()

    def pin(name, data):
        immutable_save(folder, name, data)
        path = folder / (name + ".json")
        return dict(path=str(path), sha256=gate.digest(path))

    subprocess.run(["npm", "run", "build"], cwd="apps/pi-worker", check=True)
    bundle = cached_bundle(folder,gate)
    if bundle is None:
        with open(
            f"/tmp/dungeonmind-frontend-verification-{os.getuid()}.lock", "a"
        ) as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            bundle = Path(
                subprocess.check_output(
                    [node, "tests/buildConversationHost.mjs"],
                    cwd="apps/live-control-ui",
                    text=True,
                    env=dict(os.environ, TMPDIR=str(folder)),
                ).splitlines()[-1]
            ).resolve()
    if not bundle.is_relative_to(folder) or not (bundle / "index.html").is_file():
        raise ValueError("Unexpected browser output")
    ui = pin("bundle", inventory(bundle, gate.digest))
    scheduler = gate.digest(Path("apps/pi-worker/dist/worker.mjs"))
    immutable_save(
        folder,
        "release",
        dict(
            revision=a.git("rev-parse", "HEAD^"),
            bundle=ui["sha256"],
            scheduler=scheduler,
            registered_reads=reads,
            **loop,
        ),
    )
    deps = {
        name: pin(
            name,
            inventory(
                Path(importlib.import_module(name).__file__).resolve().parent,
                gate.digest,
            ),
        )
        for name in ("generationengine", "dungeonmind", "openai", "worldkeeper")
    }
    files = subprocess.check_output(["git", "ls-files", "-z"]).decode().split(chr(0))
    source = pin("source-tree", {f: gate.digest(f) for f in files if f})
    immutable_save(
        folder,
        "build",
        dict(
            browser_capture=dict(bundle=str(bundle), bundle_inventory=ui),
            runtime=dict(source_tree=source, dependencies=deps),
            pins=dict(
                revision=a.git("rev-parse", "HEAD"),
                scheduler=scheduler,
                node=gate.digest(node),
                chromium=gate.digest(os.environ["DMB_BENCHMARK_CHROMIUM"]),
            ),
        ),
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("--registered-reads", action="store_true")
    p.add_argument("--single-loop", action="store_true")
    p.add_argument("--max-reviews", type=int)
    args = p.parse_args()
    build(
        args.directory.resolve(),
        args.registered_reads,
        single_loop=args.single_loop,
        max_reviews=args.max_reviews,
    )


if __name__ == "__main__":
    main()
