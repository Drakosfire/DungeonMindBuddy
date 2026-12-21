"""Disposable adapter over the reviewed RulesIngestion #60 export."""

from hashlib import sha256
import json
from pathlib import Path

from apps.live_control_server.services.character_binding import Binding

PIN = "454fc62741a470cb7f4fb3324f6539c509cb30a9da2cd2747b2d52c3bc14922f"


def construct(binding: Binding):
    if not binding.identity:
        return None
    raw = Path(__file__).with_name("companion.cards.json").read_bytes()
    if sha256(raw).hexdigest() != PIN:
        raise ValueError("Provider drift")
    card = json.loads(raw)
    if (card["definition"], card["profile"]) != (binding.definition, binding.profile):
        raise ValueError("Definition changed")
    card.update(occurrence=binding.identity[0], version=binding.version)
    if binding.gaps:
        return dict(title=card["title"], gaps=binding.gaps, occurrence=card["occurrence"], version=binding.version)
    values = {key: item.value for key, item in binding.inputs.items()}
    if any(values.get(k) != v for k, v in card.pop("fixed").items()):
        raise ValueError("Unsupported inputs")
    variants = card.pop("variants")
    if tuple(variants) != next(iter(binding.choices.values())):
        raise ValueError("Choices changed")
    card["lines"] = [dict(label=k, text=v.format_map(values)) for k, v in card["lines"]]
    card["variants"] = [
        dict(label=k, text=v.format_map(values)) for k, v in variants.values()
    ]
    return dict(**card, export=PIN)
