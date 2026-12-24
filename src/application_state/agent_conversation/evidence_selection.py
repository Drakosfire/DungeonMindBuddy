"""Request-local passage choices over already admitted, model-visible text.

Callers supply the frozen source order and preserve its authority and revision
bindings. No lookup, permission, source discovery or model output parsing here.
"""

from dataclasses import dataclass
from types import MappingProxyType


@dataclass(frozen=True, slots=True)
class Passage:
    source: str
    start: int
    end: int
    text: str


class EvidenceSelection:
    """Rebuild from the exact admitted frame at validation and replay."""

    def __init__(self, sources):
        passages = {}
        seen = set()
        for ordinal, (source, text) in enumerate(sources, 1):
            if not isinstance(source, str) or not source.strip() or source in seen:
                raise ValueError("Invalid or duplicate evidence source")
            if not isinstance(text, str):
                raise ValueError("Evidence requires model-visible text")
            seen.add(source)
            offset = 0
            for number, line in enumerate(text.splitlines(keepends=True), 1):
                body = line.strip()
                if body:
                    start = offset + len(line) - len(line.lstrip())
                    key = f"p{ordinal}.{number}"
                    left = 0
                    for i, char in enumerate(body):
                        if i + 1 == len(body) or (char in ".!?" and body[i + 1].isspace()):
                            part = body[left:i + 1].lstrip()
                            if part:
                                end = start + i + 1
                                label = key if left == 0 else f"{key}.{left}"
                                passages[label] = Passage(source, end - len(part), end, part)
                            left = i + 1
                offset += len(line)
        self.passages = MappingProxyType(passages)

    def by_source(self):
        """Replace the original body in the writer input rather than repeating it."""
        result = {}
        for key, passage in self.passages.items():
            result.setdefault(passage.source, {})[key] = passage.text
        return result

    def resolve(self, keys):
        """Return ordered evidence grouped by original source, never by title."""
        if not isinstance(keys, list) or not keys:
            raise ValueError("Expected a nonempty evidence selection")
        result = {}
        seen = set()
        for key in keys:
            if not isinstance(key, str) or key not in self.passages or key in seen:
                raise ValueError("Unknown or repeated evidence selection")
            seen.add(key)
            passage = self.passages[key]
            result.setdefault(passage.source, []).append(passage)
        return result


PAGE_FORMAT = "page_passages_v1"


def page_catalog(work):
    return EvidenceSelection((page["read_id"], page["markdown"])
                             for page in work["related_authored_pages"]["pages"])


def page_wire(work, saved=None):
    if sessions := work.get("completed_sessions"):
        work = work | {"completed_sessions": sessions | {"format": "session_selection_v1"}}
    related = work.get("related_authored_pages")
    if not related or not related.get("pages"):
        return work
    catalog = page_catalog(work)
    choices = catalog.by_source()
    focus = getattr(saved, "focused_recap", None)
    if focus is not None:
        alias = work["saved_work"]["read_id"]
        allowed = focus.offered_spans()
        choices[alias] = {key: p.text for key, p in catalog.passages.items()
                          if p.source == alias and (p.start, p.end) in allowed}
    pages = []
    for original in related["pages"]:
        page = dict(original)
        del page["markdown"]
        page["passages"] = choices.get(page["read_id"], {})
        pages.append(page)
    return work | {"related_authored_pages": related | {"format": PAGE_FORMAT, "pages": pages}}


def indexed(work):
    return work.get("related_authored_pages", {}).get("format") == PAGE_FORMAT


def bind_page(row, work):
    if set(row) != {"kind", "text", "passage_id"} or row["kind"] != "related_page_claim":
        raise ValueError("Expected a single page passage selection")
    key = row["passage_id"]
    if not isinstance(key, str) or (passage := page_catalog(work).passages.get(key)) is None:
        raise ValueError("Unknown page passage")
    return dict(kind=row["kind"], text=row["text"], read_id=passage.source,
                supporting_quotes=[passage.text]), passage


def selected_sessions(work):
    return work.get("completed_sessions", {}).get("format") == "session_selection_v1"


def bind_session(row, work):
    if set(row) != {"kind", "text", "selection_id"} or row["kind"] != "session_record_claim":
        raise ValueError("Expected a session selection")
    for record in work["completed_sessions"]["records"]:
        for passage in record["passages"]:
            if passage["selection_id"] == row["selection_id"]:
                return row | {"supporting_quote": passage["text"]}
    raise ValueError("Unknown session passage")


def build_wire(work):
    """Reuse the reader's section and PDF aliases. Subdivide full pages only."""
    build = work["build_work"]
    if not (build.get("saved_sections") or build.get("related_pages") or any(
            sheet.get("reviewed_pdf_excerpts") for sheet in build.get("saved_statblocks", ()))):
        return work
    build = build | {"citation_format": PAGE_FORMAT}
    if pages := build.get("related_pages"):
        choices = EvidenceSelection((p["selection"], p["markdown"]) for p in pages).by_source()
        build["related_pages"] = [
            {k: v for k, v in page.items() if k != "markdown"} |
            {"passages": choices.get(page["selection"], {})} for page in pages]
    return {"build_work": build}


def indexed_build(work):
    return work.get("build_work", {}).get("citation_format") == PAGE_FORMAT


def bind_native_page(row, host, wire):
    """Use the same visible projection and aliases as the verified producer."""
    from .model_markdown import project_retained_source_markdown
    from .native_build_work_view import selection_aliases

    build = indexed_build(wire)
    aliases = selection_aliases(host) if build else {}
    pages = [dict(read_id=aliases[p["read_id"]] if build else f"page{i}",
                  markdown=project_retained_source_markdown(p["markdown"]))
             for i, p in enumerate(host["related_authored_pages"]["pages"])]
    return bind_page(row, {"related_authored_pages": {"pages": pages}})


def bind_pdf(row, host):
    from .native_build_work_view import statblock_pdf_excerpts

    if set(row) != {"kind", "source"}:
        raise ValueError("PDF claims select an offered excerpt only")
    for _, excerpt in statblock_pdf_excerpts(host):
        if excerpt["source"] == row["source"]:
            return row | {"quote": excerpt["text"]}
    raise ValueError("Unknown PDF selection")


def plan_wire(work):
    from .model_markdown import project_retained_source_markdown
    related = work.get("related_authored_pages")
    if not related or not related.get("pages"):
        return work
    pages = [p | {"markdown": project_retained_source_markdown(p["markdown"])}
             for p in related["pages"]]
    return page_wire(work | {"related_authored_pages": related | {"pages": pages}})
