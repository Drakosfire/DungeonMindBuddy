from __future__ import annotations

import json
import re
from functools import lru_cache
from types import SimpleNamespace as GraphObjectView
from typing import Any


@lru_cache(maxsize=2048)
def compiled(needle):
    return re.compile(rf"(?<![A-Za-z0-9_:-]){re.escape(needle)}(?![A-Za-z0-9_:-])")


def contains_exact_phrase(text, needle):
    return bool(needle and compiled(needle).search(text))


_SCORE_EXACT_SEED = 1000000
_SCORE_EXACT_OBJECT_ID = 1000
_SCORE_EXACT_LABEL = 900
_SCORE_EXACT_ALIAS = 850
_SCORE_LABEL_PHRASE = 700
_SCORE_ALIAS_PHRASE = 650
_SCORE_KIND_PHRASE = 500
_SCORE_SUMMARY_PHRASE = 300
_SCORE_PROPERTY_PHRASE = 250
_SCORE_OBJECT_BLOB_PHRASE = 200
_SCORE_RELATIONSHIP_PHRASE = 160
_SCORE_TOKEN_OBJECT_ID = 120
_SCORE_TOKEN_LABEL = 100
_SCORE_TOKEN_ALIAS = 90
_SCORE_TOKEN_KIND = 80
_SCORE_TOKEN_PROPERTY = 60
_SCORE_TOKEN_SUMMARY = 50
_SCORE_TOKEN_RELATIONSHIP = 45
_TOKEN_PATTERN = re.compile("[a-z0-9]+")
_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "the",
        "and",
        "or",
        "but",
        "in",
        "on",
        "at",
        "to",
        "for",
        "of",
        "with",
        "by",
        "from",
        "as",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "being",
        "have",
        "has",
        "had",
        "do",
        "does",
        "did",
        "will",
        "would",
        "could",
        "should",
        "may",
        "might",
        "must",
        "shall",
        "can",
        "what",
        "which",
        "who",
        "whom",
        "whose",
        "where",
        "when",
        "why",
        "how",
        "i",
        "me",
        "my",
        "we",
        "our",
        "you",
        "your",
        "they",
        "their",
        "it",
        "its",
        "this",
        "that",
        "these",
        "those",
        "am",
        "about",
        "into",
        "through",
        "during",
        "before",
        "after",
        "above",
        "below",
        "between",
        "under",
        "again",
    }
)


def _tokenize(text: str) -> list[str]:
    return [
        token
        for token in _TOKEN_PATTERN.findall(text.casefold())
        if len(token) > 1 and token not in _STOPWORDS
    ]


@lru_cache(maxsize=500000)
def _token_matches(token: str, text_cf: str) -> bool:
    """Boundary-aware token match with naive singular/plural tolerance."""
    if not text_cf:
        return False
    if contains_exact_phrase(text_cf, token):
        return True
    if token.endswith("s") and len(token) > 3:
        return contains_exact_phrase(text_cf, token[:-1])
    if not token.endswith("s"):
        return contains_exact_phrase(text_cf, f"{token}s")
    return False


def _value_search_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, bool | int | float):
        return str(value)
    return canonical_json(value)


def _property_search_text(obj: GraphObjectView) -> str:
    parts: list[str] = []
    for prop in obj.admitted_property_assertions:
        parts.append(prop.property_term)
        parts.append(_value_search_text(prop.value))
    return " ".join(part for part in parts if part).casefold()


def _score_object(
    obj: GraphObjectView,
    *,
    query_cf: str,
    tokens: list[str],
) -> tuple[int, list[str]]:
    if not query_cf and not tokens:
        return 0, []
    if query_cf and obj.object_id.casefold() == query_cf:
        return _SCORE_EXACT_OBJECT_ID, ["exact_object_id"]
    if query_cf and obj.label.casefold() == query_cf:
        return _SCORE_EXACT_LABEL, ["exact_label"]
    for alias in obj.aliases:
        if query_cf and alias.casefold() == query_cf:
            return _SCORE_EXACT_ALIAS, ["exact_alias"]

    score = 0
    reasons: list[str] = []
    label_cf = obj.label.casefold()
    kind_cf = obj.kind.casefold()
    summary_cf = (obj.summary or "").casefold()
    property_cf = _property_search_text(obj)
    blob_cf = " ".join(
        part
        for part in (
            label_cf,
            " ".join(alias.casefold() for alias in obj.aliases),
            kind_cf,
            summary_cf,
            property_cf,
        )
        if part
    )
    if query_cf:
        if contains_exact_phrase(label_cf, query_cf):
            score = max(score, _SCORE_LABEL_PHRASE)
            reasons.append("label_phrase")
        if any(
            contains_exact_phrase(alias.casefold(), query_cf) for alias in obj.aliases
        ):
            score = max(score, _SCORE_ALIAS_PHRASE)
            reasons.append("alias_phrase")
        if contains_exact_phrase(kind_cf, query_cf):
            score = max(score, _SCORE_KIND_PHRASE)
            reasons.append("kind_phrase")
        if summary_cf and contains_exact_phrase(summary_cf, query_cf):
            score = max(score, _SCORE_SUMMARY_PHRASE)
            reasons.append("summary_phrase")
        if property_cf and contains_exact_phrase(property_cf, query_cf):
            score = max(score, _SCORE_PROPERTY_PHRASE)
            reasons.append("property_phrase")
        if blob_cf and contains_exact_phrase(blob_cf, query_cf):
            score = max(score, _SCORE_OBJECT_BLOB_PHRASE)
            reasons.append("object_blob_phrase")
    for token in tokens:
        if _token_matches(token, obj.object_id.casefold()):
            score += _SCORE_TOKEN_OBJECT_ID
            reasons.append(f"token:{token}:object_id")
        if _token_matches(token, label_cf):
            score += _SCORE_TOKEN_LABEL
            reasons.append(f"token:{token}:label")
        if any(_token_matches(token, alias.casefold()) for alias in obj.aliases):
            score += _SCORE_TOKEN_ALIAS
            reasons.append(f"token:{token}:alias")
        if _token_matches(token, kind_cf):
            score += _SCORE_TOKEN_KIND
            reasons.append(f"token:{token}:kind")
        if property_cf and _token_matches(token, property_cf):
            score += _SCORE_TOKEN_PROPERTY
            reasons.append(f"token:{token}:property")
        if summary_cf and _token_matches(token, summary_cf):
            score += _SCORE_TOKEN_SUMMARY
            reasons.append(f"token:{token}:summary")
    return score, sorted(set(reasons))


def canonical_json(value: Any) -> str:
    """Serialize a JSON-compatible value in its single canonical form."""
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
