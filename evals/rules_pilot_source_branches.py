"""Literal source cues for reviewing conditional mechanics proposals."""

from hashlib import sha256
import re


_REPEAT_TERMINATION = re.compile(
    r"\brepeat(?:s)?\s+the (?:saving throw|save)\b"
    r"(?P<qualification>[^.!?]{0,150}?),\s*ending the (?P<effect>effect|spell)"
    r"(?P<target> on itself)? on a success\b",
    re.IGNORECASE,
)
_NEGATED = re.compile(r"(?i)\b(?:cannot|can't|never|not)\s*$")


def repeat_termination_evidence(source_text, pdf_page):
    """Return exact spans without assigning a rule owner or inferring other branches."""
    offset = 0
    evidence = []
    for number, line in enumerate(source_text.splitlines(keepends=True), 1):
        for match in _REPEAT_TERMINATION.finditer(line):
            if _NEGATED.search(line[:match.start()]):
                continue
            start = offset + len(line[:match.start()].encode("utf-8"))
            span = match[0].encode("utf-8")
            evidence.append({
                "kind": "successful_repeat_save_termination",
                "qualification": match["qualification"].strip(),
                "ends": match["effect"].lower(),
                "target": "self" if match["target"] else None,
                "binding": {
                    "pdf_page": pdf_page,
                    "line": number,
                    "start_byte": start,
                    "end_byte": start + len(span),
                    "sha256": sha256(span).hexdigest(),
                },
            })
        offset += len(line.encode("utf-8"))
    return evidence
