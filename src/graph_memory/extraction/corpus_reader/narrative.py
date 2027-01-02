"""Reversible reading groups over one admitted recap. No identity or fact writes."""

from dataclasses import dataclass
import hashlib
from itertools import pairwise
import json
import re
from collections.abc import Mapping


@dataclass(frozen=True)
class Beat:
    claim: str
    index: int
    record: Mapping

    @property
    def passage(self):
        return self.record["now"][0]

    @property
    def verb(self):
        return self.record["predicate"].casefold()

    @property
    def action_candidate(self):
        return self.record["standing"] in ("reported", "observed") and not (
            words(
                r"never|did not|does not|will not|might|would|could|may|denies|refuses|pretends|avoids|plans?|intends?|hopes?|wants?|orders?|commands?|recounts?|describes?|reports?|recalls?",
                self.verb,
            )
            or words(
                r"negated|hypothetical|hypothesis|proposed|rumor|conditional|prediction|plan|prior|history|attack result",
                self.record["modality"],
            )
        )


def words(pattern, value):
    return bool(re.search(r"\b(?:" + pattern + r")\b", value, re.I))


def attack(b):
    p = b.verb
    # A directive can name an attack without the speaker performing it.
    modality = b.record["modality"].casefold()
    if modality in {"warning", "instruction", "command", "order", "request"}:
        return False
    # In an explicit attack, a negated result need not negate the first act.
    if modality == "attack" and re.match(
        r"^(?:hits?|strikes?|shoots?|punches?|attacks?)\s+but\s+", p
    ):
        p = p.split()[0]
        b = Beat(b.claim, b.index, {**b.record, "predicate": p})
    if not b.action_candidate or words(
        r"not (?:to )?attack|begs?|orders?|commands?|directs?|instructs?|holds? (?:bow )?attacks?|"
        r"waiting|prepares?|impede|intercepts?|suggests?|considers?|decides?|plans?|"
        r"recounts?|reports?|describes?|recalls?|warns?|asked|heals?|reduces?|"
        r"escape grapple|blasts open|cure wounds|commander.s strike",
        p,
    ):
        return False
    r = b.record
    if r["actor"].lower().endswith((" trap", " storm")) or words(
        "targets", r["target"]
    ):
        return False
    if r["modality"] in ("collapse", "answer", "maneuvers"):
        return False
    return words(
        r"attacks?|kills?|killed|stab(?:s|bed)?|hits?|shoots?|miss(?:es)?|"
        r"punch(?:es|ing)?|strikes?|bites?|slashes?|blasts?|damages|wounds|"
        r"grapples?|impales|mauls|lunges|smashes|lashes|assaulted|knocks? (?:prone|out|unconscious)|"
        r"severs?|injures?|decapitates?|swats?|thunderwave|fireball|magic missile|"
        r"eldritch blast|hellish rebuke|fire bolt|ray of frost|snowball|shatter on|sets alight|pushes back|"
        r"throws? (?:spears?|daggers?|darts?)|swings? sword|stings?|stabs?|devours?",
        p + " " + r["modality"],
    )


def combat_cue(b):
    return (
        attack(b)
        or (
            b.action_candidate
            and words("battle|fight", b.record["scene"])
            and words("cuts|surrounds|charges|vibrates|pulls|stabs", b.verb)
        )
        or (
            b.action_candidate
            and words(
                r"fought|continues? (?:the )?(?:fight|fighting|battle)|fights?|brawl",
                b.verb,
            )
            and not words("reports?|describes?|recalls?|recounts?|avoids?", b.verb)
        )
    )


def consequence(b):
    # These are cues for reading the original claim, never a state transition.
    if b.record["modality"] in {"alternatives", "decision", "warning", "plan"}:
        return True
    if (
        b.record["modality"] == "completed"
        and words(r"^(?:crafts?|forges?|brews?|carves?|makes?|creates?)", b.verb)
        and not words(
            r"attacks?|checks?|saves?|saving throws?|attempts?|rolls?|moves?|way|sense",
            b.verb + " " + b.record["target"],
        )
    ):
        return True
    return words(
        r"fall|falls|cuts free|ends|abandons?|kill(?:ed|s)?|died|dies|dead|destroys?|severs?|defeats?|unconscious|"
        r"rescues?|saves?|frees?|revives?|injures?|wounds?|discovers?|reveals?|finds?|"
        r"obtains?|gains?|receives?|acquires?|agrees?|swears?|joins?|betrays?|"
        r"decides?|plans?|promises?|warns?|learns?|unresolved|escapes?|releases?",
        b.verb,
    ) or b.record["standing"] in ("hypothesis", "proposed")


