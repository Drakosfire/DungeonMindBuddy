"""Private local World experiment capture. A closed export is not delivery proof."""

from hashlib import sha256
import json
import os
from threading import Lock
from uuid import UUID

from apps.live_control_server.services import world_experiment, world_observation


class Journal:
    """One fresh folder per fixture app. Retain tips separately in the run receipt."""

    def __init__(self, directory, app, world, manifest):
        directory.mkdir(mode=0o700)
        self.directory = directory
        self.world = world
        self._lock = Lock()
        self._tips = {}
        self._sealed = False
        self.profile = world_experiment.install(
            app, world_id=world, manifest=manifest, observe=self.observe
        )

    def observe(self, wire):
        row = json.loads(wire)
        key = str(UUID(row["id"]))
        digest = sha256(wire).hexdigest()
        with self._lock:
            prior = self._tips.get(key)
            if (
                self._sealed
                or key != row["id"]
                or row["world"] != self.world
                or row["profile_sha256"] != self.profile
                or row["version"] != world_observation.VERSION
                or row["sequence"] != (prior["count"] + 1 if prior else 1)
                or row["previous"] != (prior["digest"] if prior else None)
                or (row["kind"] == "begin") != (prior is None)
                or prior
                and (prior["ended"] or prior["client"] != row["client"])
            ):
                raise ValueError("Unbound or out-of-order observation")
            folder = self.directory / key
            if prior is None:
                folder.mkdir(mode=0o700)
            with (folder / str(row["sequence"])).open("xb") as stream:
                stream.write(wire)
                stream.flush()
                os.fsync(stream.fileno())
            self._tips[key] = dict(
                client=row["client"],
                count=row["sequence"],
                digest=digest,
                ended=row["kind"] == "end",
            )
        return digest

    def seal(self):
        with self._lock:
            self._sealed = True
            return {k: dict(v) for k, v in self._tips.items()}


def replay(directory, tips, *, world, profile, scheduler):
    """Require externally retained tips. Reject incomplete evidence without deleting it."""
    if not tips or {p.name for p in directory.iterdir()} != set(tips):
        raise ValueError("Observation inventory mismatch")
    results = {}
    for key, tip in tips.items():
        folder = directory / key
        names = [str(i) for i in range(1, tip["count"] + 1)]
        if not tip["ended"] or {p.name for p in folder.iterdir()} != set(names):
            raise ValueError("Incomplete observation inventory")
        rows = world_observation.verify(
            [(folder / name).read_bytes() for name in names],
            client=tip["client"],
            world=world,
            profile_sha256=profile,
            final_sha256=tip["digest"],
        )
        if rows[0]["id"] != key or any(
            r["data"]["scheduler"] != scheduler for r in rows if r["kind"] == "start"
        ):
            raise ValueError("Observation execution or scheduler mismatch")
        results[key] = rows
    return results
