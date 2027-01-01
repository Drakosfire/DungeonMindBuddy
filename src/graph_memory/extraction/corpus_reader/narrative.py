"""Reversible reading groups over one admitted recap. No identity or fact writes."""

from dataclasses import dataclass
import hashlib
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
                r"face unresolved|rebukes?|destroys?|end of combat|falls? off|death saving throw",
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
    start = 0
    while start < len(rows):
        if start in fights:
            stop = fights[start] + 1
            group = segment(
                rows[start:stop], "combat", "combat cues and intervening activity"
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
    return groups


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