def classify(rows):
    verbs = " / ".join(b.verb for b in rows)
    tags = []
    for tag, pattern in (
        ("confrontation", r"insults?|berates?|accuses?|argues?|protest|threatens?"),
        ("negotiation", r"negotiates?|bargains?|contract|terms"),
        ("exchange", r"sells?|buys?|trades?|purchases?|exchanges?|offers? to buy"),
        (
            "crafting",
            r"crafts?|forges?|brews?|carves?|makes?(?! (?:a|two|three|an) (?:attack|saving|attempt))|creates?",
        ),
        ("planning", r"plans?|decides?|proposes?|chooses?|assigns?|considers?"),
        (
            "conversation",
            r"asks?|answers?|attributes?|tells?|describes?|speaks?|explains?|questions?|reveals?|warns?",
        ),
        (
            "travel",
            r"travels?|traveled|journeys?|heads? toward|arrives?|departs?|treks?",
        ),
        (
            "exploration",
            r"explores?|finds?|searches?|inspects?|checks?|tests?|discovers?|examines?|detects?",
        ),
        ("recovery", r"rests?|recovers?|heals?|revives?"),
    ):
        if words(pattern, verbs):
            tags.append(tag)
    if (
        "exploration" in tags
        and words("appraises?|inspect|examine", verbs)
        and "confrontation" not in tags
    ):
        tags.remove("exploration")
        tags.insert(0, "exploration")
    return tags


def windows(rows):
    """Expand dense action runs into context, bounded by transitions."""
    runs = []
    for i, b in enumerate(rows):
        if not combat_cue(b):
            continue
        if (
            not runs
            or i - runs[-1][-1] > 6
            or any(
                words(
                    r"after (?:the )?(?:battle|fight|combat)|afterwards",
                    x.record["order"],
                )
                or words(
                    r"shops?|negotiates?|decides? to rest|plans? a short rest", x.verb
                )
                for x in rows[runs[-1][-1] + 1 : i]
            )
        ):
            runs.append([])
        runs[-1].append(i)
    for idx, run in enumerate(runs):
        floor = runs[idx - 1][-1] + 1 if idx else 0
        ceiling = runs[idx + 1][0] if idx + 1 < len(runs) else len(rows)
        first, last = run[0], run[-1]
        if len(run) < 2 and not words("fought|brawl", rows[first].verb):
            continue
        if len(run) <= 3 and "confrontation" in classify(
            rows[max(0, first - 2) : last + 1]
        ):
            continue
        while first > floor and rows[first - 1].passage == rows[first].passage:
            prev = rows[first - 1]
            if words(
                r"finished|afterwards|decides?|plans?|says?|asks?|discusses?|explains?|observes?|discovers?",
                prev.verb,
            ) or words("after combat|after battle", prev.record["order"]):
                break
            if not words(
                r"battle|combat|opening|ambush", prev.record["order"]
            ) and not words(
                r"surrounds?|casts?|cuts?|charges?|is struck|appears?|emerges?|sprays?|pursues?|"
                r"rushes?|marks?|expels|catches|grabs?|restrains?|confronts?",
                prev.verb,
            ):
                break
            first -= 1
        while last + 1 < ceiling:
            nxt = rows[last + 1]
            if not words(
                r"abandons? pursuit|continues? battle|ends? (?:storm|battle)|appear to cease|"
                r"face unresolved|rebukes?|end of combat|falls? off|death saving throw",
                nxt.verb + " " + nxt.record["order"],
            ):
                break
            last += 1
        if last + 1 < ceiling:
            end = last + 1
            while end < ceiling and rows[end].passage == rows[last + 1].passage:
                if words("ends?", rows[end].verb) and words(
                    "battle|fight", rows[end].record["scene"]
                ):
                    last = end
                    break
                end += 1
        yield first, last


