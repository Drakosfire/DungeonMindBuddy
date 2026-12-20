"""Offline substitutions. Mixed arms are diagnostic only."""

from collections import defaultdict
import json
import shutil
from .adapter import native
from .__main__ import CONTROL, PROFILE
from evals.srd_research import verify, INPUTS

NATIVE = {
    "native.json": "d2e9358633ff54352f0e1ac13bbcf2a3692066593fa2a76fecbb535f344d9418",
    "assembled.json": "36fedc4b88b67fbdd4ed8223395096f57844f468d2acd08caa545550f2c91d1e",
    "auto.json": INPUTS["auto.json"],
    "passages.json": INPUTS["passages.json"],
    "vectors.npy": "4347016bcb0094fa0f6f82a0a0b5c11af122158f943e9690cb114e04fda268a3",
}
CACHE = {
    "claim.json": "279a5d845f6a8b708d0934f5b6365d890c589bbbf7116fc8abca0b29672abd36",
    "claim.npy": "2eff6b913d8358b1e2607ed1fab6063bf36d2424e876b0cfc556102ebd89013a",
}


def profile(arm):
    if arm in ("I", "J", "K"):
        actual = profile("E" if arm == "I" else "H")
        actual["dependencies"] = {
            "I": "proposal-fields-mixed",
            "J": "proposal-fields-source",
            "K": "proposal-fields-indexed",
        }[arm]
        return actual
    if arm not in tuple("BCDEFGH"):
        raise ValueError("Unknown arm")
    actual = PROFILE.copy()
    if arm != "B":
        actual["passages"] = "native-grid"
    if arm >= "D":
        actual["knowledge"] = {"D": "proposal-search", "E": "proposal-objects"}.get(
            arm, "proposal-graph"
        )
    if arm >= "G":
        actual["dependencies"] = "proposal-terms" if arm == "G" else "source-only"
    return actual


def rebind(reviewed, chunks, units, crosswalk):
    import numpy as np

    mapping = defaultdict(list)
    for i, c in reviewed["chunks"].items():
        for ref in crosswalk.get(i, ()):
            key = units[ref]
            if chunks[key]["pages"] != c["pages"]:
                raise ValueError("Physical page mismatch")
            mapping[i].append(key)
    reviewed["chunks"] = chunks
    reviewed["source"]["evidence"] = list(chunks)
    supports = {}
    owners = defaultdict(list)
    keep = []
    for claim in reviewed["source"]["claims"]:
        node = claim["node"]["id"]
        prior = claim["support"]
        new = {}
        for entry in prior:
            for k in mapping[entry["evidence_id"]]:
                new[k] = dict(entry, evidence_id=k)
        if prior:
            keep.append(bool(new))
        claim["support"] = list(new.values())
        supports[node] = list(new)
        for k in new:
            owners[k].append(node)
    reviewed.update(supports=supports, owners=owners)
    return np.array(keep)


def prepare(gate, arm, fixture, folder, cache, out):
    import numpy as np

    variant = arm
    arm = {"I": "E", "J": "H", "K": "H"}.get(arm, arm)
    if arm < "F":
        verify(gate, fixture, CONTROL)
    if arm == "B":
        return fixture
    verify(gate, folder, NATIVE)
    verify(gate, cache, CACHE)
    out.mkdir()
    generated = native(folder, cache, arm >= "G")
    data = generated
    target = out / "claim-vectors-de2ab44.npy"
    if arm < "F":
        data = gate.load(fixture / "inputs.json")
        units = {
            ref: i
            for i, v in gate.load(folder / "passages.json").items()
            for ref in v["refs"]
        }
        keep = rebind(data, generated["chunks"], units, gate.load(folder / "map.json"))
        np.save(target, np.load(fixture / target.name)[keep])
        if arm >= "D":
            data["search_claims"] = generated["source"]["claims"]
            shutil.copyfile(cache / "claim.npy", out / "search.npy")
        if arm == "E":
            for name in ("objects", "supports", "owners", "adjacent"):
                data[name] = generated[name]
            data["walk_source"] = generated["source"]
    else:
        shutil.copyfile(cache / "claim.npy", target)
    if variant in ("I", "J", "K"):
        from rules_precision.fields import field_routes

        data["field_routes"] = field_routes(generated["source"], generated["supports"])
    if variant == "K":
        data["index_fields"] = True
    data["source_only"] = arm == "H"
    shutil.copyfile(folder / "vectors.npy", out / "passage-vectors.npy")
    (out / "inputs.json").write_text(json.dumps(data, ensure_ascii=False))
    return out
