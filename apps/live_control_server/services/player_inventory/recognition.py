"""Reconcile a pinned sheet's printed base attacks with the installed Gold offer.

This produces a projection, never a GM observation. Explicit rulings win.
"""

from collections import Counter, defaultdict
from functools import cache, lru_cache
from hashlib import sha256
import re
import subprocess

from application_state import player_sheets
from .capabilities import bundle, options
from .projection import digest


def label(value):
    return " ".join(value.casefold().split())


def canonical(value):
    parts = value.split(",")
    return (
        label(" ".join(reversed(parts)))
        if len(parts) <= 2 and all(s.strip() for s in parts)
        else ""
    )


@cache
def catalog():
    weapons = defaultdict(list)
    ammo = defaultdict(set)
    for key, rule in options().items():
        if rule["kind"] != "attack":
            continue
        name = label(rule["name"])
        weapons[name].append(key)
        if unit := rule.get("ammo"):
            # Qualifiers must agree with the weapon, e.g. Crossbow Bolts.
            for prefix in ("", name + " ", name.split()[-1] + " "):
                for suffix in ("", "s"):
                    ammo[prefix + label(unit) + suffix].add(key)
    return {n: keys[0] for n, keys in weapons.items() if len(keys) == 1}, dict(ammo)


def counts(text):
    """Read only under aligned NAME QTY WEIGHT headers. Never parse pack sizes."""
    found = defaultdict(list)
    for page in text.split("\f"):
        columns = []
        for line in page.splitlines():
            headers = list(re.finditer(r"\bNAME +QTY +WEIGHT\b", line))
            if headers:
                columns = [
                    (
                        h.start(),
                        line.index("QTY", h.start()),
                        line.index("WEIGHT", h.start()),
                    )
                    for h in headers
                ]
                continue
            for start, qty, weight in columns:
                if len(line) <= start or (start and not line[start - 1].isspace()):
                    continue
                name = canonical(line[start:qty])
                amount = line[qty:weight].strip()
                if name:
                    complete = (
                        len(line) > qty
                        and line[qty - 1].isspace()
                        and (len(line) <= weight or line[weight - 1].isspace())
                        and re.fullmatch(r"\d{1,9}", amount)
                    )
                    found[name].append(int(amount) if complete else None)
    return {
        name: values[0]
        for name, values in found.items()
        if len(values) == 1 and values[0] is not None
    }


def source_counts(scope, sheet):
    if scope is None:
        return {}
    try:
        if isinstance(scope, player_sheets.Scope):
            return dict(_pinned_counts(scope.params(), sheet.pc_id, sheet.revision,
                                       sheet.operation_id, sheet.digest))
        return _read_counts(scope, sheet.pc_id, sheet.revision, sheet.digest)
    except (subprocess.SubprocessError, OSError, UnicodeError, _Unavailable):
        return {}


class _Unavailable(Exception):
    pass


@lru_cache(maxsize=64)
def _pinned_counts(world, pc_id, revision, operation, digest):
    # A fresh authorized snapshot supplies this complete immutable key.
    # Cache only numeric table facts, never the PDF, custody or failed reads.
    scope = player_sheets.Scope(world_id=world[0], native_world_id=world[1])
    return tuple(_read_counts(scope, pc_id, revision, digest).items())


def _read_counts(scope, pc_id, revision, digest):
    pdf = player_sheets.source(scope, pc_id, revision)
    if not pdf or sha256(pdf).hexdigest() != digest:
        raise _Unavailable
    result = subprocess.run(
        ["pdftotext", "-l", "12", "-layout", "-", "-"],
        input=pdf, capture_output=True, check=True, timeout=3,
    )
    weapons, ammo = catalog()
    return {k: v for k, v in counts(result.stdout.decode()).items() if k in weapons or k in ammo}


def printed(key, sheet, attacks):
    """Match totals, never grant a class proficiency or mastery from a label."""
    rule = options()[key]
    binding = bundle()["bindings"][key]
    offer = bundle()["programs"][binding["program"]]["ports"]["offer"]
    weapon = offer["weapons"][binding["weapon"]]
    pb = sheet.proficiency
    if len(attacks) != 1 or not pb or pb < 1:
        return None
    line = next(iter(attacks))
    choices = []
    for ability in rule["abilities"]:
        mod = offer["modifiers"].get(str(sheet.abilities.get(ability[:3].lower())))
        if mod is None:
            return None
        damage = (
            str(weapon["fixed"])
            if "fixed" in weapon
            else (f"{weapon['dice']}d{weapon['sides']}" + (f"{mod:+d}" if mod else ""))
        )
        for trained in (True, False):
            bonus = mod + (pb if trained else 0)
            if line == (f"{bonus:+d}", label(damage + " " + weapon["kind"])):
                choices.append(
                    dict(
                        binding=dict(
                            definition=key, trained=trained, ability=ability, ready=True
                        ),
                        attack=f"{bonus:+d} · {damage} {weapon['kind']}",
                    )
                )
    return choices[0] if len(choices) == 1 else None