def combat_end(rows, start, last, limit):
    """Keep a locally supported continuation, allowing one intervening reaction."""
    for i in range(last + 1, limit):
        if i - last > 2:
            break
        b = rows[i]
        order = b.record["order"].casefold().strip()
        if (
            not b.action_candidate
            or combat_cue(b)
            or words(
                r"afterwards|later|lull|before (?:the )?(?:combat|battle|fight)|(?:next|new|another|following|after|post)[ -](?:the )?(?:combat|battle|fight)",
                order,
            )
            or words(
                r"decides?|plans?|negotiates?|shops?|rests?|discusses?|leaves?|travels?|attempts? to (?:defeat|destroy)",
                b.verb,
            )
            or b.record["modality"] in {"alternatives", "decision", "warning", "intent"}
        ):
            break
        prev = rows[last]
        scene = b.record["scene"].strip().casefold()
        local = b.passage == prev.passage or (
            scene not in {"", "?", "unknown", "unspecified"}
            and scene == prev.record["scene"].strip().casefold()
        )
        timed = re.fullmatch(
            r"(?:during (?:the )?|end of (?:the |described )?)?(?:combat|battle|fight)(?: continues| ends| turning| conclusion| cliffhanger)?",
            order,
        )
        target = b.record["target"].strip().casefold()
        linked = target not in {
            "",
            "?",
            "unknown",
            "unspecified",
            "none",
            "self",
            "them",
            "it",
        } and any(
            target == prior.record[field].strip().casefold()
            for prior in rows[max(start, last - 4) : last + 1]
            for field in ("actor", "target")
        )
        blow = words(r"delivers? (?:the )?final (?:killing )?blow", b.verb)
        outcome = linked and (
            blow
            or words(
                r"^(?:defeats?|defeated|destroys?|incinerates?|fells|knocks? unconscious)",
                b.verb,
            )
        )
        if not local and not (blow and linked and i == last + 1):
            break
        if i > last + 1 and rows[i - 1].passage not in {prev.passage, b.passage}:
            break
        if not (timed or outcome) and not (
            words("defense|healing|damage", b.record["modality"])
            or words("heals?|manifests?|parries|dodges?|blocks?|shields?", b.verb)
        ):
            break
        if timed or outcome:
            last = i
            if words("ends|conclusion|cliffhanger|end of", order):
                break
    return last


def segment(rows, kind, reason):
    ids = [b.claim for b in rows]
    key = hashlib.sha256(json.dumps(ids, separators=(",", ":")).encode()).hexdigest()
    tags = classify(rows)
    return dict(
        id=key,
        members=ids,
        activity=kind or next(iter(tags), "scene"),
        activities=tags,
        reason=reason,
        actions=[b.claim for b in rows if attack(b)],
        highlights=[b.claim for b in rows if consequence(b)],
    )


def break_before(prev, nxt):
    if words("plans? (?:a |to )?(?:short |long )?rest", nxt.verb):
        return True
    if words("berates?|insults?", nxt.verb) and not words(
        "threatens?|berates?|insults?", prev.verb
    ):
        return True
    a, b = prev.record["scene"], nxt.record["scene"]
    return a != b and words("booth", a + " " + b)


def combine(left, right, lookup):
    if left["activity"] != right["activity"] or left["activity"] not in (
        "confrontation",
        "conversation",
        "exploration",
    ):
        return False
    a, b = ([lookup[k] for k in group["members"]] for group in (left, right))
    if a[-1].passage == b[0].passage:
        return False

    def anchors(rows, field):
        return {x.record[field] for x in rows} - {"?", "", "group", "party"}

    if left["activity"] == "exploration":
        return (
            bool(anchors(a, "actor") & anchors(b, "actor"))
            and a[0].record["actor"] == b[0].record["actor"]
        )
    return bool(
        anchors(a, "actor") & anchors(b, "actor")
        and anchors(a, "scene") & anchors(b, "scene")
    )


def _scene_transition(left, right):
    """A second setting inside one passage needs independent timing support."""
    if left.passage != right.passage:
        return False
    a, b = (x.record["scene"].strip().casefold() for x in (left, right))
    earlier, later = (x.record["order"].strip().casefold() for x in (left, right))
    if a == b or earlier == later or {a, b} & {"", "?", "unknown", "unspecified"}:
        return False
    if re.match(
        r"^(?:meanwhile|elsewhere|next (?:day|morning|evening|night)|later in the day)\b",
        later,
    ):
        return True
    if later == "exit":
        return True
    if later.startswith("next ") and later[5:] == b:
        return True
    motion = words(
        r"^(?:enters?|reunites?|heads? to|arrives?|leaves?|travels?|returns? to|departs?|approaches?)",
        right.verb,
    )
    if words(r"^(?:early|late) (?:morning|afternoon|evening|night)", later):
        return motion
    if not later.startswith("after "):
        return False

    # Avoid splitting a room from a more specific label for that same room.
    def terms(label):
        return set(re.findall(r"\b[a-z]{4,}\b", label))

    if terms(a) & terms(b):
        return False
    phase = later[6:].removeprefix("the ")
    if words(r"^(?:reacts?|responds?|replies|answers?)", right.verb):
        return False
    if motion and len(phase.split()) == 1:
        return True
    if phase in terms(a) and phase not in {"group", "party", "them", "this", "that"}:
        return not (earlier.startswith("after ") and phase in terms(earlier))
    # The activity can also be the named phase in both timing descriptions.
    return bool(
        re.fullmatch(r"\w+ (?:entry|visit|meeting|ceremony|journey)", phase)
        and earlier.startswith(phase.split()[0] + " ")
    )


