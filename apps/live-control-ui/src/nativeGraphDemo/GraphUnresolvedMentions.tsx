import { useEffect, useState } from "react";
import { interceptPrimaryNavigationClick } from "../chrome/appNavigation";
import type { NativeGraphDemoApi, UnresolvedGraphMention } from "./nativeGraphDemoApi";

export function GraphUnresolvedMentions({ query, search, buildHref }: {
  query: string;
  search: NonNullable<NativeGraphDemoApi["searchMentions"]>;
  buildHref: string;
}) {
  const [result, setResult] = useState<{
    query: string;
    search: typeof search;
    mentions?: readonly UnresolvedGraphMention[];
  }>();
  const term = query.trim().slice(0, 120);
  useEffect(() => {
    if (term.length < 2) return;
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      void search(term, controller.signal).then(mentions => {
        if (!controller.signal.aborted) setResult({ query: term, search, mentions });
      }, () => {
        if (!controller.signal.aborted) setResult({ query: term, search });
      });
    }, 250);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [term, search]);

  if (term.length < 2 || result?.query !== term || result.search !== search) return null;
  if (!result.mentions) return <p role="status">Document mentions are unavailable.</p>;
  if (!result.mentions.length) return null;
  return <section aria-label="Unresolved document mentions">
    <h3>Unresolved document mentions</h3>
    <ul>{result.mentions.map(mention => {
      const url = new URL(buildHref, window.location.origin);
      url.searchParams.set("documentId", mention.document_id);
      return <li key={JSON.stringify([mention.document_id, mention.label])}>
        <a data-graph-search-result href={`${url.pathname}${url.search}`} onClick={interceptPrimaryNavigationClick}>
          {mention.label} <small>{mention.title}</small>
        </a>
      </li>;
    })}</ul>
  </section>;
}
