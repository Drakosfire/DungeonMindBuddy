import {useEffect, useState, useRef} from "react";
import {hashText, readPage} from "../api/citedPage";

async function passage(world: string, key: string, signal: AbortSignal) {
  const params = new URLSearchParams(key);
  const digest = params.get("digest") ?? "";
  const start = Number(params.get("start")), end = Number(params.get("end"));
  if (params.get("world") !== world || params.get("revision") !== "1" || !params.has("start") ||
      !Number.isSafeInteger(start) || !Number.isSafeInteger(end) || start < 0 || end <= start) return null;
  const page = await readPage({world, source: params.get("source") ?? "", digest}, signal);
  if (!page || page.page !== params.get("documentId")) return null;
  const bytes = new TextEncoder().encode(page.body);
  if (end > bytes.length) return null;
  const decoder = new TextDecoder("utf-8", {fatal: true, ignoreBOM: true});
  const text = decoder.decode(bytes.slice(start, end));
  if (await hashText(text) !== params.get("cited")) return null;
  return {...page, before: decoder.decode(bytes.slice(0, start)), text, after: decoder.decode(bytes.slice(end))};
}

export function RecapPassage({world, search}: {world: string; search: string}) {
  const [page, setPage] = useState<Awaited<ReturnType<typeof passage>>>();
  const mark = useRef<HTMLElement>(null);
  useEffect(() => {
    const controller = new AbortController();
    passage(world, search, controller.signal).catch(() => null).then(result => {
      if (!controller.signal.aborted) setPage(result);
    });
    return () => controller.abort();
  }, [world, search]);
  useEffect(() => {mark.current?.scrollIntoView({block: "center"});}, [page]);
  if (!page) return <p role="status">{page === null ? "This citation could not be verified." : "Opening cited revision…"}</p>;
  return <article aria-label="Cited Recap Page" data-page={page.page}
    style={{overflow:"auto",height:"100%",padding:"1.5rem",maxWidth:"78ch",margin:"auto"}}>
    <h1>{page.title}</h1>
    <p>Recap · Cited revision {page.revision} · Current revision {page.current}</p>
    <div style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere",lineHeight:1.6}}>
      {page.before}<mark ref={mark}>{page.text}</mark>{page.after}
    </div>
  </article>;
}