def _separate_settings(group, lookup):
    if group["activity"] == "combat":
        yield group
        return
    beats = [lookup[k] for k in group["members"]]
    cuts = [
        i
        for i, (left, right) in enumerate(pairwise(beats), 1)
        if _scene_transition(left, right)
    ]
    if not cuts:
        yield group
        return
    for start, stop in pairwise([0, *cuts, len(beats)]):
        yield segment(beats[start:stop], None, "scene and timing change")


def construct(beats):
    """Input must belong to a single authorized campaign, session and document."""
    rows = sorted(beats, key=lambda b: b.index)
    if len({b.claim for b in rows}) != len(rows) or len({b.index for b in rows}) != len(
        rows
    ):
        raise ValueError("duplicate recap position or claim")
    lookup = {b.claim: b for b in rows}
    groups = []
    fights = dict(windows(rows))
    limits = dict(pairwise([*fights, len(rows)]))
    start = 0
    while start < len(rows):
        if start in fights:
            stop = combat_end(rows, start, fights[start], limits[start]) + 1
            group = segment(
                rows[start:stop],
                "combat",
                "combat cues and intervening activity"
                if stop == fights[start] + 1
                else "combat cues with continuation or outcome",
            )
        else:
            stop = start + 1
            while (
                stop < len(rows)
                and stop not in fights
                and rows[stop].passage == rows[start].passage
                and not break_before(rows[stop - 1], rows[stop])
            ):
                stop += 1
            group = segment(rows[start:stop], None, "shared source passage")
        if groups and combine(groups[-1], group, lookup):
            previous = groups.pop()
            group = segment(
                [lookup[k] for k in previous["members"] + group["members"]],
                group["activity"],
                "adjacent passages and shared participant",
            )
        groups.append(group)
        start = stop
    # Split after joining so a later transition cannot undo an earlier join.
    return [part for group in groups for part in _separate_settings(group, lookup)]


def passage_series(segments, positions):
    """Offer navigation around a list without changing any child's identity."""
    labels = [
        [positions[i]["scene"].strip() for i in group["members"]] for group in segments
    ]
    runs = []
    start = 0
    while start < len(segments):
        first = segments[start]
        label = labels[start][0]
        stop = start + 1
        if (
            len(first["members"]) == 1
            and not first["actions"]
            and first["activity"] in {"scene", "planning", "conversation"}
            and label.casefold() not in {"", "?", "unknown", "unspecified"}
        ):
            while stop < len(segments):
                nxt = segments[stop]
                if (
                    len(nxt["members"]) != 1
                    or nxt["actions"]
                    or nxt["activity"] != first["activity"]
                    or labels[stop][0].casefold() != label.casefold()
                ):
                    break
                stop += 1
            if stop - start >= 3:
                runs.append((start, stop, label))
        start = stop

    def anchored(index, label):
        if not 0 <= index < len(segments):
            return False
        group = segments[index]
        return (
            not group["actions"]
            and group["activity"] != "combat"
            and any(
                re.search(r"(?<!\w)" + re.escape(label) + r"(?!\w)", s, re.I)
                for s in labels[index]
            )
        )

    spans = []
    for start, stop, label in runs:
        if spans:
            left, end, anchor, _ = spans[-1]
            if all(anchored(i, anchor) for i in range(end, stop)):
                spans[-1] = left, stop, anchor, True
                continue
        spans.append((start, stop, label, False))

    result = []
    limit = 0
    for idx, (start, stop, label, connected) in enumerate(spans):
        # Retain at most one framing passage of the same activity on each side.
        ceiling = spans[idx + 1][0] if idx + 1 < len(spans) else len(segments)
        if (
            connected
            and start > limit
            and anchored(start - 1, label)
            and (segments[start - 1]["activity"] == segments[start]["activity"])
        ):
            start -= 1
        if (
            connected
            and stop < ceiling
            and anchored(stop, label)
            and (segments[stop]["activity"] == segments[stop - 1]["activity"])
        ):
            stop += 1
        limit = stop
        children = [g["id"] for g in segments[start:stop]]
        result.append(
            dict(
                id=hashlib.sha256(json.dumps(children).encode()).hexdigest(),
                label=label,
                children=children,
            )
        )
    return result
