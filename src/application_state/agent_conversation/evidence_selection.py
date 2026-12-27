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


WORLD_PASSAGES = "world_passages_v2"


def page_wire(work, saved=None, *, question=None):
    if sessions := work.get("completed_sessions"):
        work = work | {"completed_sessions": sessions | {"format": "session_selection_v1"}}
    related = work.get("related_authored_pages")
    if not related or not related.get("pages"):
        return work
    catalog = page_catalog(work)
    choices = catalog.by_source()
    pages = []
    for original in related["pages"]:
        page = dict(original)
        del page["markdown"]
        page["passages"] = choices.get(page["read_id"], {})
        if question is not None:
            from .world_passages import passages
            from .build_related_pages import RECAP_ROLE
            page["passages"] = passages(question, page["title"], page["passages"],
                                        recap=page.get("role") == RECAP_ROLE,
                                        dialogue=work.get("dialogue_reference", ()))
        pages.append(page)
    version = PAGE_FORMAT if question is None else WORLD_PASSAGES
    return work | {"related_authored_pages": related | {"format": version, "pages": pages}}


def indexed(work):
    return (work.get("related_authored_pages") or {}).get("format") in (PAGE_FORMAT, WORLD_PASSAGES)


def bind_page(row, work, *, offered=None):
    if set(row) != {"kind", "text", "passage_id"} or row["kind"] != "related_page_claim":
        raise ValueError("Expected a single page passage selection")
    key = row["passage_id"]
    if not isinstance(key, str) or (passage := page_catalog(work).passages.get(key)) is None:
        raise ValueError("Unknown page passage")
    related = (offered or {}).get("related_authored_pages") or {}
    if related.get("format") == WORLD_PASSAGES and not any(
            page["read_id"] == passage.source and page["passages"].get(key) == passage.text
            for page in related["pages"]):
        raise ValueError("Unpresented World passage")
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


def review_choices(work, originals):
    """Only visible, unambiguous saved origins can back a legacy review object."""
    build = work.get("build_work")
    if build is not None:
        request = build.get("requested_work", {})
        task = request.get("requested_work")
        if request.get("barrier") or task not in ("review_connected_page", "review_relationship"):
            return None
        pages = build.get("related_pages", ()) if task == "review_connected_page" else ()
        sections = build.get("saved_sections", ())
    elif work.get("requested_work") == "review_connected_page" and indexed(work):
        pages = work.get("related_authored_pages", {}).get("pages", ())
        sections = ()
    else:
        return None
    choices = {}
    for section in sections:
        text = section.get("text")
        if section.get("body_ref") == "current_draft":
            text = build["current_draft"].get("markdown")
        if text:
            label = section["selection"]
            # The Build projection preserves line numbers. Require the same
            # sentence at that exact line and column in the saved section.
            saved = EvidenceSelection([(label, originals[label])]).passages
            for key, part in EvidenceSelection([(label, text)]).passages.items():
                if key in saved and saved[key].text == part.text:
                    choices[f"{label}/{key}"] = part.text
    from .model_markdown import retained_quote_locator
    visible = []
    locators = {}
    for page in pages:
        label = page["selection"] if build is not None else page["read_id"]
        text, locators[label] = retained_quote_locator(originals[label])
        visible.append((label, text))
    for key, part in EvidenceSelection(visible).passages.items():
        start, end = locators[part.source](part.text, passage=part)
        if originals[part.source][start:end] == part.text:
            choices[f"{part.source}/{key}"] = part.text
    return choices


def review_frame(work, host):
    """Bind the actual offer to an exact saved occurrence, before generation."""
    task = work.get("build_work", {}).get("requested_work", {}).get("requested_work") if "build_work" in work else work.get("requested_work")
    if task not in ("review_connected_page", "review_relationship"):
        return work
    from .build_draft_context import resolve_body_aliases
    from .native_build_work_view import selection_aliases
    build = "build_work" in work
    rows = host.get("related_authored_pages", {}).get("pages", ())
    if build:
        aliases = selection_aliases(host)
        originals = {aliases[str(r["read_id"])]: r["markdown"] for r in rows}
        originals.update({aliases[str(r["read_id"])]: r["text"]
                          for r in resolve_body_aliases(host)["artifact_under_edit"]["sections"]})
    else:
        originals = {f"page{i}": r["markdown"] for i, r in enumerate(rows)}
    choices = review_choices(work, originals)
    if choices is None:
        return work
    menu = {}
    for key, text in choices.items():
        body = originals[key.split("/")[0]]
        start = body.find(text)
        if start < 0 or body.find(text, start + 1) >= 0:
            continue
        if work.get("build_work", {}).get("requested_work", {}).get("requested_work") != "review_relationship":
            line_start = body.rfind("\n", 0, start) + 1
            end = body.find("\n", start + len(text))
            if len(body[line_start:end if end >= 0 else None]) > 4000:
                continue
        menu[key] = text
    field = "build_work" if build else "related_authored_pages"
    return work | {field: work[field] | {"review_origins": menu}}


def review_menu(work):
    return work.get("build_work", work.get("related_authored_pages", {})).get("review_origins")


def review_schema(schema, menu):
    if not menu:
        return {"type": "null"}
    props = schema["properties"]
    del props["read_id"], props["quote"]
    props["passage_id"] = {"type": "string", "enum": list(menu)}
    schema["required"] = list(props)
    return schema


def bind_review(row, work):
    menu = review_menu(work)
    if menu is None or not isinstance(row, dict) or row.get("kind") not in ("relationship", "connected_page"):
        return row
    row = dict(row)
    key = row.pop("passage_id", None)
    if "read_id" in row or "quote" in row or not isinstance(key, str) or key not in menu:
        raise ValueError("Choose one offered saved origin")
    return row | {"read_id": key.split("/")[0], "quote": menu[key]}