def parse_name(name):
    m = re.fullmatch(r"(.+?)\s+(?:\((\d{1,9})\)|[×x]\s*(\d{1,9}))", name)
    if m:
        return canonical(m[1]), int(m[2] or m[3])
    return canonical(name), None


def recognize(items, snapshot, rows, *, scope=None, valid=True, prior=(), through=None):
    if not valid or not snapshot or not getattr(snapshot.sheet, "attacks", None):
        return
    weapons, ammo = catalog()
    attacks = defaultdict(set)
    for line in snapshot.sheet.attacks.splitlines():
        name, *rest = line.replace("−", "-").split("·")
        attacks[canonical(name)].add(tuple(map(label, rest)))
    candidates = []
    for item in items:
        if item["source"] != "sheet" or not item["key"].startswith(
            f"sheet:{snapshot.revision}:"
        ):
            continue
        name, count = parse_name(item["name"])
        if name in weapons or name in ammo:
            candidates.append((item, name, count))
    if not candidates:
        return
    pdf = source_counts(scope, snapshot)
    names = Counter(n for _, n, _ in candidates)
    # A new revision is not a refill or a transfer of custody. Never
    # rebind a previously tracked stack by display name across revisions.
    tracked = {
        parse_name(r["name"])[0]
        for r in (*prior, *rows)
        if r["key"].startswith("sheet:")
        and not r["key"].startswith(f"sheet:{snapshot.revision}:")
        and r.get("name")
    }
    prior_weapons = {k for n in tracked for k in ammo.get(n, ())}
    for row in (*prior, *rows):
        if row.get("counted_in") and row.get("sheet_revision") != snapshot.revision:
            decision = row["observation"].get("binding") or {}
            if weapon := options().get(decision.get("definition"), {}).get("weapon"):
                prior_weapons.add(weapon)
    for item, name, count in candidates:
        key = item["key"]
        records = [r for r in (*prior, *rows) if r["key"] == key]
        if (
            item["stale"]
            or item["reviews"]
            or any(not r.get("stock_event") for r in records)
        ):
            continue
        if name in tracked or prior_weapons.intersection(ammo.get(name, ())):
            item["hold"] = "Check this stack against the earlier sheet in Players."
            continue
        if name in weapons:
            k = weapons[name]
            rule = options()[k]
            item["weapon"] = rule["name"]
            result = printed(k, snapshot.sheet, attacks[name])
            if not result:
                item["hold"] = (
                    "Check the printed attack, damage and ability in Players."
                )
                continue
            result["ammo"] = rule.get("ammo")
        else:
            # The release collapses sling and firearm ammunition to the
            # same unit. A bare bullet has insufficient physical identity.
            if name in {"bullet", "bullets"} and len(ammo[name]) > 1:
                item["hold"] = "Specify the ammunition type in Players."
                continue
            result = dict(for_weapons=sorted(ammo[name]))
        if names[name] == 1 and name in pdf:
            if count is not None and count != pdf[name]:
                item["hold"] = "Check the conflicting counts in Players."
                continue
            count = pdf[name]
        basis = digest([snapshot.pc_id, snapshot.digest, key, item["name"]])
        for r in records:
            event = r["stock_event"]
            if (
                event["origin"] != 0
                or r["basis"] != basis
                or (
                    through is not None
                    and r in rows
                    and r["observation"]["session"] > through
                )
            ):
                item["hold"] = "Check later inventory in Players."
                break
            if event["units"]:
                if count is None:
                    count = event["before"]
                if (
                    not event.get("refund") and count != event["before"]
                ) or count < event["units"]:
                    item["hold"] = "Check stock in Players."
                    break
                count -= event["units"]
            item["stock_session"] = r["observation"]["session"]
        else:
            item.update(basis=basis, recognition=result, quantity=count)


def offer_missing_ammo(items, records):
    """Only offer a new GM count when there is no possible existing stack."""
    _, ammo = catalog()
    occupied = set()
    for row in (*items, *records):
        name, _ = parse_name(row.get("name", ""))
        occupied.update(ammo.get(name, ()))
        observed = row.get("observation", {}).get("binding") or {}
        definition = options().get(observed.get("definition"), {})
        if definition.get("kind") == "ammo":
            occupied.add(definition["weapon"])
    for row in items:
        match = row.get("recognition", {})
        if match.get("ammo") and match["binding"]["definition"] not in occupied:
            match["can_count_ammo"] = True
