"""Host-only physical citation checks for rules mechanics receipts."""

from hashlib import sha256
import re
import unicodedata


def _name(text):
    return " ".join(unicodedata.normalize("NFC", text).casefold().split()) if isinstance(text, str) else ""


_HEADING = re.compile(r"^ {0,3}#{1,6}(?:\s|$)")


class PhysicalCitationIndex:
    """Resolve adapter-attested owner origins without using copied text as clause evidence."""

    def __init__(self, packets, manifest, selected):
        if (not isinstance(manifest, dict) or manifest.get("schema") != "buddy_rules_physical_citations_v1"
                or not isinstance(manifest.get("pages"), dict)):
            raise ValueError("Unsupported physical citation manifest")
        by_page = {packet["pdf_page"]: packet for packet in packets}
        if len(by_page) != len(packets):
            raise ValueError("Duplicate PDF pages in source packets")
        self.pages = {}
        page_entries = manifest["pages"]
        relevant = set(selected)
        for page in selected:
            for ref in self._lines(page_entries.get(str(page)), page).values():
                relevant.update(ref["pdf_pages"])
        for page in sorted(relevant):
            packet, entry = by_page.get(page), page_entries.get(str(page))
            if packet is None:
                raise ValueError(f"Missing physical citation input for PDF page {page}")
            self._lines(entry, page)
            source = packet["source_text"].encode()
            if (entry["source_artifact_id"] != packet["source_artifact_id"]
                    or entry["source_sha256"] != packet["source_sha256"]
                    or sha256(source).hexdigest() != entry["source_sha256"]):
                raise ValueError(f"Physical citation manifest source mismatch for PDF page {page}")
            self.pages[page] = (entry, packet["source_text"].splitlines(keepends=True))

    @staticmethod
    def _lines(entry, page):
        if not isinstance(entry, dict) or not isinstance(entry.get("lines"), dict):
            raise ValueError(f"Missing physical citation lines for PDF page {page}")
        for number, ref in entry["lines"].items():
            message = f"Malformed physical citation on PDF page {page}, line {number}"
            if not isinstance(ref, dict):
                raise ValueError(message)
            pages, path, origin = ref.get("pdf_pages"), ref.get("structural_path"), ref.get("owner_origin")
            if (not isinstance(pages, list) or not pages or any(type(p) is not int or p < 1 for p in pages)
                    or not isinstance(path, list) or any(not isinstance(part, str) for part in path)):
                raise ValueError(message)
            if origin is not None and (not isinstance(origin, dict)
                    or type(origin.get("pdf_page")) is not int or type(origin.get("line")) is not int):
                raise ValueError(message)
        return entry["lines"]

    def line(self, page, number):
        entry, lines = self.pages[page]
        ref = entry["lines"].get(str(number))
        if 1 <= number <= len(lines) and ref:
            return ref, lines[number - 1]
        return None, None

    def owner_proof(self, page, number, subject):
        ref, raw = self.line(page, number)
        path = ref["structural_path"]
        pages = ref["pdf_pages"]
        origin = ref.get("owner_origin")
        heading = raw.rstrip("\r\n")
        if (len(pages) != 1 or not origin or not path or heading != f"## {path[-1]}"
                or origin.get("pdf_page") != pages[0] or pages[0] == page
                or type(origin.get("line")) is not int):
            return None, "unproven copied owner"
        if _name(subject) != _name(path[-1]):
            return None, "copied owner disagrees with proposal subject"
        physical_page, physical_line = origin["pdf_page"], origin["line"]
        physical_ref, physical_text = self.line(physical_page, physical_line)
        if (not physical_ref or physical_ref["pdf_pages"] != [physical_page]
                or physical_ref["structural_path"] != path
                or physical_text.rstrip("\r\n") != heading):
            return None, "owner origin does not match the physical heading"
        entry, lines = self.pages[physical_page]
        start = sum(len(line.encode()) for line in lines[:physical_line - 1])
        exact = heading.encode()
        return {
            "role": "owner_context", "pdf_page": physical_page, "line": physical_line,
            "source_artifact_id": entry["source_artifact_id"],
            "start_byte": start, "end_byte": start + len(exact),
            "sha256": sha256(exact).hexdigest(), "text": heading,
            "physical_citation": physical_ref,
        }, None

    def route(self, page, rules, bindings, rejected):
        """Preserve local clause receipts and attach verified owner context separately."""
        valid, physical_bindings, context = [], [], []
        refused = {entry["ordinal"] for entry in rejected}
        ordinals = (n for n in range(1, len(rules) + len(refused) + 1) if n not in refused)
        failures = list(rejected)
        for ordinal, rule, selectors in zip(ordinals, rules, bindings, strict=True):
            local, clauses, owners, issues = [], [], [], []
            subject = rule.get("subject")
            name = subject.get("name") if isinstance(subject, dict) else subject
            for binding in selectors:
                number = binding["line"]
                ref, text = self.line(page, number)
                if ref and ref["pdf_pages"] == [page]:
                    local.append(binding)
                    if text.strip() and not (_HEADING.match(text) or text.lstrip().startswith("<!--")):
                        clauses.append(ref["structural_path"])
                    continue
                proof, reason = (self.owner_proof(page, number, name)
                                 if ref else (None, "missing physical citation"))
                if proof:
                    owners.append(proof)
                else:
                    issues.append({"packet_line": number, "reason": reason})
            if not clauses:
                issues.append({"reason": "proposal has no cited physical rule clause"})
            for owner in owners:
                path = owner["physical_citation"]["structural_path"]
                if clauses and not any(scope[:len(path)] == path for scope in clauses):
                    issues.append({"reason": "copied owner has no cited clause in its structural scope",
                                   "owner_pdf_page": owner["pdf_page"], "owner_line": owner["line"]})
            if issues:
                failures.append({"ordinal": ordinal, "reason": "unproven_physical_evidence",
                                 "proposal": rule, "evidence_issues": issues})
                continue
            valid.append({**rule, "evidence_lines": [binding["line"] for binding in local]})
            physical_bindings.append(local)
            context.append({"proposal_ordinal": ordinal, "owner_context": owners})
        return valid, sorted(failures, key=lambda item: item["ordinal"]), physical_bindings, context
